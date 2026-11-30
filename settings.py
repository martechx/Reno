"""Central runtime settings for Reno Discord bot."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _parse_ids(value: str) -> set[int]:
    ids: set[int] = set()
    for item in (value or "").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            parsed = int(item)
            if parsed > 0:
                ids.add(parsed)
        except ValueError:
            print(f"[Reno config] Ignoring invalid Discord ID in OWNER_IDS: {item!r}")
    return ids


BOT_NAME = "Reno"
DEFAULT_PREFIX = os.getenv("BOT_PREFIX", ".").strip() or "."
OWNER_IDS = _parse_ids(os.getenv("OWNER_IDS", ""))
SUPPORT_SERVER = os.getenv("SUPPORT_SERVER", "").strip()
INVITE_URL = os.getenv("INVITE_URL", "").strip()
WEBSITE = os.getenv("WEBSITE", "").strip()
STATUS_PAGE = os.getenv("STATUS_PAGE", "").strip()
CLIENT_ID = os.getenv("CLIENT_ID", "").strip()
AUTO_UPLOAD_EMOJIS = os.getenv("AUTO_UPLOAD_EMOJIS", "true").strip().lower() in {
    "1", "true", "yes", "on"
}

# Set RENO_DATA_DIR=/data when a persistent volume is mounted by the host.
_data_value = os.getenv("RENO_DATA_DIR", "data").strip() or "data"
DATA_DIR = Path(_data_value).expanduser()
if not DATA_DIR.is_absolute():
    DATA_DIR = (BASE_DIR / DATA_DIR).resolve()
DB_DIR = DATA_DIR / "db"

# Create writable runtime directories once, before cogs open their databases.
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_DIR.mkdir(parents=True, exist_ok=True)

# Optional channel IDs used by the no-prefix trial/claim system.
def _optional_id(name: str) -> int:
    value = os.getenv(name, "").strip()
    try:
        return int(value) if value else 0
    except ValueError:
        print(f"[Reno config] Invalid {name}; using 0 (disabled).")
        return 0


# Keep NoPrefix operators separate from full bot owners. If unset, fall back to OWNER_IDS.
_NOPREFIX_DEV_VALUE = os.getenv("NOPREFIX_DEVELOPER_IDS", "").strip()
NOPREFIX_DEVELOPER_IDS = _parse_ids(_NOPREFIX_DEV_VALUE) if _NOPREFIX_DEV_VALUE else set(OWNER_IDS)

NOPREFIX_LOG_CHANNEL_ID = _optional_id("NOPREFIX_LOG_CHANNEL_ID")
NOPREFIX_CLAIM_CHANNEL_ID = _optional_id("NOPREFIX_CLAIM_CHANNEL_ID")
