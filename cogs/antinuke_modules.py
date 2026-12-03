"""
antinuke_modules.py
═══════════════════════════════════════════════════════════════
All protection modules in one cog — listens to audit log events
and punishes anyone violating the configured filters.
(Components V2 Container Style for logs)
═══════════════════════════════════════════════════════════════
"""

import discord
from discord.ext import commands
from discord.ui import (
    LayoutView, Container, Section, TextDisplay,
    Separator, Thumbnail
)
import asyncio
import time
from collections import defaultdict

from .antinuke_core import (
    ACCENT_COLOR, BOT_OWNERS, E, FILTER_META, DBManager,
    is_authorized, is_whitelisted, is_filter_enabled,
    get_punishment, get_log_channel, SECURITY_ROLE_NAME
)


# ═══════════════════════════════════════════════════════════════
#  PUNISHMENT EXECUTOR
# ═══════════════════════════════════════════════════════════════

async def execute_punishment(
    guild: discord.Guild,
    offender: discord.Member,
    punishment: str,
    reason: str
) -> tuple[bool, str]:
    """Execute a configured action and report its real outcome."""
    try:
        if punishment == "ban":
            await guild.ban(offender, reason=f"[Antinuke] {reason}", delete_message_days=0)
            return True, "Member banned successfully"
        if punishment == "kick":
            await offender.kick(reason=f"[Antinuke] {reason}")
            return True, "Member kicked successfully"
        if punishment == "stripstaff":
            dangerous = discord.Permissions(
                administrator=True, ban_members=True, kick_members=True,
                manage_guild=True, manage_roles=True, manage_channels=True,
                manage_webhooks=True, mention_everyone=True, manage_messages=True,
                manage_threads=True
            )
            roles = [
                role for role in offender.roles
                if role != guild.default_role and (role.permissions.value & dangerous.value)
            ]
            if not roles:
                return False, "No removable elevated roles were found"
            removed = 0
            failures = 0
            for role in roles:
                try:
                    await offender.remove_roles(role, reason=f"[Antinuke StripStaff] {reason}")
                    removed += 1
                    await asyncio.sleep(0.3)
                except (discord.Forbidden, discord.HTTPException):
                    failures += 1
            return removed > 0, f"Removed {removed} elevated role(s); {failures} failed"
        return False, f"Unknown punishment type: {punishment}"
    except discord.Forbidden:
        return False, "Discord denied the action; check bot permissions and role hierarchy"
    except discord.HTTPException as exc:
        return False, f"Discord API error: {exc}"


async def send_log(bot, guild, action: str, offender, reason: str, punishment: str, succeeded: bool, result: str):
    """Send an accurate result log to the configured channel."""
    db = await DBManager().connect()
    channel = await get_log_channel(db, guild)
    if not channel:
        return

    offender_mention = offender.mention if hasattr(offender, "mention") else str(offender)
    offender_id = offender.id if hasattr(offender, "id") else "Unknown"
    status = "Succeeded" if succeeded else "Failed"
    body = (
        f"**Action:** {action}\n"
        f"**Offender:** {offender_mention} ({offender_id})\n"
        f"**Reason:** {reason}\n"
        f"**Configured action:** {punishment}\n"
        f"**Result:** {status} — {result}\n"
        f"**Time:** <t:{int(time.time())}:F>"
    )

    avatar = getattr(getattr(offender, "display_avatar", None), "url", None)
    if not avatar and bot.user:
        avatar = bot.user.display_avatar.url
    text = f"# {E('SHIELD')}  Antinuke Triggered\n{body}"
    if avatar:
        section = Section(
            TextDisplay(text),
            accessory=Thumbnail(
                media=discord.UnfurledMediaItem(url=avatar),
                description="Offender"
            )
        )
    else:
        section = TextDisplay(text)

    container = Container(
        section,
        Separator(),
        TextDisplay(f"-# {guild.name} • Antinuke Log System"),
        accent_color=ACCENT_COLOR
    )
    view = LayoutView(timeout=None)
    view.add_item(container)
    try:
        await channel.send(view=view)
    except (discord.Forbidden, discord.HTTPException):
        pass


# ═══════════════════════════════════════════════════════════════
#  AUDIT LOG HELPER
# ═══════════════════════════════════════════════════════════════

async def fetch_audit_actor(
    guild: discord.Guild,
    action: discord.AuditLogAction,
    target_id: int = None,
    wait: float = 0.7
):
    """Resolve an audit actor; target matching avoids most concurrent-event mixups."""
    await asyncio.sleep(wait)
    try:
        async for entry in guild.audit_logs(limit=10, action=action):
            age = time.time() - entry.created_at.timestamp()
            if age < -2 or age > 10:
                continue
            if target_id is not None:
                if not entry.target or entry.target.id != target_id:
                    continue
            return entry.user
    except (discord.Forbidden, discord.HTTPException):
        return None
    return None


_ACTION_WINDOWS = defaultdict(list)
_ACTION_THRESHOLDS = {
    "ban": 5, "kick": 5, "prune": 2, "memup": 4,
    "rlcr": 4, "rldl": 3, "rlup": 4, "chcr": 4, "chdl": 3, "chup": 4,
    "webhookcr": 3, "webhookdl": 3, "webhookup": 4, "botadd": 1,
    "serverup": 3, "meneve": 1,
}


# ═══════════════════════════════════════════════════════════════
#  MAIN HANDLER
# ═══════════════════════════════════════════════════════════════

async def handle_violation(
    bot, guild: discord.Guild, actor,
    filter_key: str, action_text: str
):
    if not actor:
        return False
    if actor.bot and bot.user and actor.id == bot.user.id:
        return False

    db = await DBManager().connect()
    if not await is_filter_enabled(db, guild.id, filter_key):
        return False
    if actor.id in BOT_OWNERS or actor.id == guild.owner_id:
        return False
    if await is_whitelisted(db, guild.id, actor.id, filter_key):
        return False

    async with db.execute(
        "SELECT 1 FROM extraowners WHERE guild_id = ? AND owner_id = ?",
        (guild.id, actor.id)
    ) as cur:
        if await cur.fetchone():
            return False

    # Repeated-action thresholds reduce false positives from routine moderation.
    now = time.monotonic()
    key = (guild.id, actor.id, filter_key)
    timeline = [stamp for stamp in _ACTION_WINDOWS[key] if now - stamp <= 12]
    timeline.append(now)
    _ACTION_WINDOWS[key] = timeline
    if len(timeline) < _ACTION_THRESHOLDS.get(filter_key, 2):
        return False
    _ACTION_WINDOWS.pop(key, None)

    punishment = await get_punishment(db, guild.id, filter_key)
    member = guild.get_member(actor.id)
    if member is None:
        try:
            member = await guild.fetch_member(actor.id)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            await send_log(
                bot, guild, action_text, actor, action_text, punishment,
                False, "Actor is no longer accessible as a guild member"
            )
            return True

    succeeded, result = await execute_punishment(guild, member, punishment, action_text)
    await send_log(bot, guild, action_text, member, action_text, punishment, succeeded, result)
    return True


# ═══════════════════════════════════════════════════════════════
#  THE COG
# ═══════════════════════════════════════════════════════════════

class AntiNukeModules(commands.Cog):
    """All protection listeners."""

    def __init__(self, bot):
        self.bot = bot
        self.db_manager = DBManager()
        self.db = None
        self._mention_tracker = defaultdict(list)
        self.bot.loop.create_task(self._init())

    async def _init(self):
        self.db = await self.db_manager.connect()

    # ─── BAN ─────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        actor = await fetch_audit_actor(guild, discord.AuditLogAction.ban, user.id)
        await handle_violation(self.bot, guild, actor, "ban", f"Banned {user}")

    # ─── KICK ────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_remove(self, member):
        actor = await fetch_audit_actor(member.guild, discord.AuditLogAction.kick, member.id)
        if actor:
            await handle_violation(self.bot, member.guild, actor, "kick", f"Kicked {member}")

    # ─── AUDIT LOG EVENTS (prune, webhooks, bot add, etc.) ───
    @commands.Cog.listener()
    async def on_audit_log_entry_create(self, entry: discord.AuditLogEntry):
        guild = entry.guild
        actor = entry.user
        if not actor or actor.id == self.bot.user.id:
            return

        action = entry.action

        if action == discord.AuditLogAction.member_prune:
            await handle_violation(self.bot, guild, actor, "prune", "Member prune executed")

        elif action == discord.AuditLogAction.webhook_create:
            await handle_violation(self.bot, guild, actor, "webhookcr", "Webhook created")
        elif action == discord.AuditLogAction.webhook_delete:
            await handle_violation(self.bot, guild, actor, "webhookdl", "Webhook deleted")
        elif action == discord.AuditLogAction.webhook_update:
            await handle_violation(self.bot, guild, actor, "webhookup", "Webhook updated")

        elif action == discord.AuditLogAction.bot_add:
            triggered = await handle_violation(self.bot, guild, actor, "botadd", f"Added bot {entry.target}")
            target = entry.target
            if triggered and target and getattr(target, "bot", False):
                try:
                    await guild.ban(target, reason=f"[Antinuke] Unauthorized bot added by {actor}")
                except (discord.Forbidden, discord.HTTPException):
                    pass

        elif action == discord.AuditLogAction.guild_update:
            await handle_violation(self.bot, guild, actor, "serverup", "Server settings updated")


    # ─── ROLE CREATE / DELETE / UPDATE ───────────────────────
    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        actor = await fetch_audit_actor(role.guild, discord.AuditLogAction.role_create, role.id)
        await handle_violation(self.bot, role.guild, actor, "rlcr", f"Created role {role.name}")

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        actor = await fetch_audit_actor(role.guild, discord.AuditLogAction.role_delete, role.id)
        await handle_violation(self.bot, role.guild, actor, "rldl", f"Deleted role {role.name}")


    @commands.Cog.listener()
    async def on_guild_role_update(self, before, after):
        if (before.permissions != after.permissions
                or before.name != after.name
                or before.color != after.color):
            actor = await fetch_audit_actor(
                after.guild, discord.AuditLogAction.role_update, after.id
            )
            await handle_violation(
                self.bot, after.guild, actor, "rlup", f"Updated role {after.name}"
            )

    # ─── CHANNEL CREATE / DELETE / UPDATE ────────────────────
    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel):
        actor = await fetch_audit_actor(
            channel.guild, discord.AuditLogAction.channel_create, channel.id
        )
        await handle_violation(
            self.bot, channel.guild, actor, "chcr", f"Created channel #{channel.name}"
        )

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        actor = await fetch_audit_actor(
            channel.guild, discord.AuditLogAction.channel_delete, channel.id
        )
        await handle_violation(
            self.bot, channel.guild, actor, "chdl", f"Deleted channel #{channel.name}"
        )

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        if before.name == after.name and before.overwrites == after.overwrites:
            return
        actor = await fetch_audit_actor(
            after.guild, discord.AuditLogAction.channel_update, after.id
        )
        await handle_violation(
            self.bot, after.guild, actor, "chup", f"Updated channel #{after.name}"
        )

    # ─── MEMBER UPDATE ───────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        before_roles = set(before.roles)
        after_roles = set(after.roles)
        removed = before_roles - after_roles
        added = after_roles - before_roles

        if not removed and not added:
            return

        changed_roles = removed | added
        important = any(
            r.permissions.administrator or r.permissions.ban_members
            or r.permissions.kick_members or r.permissions.manage_guild
            or r.permissions.manage_roles or r.permissions.manage_channels
            or r.name == SECURITY_ROLE_NAME
            for r in changed_roles
        )
        if not important:
            return

        actor = await fetch_audit_actor(
            after.guild, discord.AuditLogAction.member_role_update, after.id
        )
        if not actor or actor.id == after.id:
            return
        await handle_violation(
            self.bot, after.guild, actor, "memup",
            f"Changed staff roles for {after}"
        )

    # ─── MENTION SPAM ────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        if not (message.mention_everyone or "@everyone" in message.content or "@here" in message.content):
            return

        user_id = message.author.id
        now = time.time()
        timeline = self._mention_tracker[(message.guild.id, user_id)]
        timeline.append(now)
        self._mention_tracker[user_id] = [t for t in timeline if now - t <= 10]

        if len(self._mention_tracker[user_id]) < 3:
            return

        self._mention_tracker[user_id].clear()
        await handle_violation(
            self.bot, message.guild, message.author, "meneve",
            "Mass @everyone / @here mention spam"
        )


async def setup(bot):
    await bot.add_cog(AntiNukeModules(bot))