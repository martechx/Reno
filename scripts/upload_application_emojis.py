"""
scripts/upload_application_emojis.py
═══════════════════════════════════════════════════════════════
Reno Bot — Application Emoji Uploader

Uploads every emoji defined in emojis.json to the bot's Discord
Application so they work in ANY server (not just one specific guild).

Usage:
    python scripts/upload_application_emojis.py
    python scripts/upload_application_emojis.py --force   # re-upload all

What it does:
    1. Reads emoji definitions from emojis.json
    2. Checks what's already uploaded (emojis.uploaded.json)
    3. Fetches existing application emojis from Discord API
    4. Downloads each source emoji image from Discord CDN
    5. Uploads it to the Application via Discord HTTP API
    6. Saves the new IDs to emojis.uploaded.json
    7. Next bot start: reno/emojis.py auto-picks up new IDs

If this script has never been run, the bot keeps working using
portable Unicode fallback icons (from reno/emojis.py).
═══════════════════════════════════════════════════════════════
"""

import asyncio
import json
import os
import re
import sys
from pathlib import Path

import aiohttp
from dotenv import load_dotenv

load_dotenv()

from settings import DATA_DIR

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR      = Path(__file__).parent.parent
DEFINITIONS   = BASE_DIR / "emojis.json"
UPLOADED      = DATA_DIR / "emojis.uploaded.json"

# ── Config ─────────────────────────────────────────────────────────────────────
BOT_TOKEN  = os.getenv("DISCORD_TOKEN", "")
CLIENT_ID  = os.getenv("CLIENT_ID", "")           # Discord Application client_id
API_BASE   = "https://discord.com/api/v10"
FORCE      = "--force" in sys.argv

# ── Helpers ────────────────────────────────────────────────────────────────────
_EMOJI_RE = re.compile(r"^<(a)?:([A-Za-z0-9_]+):(\d+)>$")


def parse_emoji(literal: str) -> dict | None:
    m = _EMOJI_RE.match(literal)
    if not m:
        return None
    return {"animated": bool(m.group(1)), "name": m.group(2), "id": m.group(3)}


def load_json(path: Path) -> dict:
    try:
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[Upload] Cannot read {path.name}: {e}")
        return {}


def save_json(path: Path, data: dict):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# ── Core uploader ──────────────────────────────────────────────────────────────

async def fetch_existing(session: aiohttp.ClientSession) -> dict[str, dict]:
    """Return {emoji_name: emoji_object} for existing application emojis."""
    url = f"{API_BASE}/applications/{CLIENT_ID}/emojis"
    async with session.get(url) as r:
        if r.status != 200:
            text = await r.text()
            print(f"[Upload] Failed to fetch existing emojis ({r.status}): {text}")
            return {}
        data = await r.json()
        items = data.get("items", [])
        return {item["name"]: item for item in items}


async def download_as_data_uri(session: aiohttp.ClientSession, emoji_id: str, animated: bool) -> str | None:
    ext = "gif" if animated else "png"
    url = f"https://cdn.discordapp.com/emojis/{emoji_id}.{ext}"
    async with session.get(url) as r:
        if r.status != 200:
            print(f"[Upload] CDN download failed for {emoji_id}: HTTP {r.status}")
            return None
        raw    = await r.read()
        mime   = "image/gif" if animated else "image/png"
        import base64
        b64    = base64.b64encode(raw).decode()
        return f"data:{mime};base64,{b64}"


async def upload_emoji(session: aiohttp.ClientSession, name: str, data_uri: str) -> dict | None:
    url  = f"{API_BASE}/applications/{CLIENT_ID}/emojis"
    body = {"name": name, "image": data_uri}
    headers = {"Content-Type": "application/json"}
    async with session.post(url, json=body, headers=headers) as r:
        if r.status not in (200, 201):
            text = await r.text()
            print(f"[Upload] Upload failed for '{name}' ({r.status}): {text}")
            return None
        return await r.json()


async def run():
    print("═" * 55)
    print("  Reno — Application Emoji Uploader")
    print("═" * 55)

    if not BOT_TOKEN:
        print("[Upload] DISCORD_TOKEN is missing; skipping application emoji upload.")
        return
    if not CLIENT_ID:
        print("[Upload] CLIENT_ID is missing; skipping application emoji upload.")
        return

    definitions = load_json(DEFINITIONS)
    uploaded    = load_json(UPLOADED)
    if uploaded.get("_application_id") != CLIENT_ID:
        if uploaded:
            print("[Upload] Cached emojis belong to a different application; rebuilding this app's cache.")
        uploaded = {}

    headers = {
        "Authorization": f"Bot {BOT_TOKEN}",
        "User-Agent":    "RenoBot/1.0 (upload script)",
    }

    async with aiohttp.ClientSession(headers=headers) as session:

        existing = await fetch_existing(session)
        print(f"[Upload] Found {len(existing)} existing application emoji(s).")

        seen_source: dict[str, dict] = {}   # source_id → result dict
        # Seed the duplicate map from already uploaded entries so retries do not
        # upload multiple copies of a source emoji after a partial failure.
        for cached_key, cached_literal in definitions.items():
            parsed_cached = parse_emoji(cached_literal) if isinstance(cached_literal, str) else None
            cached_entry = uploaded.get(cached_key)
            if parsed_cached and isinstance(cached_entry, dict) and cached_entry.get("id") and cached_entry.get("name"):
                seen_source.setdefault(parsed_cached["id"], cached_entry)

        uploaded_count = skipped = failed = reused = 0

        for key, literal in definitions.items():
            if key.startswith("_"):
                continue

            parsed = parse_emoji(literal) if isinstance(literal, str) else None
            if not parsed:
                skipped += 1
                continue

            # Already cached — skip unless --force
            if not FORCE and uploaded.get(key, {}).get("id"):
                skipped += 1
                continue

            # Same source id already processed this run — reuse result
            if parsed["id"] in seen_source:
                uploaded[key] = seen_source[parsed["id"]]
                reused += 1
                continue

            # App already has this emoji name — reuse existing
            if parsed["name"] in existing:
                ex = existing[parsed["name"]]
                result = {
                    "name":     ex["name"],
                    "id":       ex["id"],
                    "animated": bool(ex.get("animated", False)),
                }
                uploaded[key]              = result
                seen_source[parsed["id"]]  = result
                reused += 1
                continue

            # Download + upload
            print(f"[Upload] Uploading {key} ({parsed['name']})…")
            data_uri = await download_as_data_uri(session, parsed["id"], parsed["animated"])
            if not data_uri:
                failed += 1
                continue

            created = await upload_emoji(session, parsed["name"], data_uri)
            if not created:
                failed += 1
                continue

            result = {
                "name":     created["name"],
                "id":       created["id"],
                "animated": bool(created.get("animated", False)),
            }
            uploaded[key]              = result
            seen_source[parsed["id"]]  = result
            existing[created["name"]]  = created
            uploaded_count += 1

            # Rate-limit courtesy delay
            await asyncio.sleep(0.75)

    uploaded["_application_id"] = CLIENT_ID
    save_json(UPLOADED, uploaded)

    print("─" * 55)
    print(f"  Uploaded : {uploaded_count}")
    print(f"  Reused   : {reused}")
    print(f"  Skipped  : {skipped}")
    print(f"  Failed   : {failed}")
    print(f"  Saved    → {UPLOADED.relative_to(BASE_DIR)}")

    if failed:
        print("\n  ⚠  Some emojis failed. Bot will use Unicode fallback icons.")
    else:
        print("\n  ✅  All emojis uploaded! Restart the bot to use new IDs.")
    print("═" * 55)


if __name__ == "__main__":
    asyncio.run(run())
