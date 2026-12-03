"""
main.py - Reno Bot
"""

import discord
from discord.ext import commands, tasks
import os
import time
import asyncio
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from utils import emojis as E

from settings import (
    AUTO_UPLOAD_EMOJIS,
    BOT_NAME,
    CLIENT_ID,
    DATA_DIR,
    DEFAULT_PREFIX,
    INVITE_URL,
    OWNER_IDS,
    STATUS_PAGE,
    SUPPORT_SERVER,
    WEBSITE,
)

SUPPORT = SUPPORT_SERVER

# ═══════════════════════════════════════════════════════════════
#  DYNAMIC PREFIX FUNCTION
# ═══════════════════════════════════════════════════════════════

def _get_prefix(bot, message: discord.Message):
    """
    Guild-specific prefix support.
    Falls back to DEFAULT_PREFIX if not set or in DMs.
    """
    if not message.guild:
        return DEFAULT_PREFIX

    try:
        from cogs.prefix import get_prefix
        return get_prefix(message.guild.id)
    except Exception:
        return DEFAULT_PREFIX


# ═══════════════════════════════════════════════════════════════
#  BOT CLASS
# ═══════════════════════════════════════════════════════════════

class RenoBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.presences = True
        intents.message_content = True
        super().__init__(
            command_prefix   = _get_prefix,       # ← DYNAMIC PREFIX
            intents          = intents,
            help_command     = None,
            case_insensitive = True,
            owner_ids       = OWNER_IDS,
            allowed_mentions = discord.AllowedMentions(
                everyone     = False,
                users        = False,
                roles        = False,
                replied_user = False,
            ),
        )
        self.start_time      = time.time()
        self.BOT_NAME        = BOT_NAME
        self.DEFAULT_PREFIX  = DEFAULT_PREFIX
        self.WEBSITE         = WEBSITE
        self.SUPPORT_SERVER  = SUPPORT
        self.STATUS_PAGE     = STATUS_PAGE
        self.INVITE_URL      = INVITE_URL
        self.OWNER_IDS       = OWNER_IDS

        # Rotating Status List
        self.status_list = [
            f"Reno • {DEFAULT_PREFIX}help",
            "Reno Multipurpose Bot",
        ]
        self.status_index = 0

    async def setup_hook(self):
        cogs = [
            "cogs.prefix",             # ← LOAD FIRST (prefix + ignore system)
            "cogs.ping",
            "cogs.stats",
            "cogs.moderation",
            "cogs.purge",
            "cogs.role",
            "cogs.channelinfo",
            "cogs.general",
            "cogs.list_cmds",
            "cogs.roleinfo",
            "cogs.serverinfo",
            "cogs.ticket",
            "cogs.userinfo",
            "cogs.embeds",
            "cogs.guild_join",
            "cogs.mention_reply",
            "cogs.giveaway",
            "cogs.welcome",
            "cogs.tracker",
            "cogs.autorole",
            "cogs.autoresponder",
            "cogs.autoreact",
            "cogs.reactionrole",
            "cogs.logging",
            "cogs.antinuke_core",
            "cogs.antinuke_modules",
            "cogs.automod",
            "cogs.help",
            "cogs.custombot",
            "cogs.webhook_logger",
        ]

        failures = []
        for cog in cogs:
            try:
                await self.load_extension(cog)
                print(f"✅  Loaded  : {cog}")
            except Exception as err:
                failures.append((cog, err))
                print(f"❌ Failed  : {cog} — {type(err).__name__}: {err}")
        if failures:
            failed = ", ".join(name for name, _ in failures)
            print(
                f"⚠️  Reno started with {len(failures)} unavailable cog(s): {failed}. "
                "See the log above; other loaded features remain available."
            )
        else:
            print("✅  All Reno cogs loaded successfully.")

    async def on_ready(self):
        print(f"\n{'=' * 45}")
        print(f"  🟢 {BOT_NAME} is Online!")
        print(f"  User    : {self.user}")
        print(f"  Guilds  : {len(self.guilds)}")
        print(f"  Users   : {sum(g.member_count or 0 for g in self.guilds)}")
        print(f"{'=' * 45}\n")

        if not self.INVITE_URL and self.user:
            invite_permissions = discord.Permissions(
                view_channel=True,
                send_messages=True,
                embed_links=True,
                attach_files=True,
                read_message_history=True,
                add_reactions=True,
                use_application_commands=True,
                manage_messages=True,
                manage_channels=True,
                manage_roles=True,
                manage_webhooks=True,
                view_audit_log=True,
                kick_members=True,
                ban_members=True,
                moderate_members=True,
                manage_nicknames=True,
                manage_guild=True,
                manage_threads=True,
                send_messages_in_threads=True,
                use_external_emojis=True,
                use_external_stickers=True,
            )
            self.INVITE_URL = discord.utils.oauth_url(self.user.id, permissions=invite_permissions)

        if not self.rotate_status.is_running():
            self.rotate_status.start()

    # ═══════════════════════════════════════════════════════
    #  ROTATING STATUS
    # ═══════════════════════════════════════════════════════

    @tasks.loop(seconds=10)
    async def rotate_status(self):
        try:
            await self.change_presence(
                activity=discord.Activity(
                    type=discord.ActivityType.watching,
                    name=self.status_list[self.status_index],
                )
            )
            self.status_index = (self.status_index + 1) % len(self.status_list)
        except Exception as e:
            print(f"Status error: {e}")

    @rotate_status.before_loop
    async def before_rotate_status(self):
        await self.wait_until_ready()

    # ═══════════════════════════════════════════════════════
    #  ON_MESSAGE  —  Ignore System + Category Shortcut
    # ═══════════════════════════════════════════════════════

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        # ── IGNORE CHECK ──
        # Ignored channels mein bot bilkul respond nahi karega
        # Na prefix commands, na noprefix, kuch bhi nahi
        if message.guild:
            try:
                from cogs.prefix import is_ignored
                if is_ignored(message.guild.id, message.channel.id):
                    # Sirf ignore/unignore/ignorelist commands allow karo
                    ctx = await self.get_context(message)
                    if ctx.command and ctx.command.qualified_name in (
                        "ignore", "unignore", "ignorelist"
                    ):
                        return await self.process_commands(message)

                    # NTHING RESPOND!
                    return
            except ImportError:
                pass

        ctx = await self.get_context(message)

        # NoPrefix is free for every member in every guild. Only dispatch a
        # registered command/alias; ordinary chat remains untouched.
        if message.guild and ctx.command is None:
            raw = message.content.strip()
            first = raw.split(maxsplit=1)[0].lower() if raw else ""
            if first and self.get_command(first) is not None:
                message.content = f"{_get_prefix(self, message)}{raw}"
                ctx = await self.get_context(message)

        # ── Category shortcut ──
        if ctx.prefix and not ctx.command:
            try:
                from utils.category_help import get_category, CategoryHelpView

                raw = message.content[len(ctx.prefix):].strip()
                query = raw.lower().split()[0] if raw else ""

                if query:
                    cat_key, cat_data = get_category(query)
                    if cat_key and cat_data:
                        view = CategoryHelpView(
                            ctx           = ctx,
                            category_key  = cat_key,
                            category_data = cat_data,
                            bot_name      = self.BOT_NAME,
                            prefix        = ctx.prefix,
                        )
                        return await message.channel.send(view=view)
            except Exception:
                pass

        await self.process_commands(message)

    # ═══════════════════════════════════════════════════════
    #  ERROR HANDLER
    # ═══════════════════════════════════════════════════════

    async def on_command_error(self, ctx, error):
        from utils.ui import denied_container
        from utils.cmd_help import cmd_usage_view

        if isinstance(error, commands.MissingRequiredArgument):
            view = cmd_usage_view(ctx.prefix, ctx.command.name)
            if view:
                return await ctx.send(view=view)
            return await ctx.send(
                **denied_container(f"Missing argument: `{error.param.name}`")
            )

        if isinstance(error, commands.CommandNotFound):
            return

        if isinstance(error, commands.MissingPermissions):
            return await ctx.send(**denied_container(
                "You don't have permission to use this command!"
            ))

        if isinstance(error, commands.BotMissingPermissions):
            return await ctx.send(**denied_container(
                "I don't have the required permissions!"
            ))

        if isinstance(error, commands.MemberNotFound):
            return await ctx.send(**denied_container(
                "Member not found! Please mention a valid member."
            ))

        if isinstance(error, commands.RoleNotFound):
            return await ctx.send(**denied_container(
                "Role not found! Please mention a valid role."
            ))

        if isinstance(error, commands.BadArgument):
            view = cmd_usage_view(ctx.prefix, ctx.command.name)
            if view:
                return await ctx.send(view=view)
            return await ctx.send(
                **denied_container(f"Invalid argument: `{error}`")
            )

        if isinstance(error, commands.CheckFailure):
            return await ctx.send(**denied_container(
                "You don't have permission to use this command!"
            ))

        if isinstance(error, commands.CommandOnCooldown):
            return await ctx.send(**denied_container(
                f"Command on cooldown! Try again in `{error.retry_after:.1f}s`"
            ))

        original = getattr(error, "original", error)
        print(f"[Reno command error] {type(original).__name__}: {original}")
        try:
            await ctx.send(**denied_container("Something went wrong while running that command. Check the bot logs."))
        except discord.HTTPException:
            pass


# ═══════════════════════════════════════════════════════════════
#  AUTO EMOJI UPLOAD + RUN
# ═══════════════════════════════════════════════════════════════

async def _auto_upload_emojis():
    """
    Runs the application emoji upload once (on first start).
    After emojis.uploaded.json is populated this is instant —
    it just skips all already-uploaded keys.
    Triggered automatically before bot.start() every run.
    """
    if not AUTO_UPLOAD_EMOJIS:
        print("ℹ️  [Emojis] Auto-upload disabled; using bundled fallback emojis.")
        return
    if not CLIENT_ID:
        print("⚠️  [Emojis] CLIENT_ID is missing; using fallback emoji IDs. Set CLIENT_ID to enable application emoji upload.")
        return

    uploaded_path = DATA_DIR / "emojis.uploaded.json"
    definitions_path = Path(__file__).resolve().parent / "emojis.json"
    try:
        uploaded_data = json.loads(uploaded_path.read_text()) if uploaded_path.exists() else {}
        definitions = json.loads(definitions_path.read_text())
        needed = [
            key for key, literal in definitions.items()
            if not key.startswith("_")
            and isinstance(literal, str)
            and literal.startswith("<")
            and not uploaded_data.get(key, {}).get("id")
        ]
        cache_matches_app = uploaded_data.get("_application_id") == CLIENT_ID
        if not needed and cache_matches_app:
            print("✅ [Emojis] Application emoji cache is complete; skipping upload.")
            return
    except Exception as exc:
        print(f"⚠️  [Emojis] Cache check failed ({exc}); attempting upload.")

    print("⏳  [Emojis] Checking/uploading application emojis…")
    try:
        # Import and run the upload coroutine
        import sys
        sys.path.insert(0, str(Path(__file__).parent))
        from scripts.upload_application_emojis import run as _upload_run
        await _upload_run()
        # Reload the in-memory emoji map so new IDs are live immediately
        from reno.emojis import E as _emgr
        _emgr.reload()
        print("✅ [Emojis] Upload complete — bot will now use Application emoji IDs.")
    except Exception as e:
        print(f"⚠️  [Emojis] Upload failed ({e}), using Unicode fallback icons.")


async def _start():
    """Async entry point: upload emojis then start the bot."""
    await _auto_upload_emojis()
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN is missing. Set it in the hosting platform Environment Variables.")
    await bot.start(token)


bot = RenoBot()

if __name__ == "__main__":
    try:
        asyncio.run(_start())
    except KeyboardInterrupt:
        print("\n⛔ Bot stopped.")