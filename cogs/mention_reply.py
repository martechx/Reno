"""
Mention Reply Cog — Responds when someone mentions the bot directly.
Components V2 container style for Reno bot.
"""

import discord
from discord.ext import commands
from discord import ui
from settings import BOT_NAME, DEFAULT_PREFIX, SUPPORT_SERVER, INVITE_URL


# ── Config ────────────────────────────────────────────────────────────────────

DEFAULT_ACCENT = discord.Colour(0x000000)

# Links — change these to your real URLs
INVITE_LINK = INVITE_URL
SUPPORT_LINK = SUPPORT_SERVER

FOOTER_TEXT = f"Powered by {BOT_NAME} Development"


# ── Cog ───────────────────────────────────────────────────────────────────────

class MentionReply(commands.Cog):
    """Responds with bot info when mentioned directly."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        # Check if bot was mentioned directly (just the mention, nothing else)
        stripped = message.content.strip()
        if stripped not in (f"<@{self.bot.user.id}>", f"<@!{self.bot.user.id}>"):
            return

        # Get prefix for this guild
        try:
            prefix = await self.bot.get_prefix(message)
            if isinstance(prefix, (list, tuple)):
                prefix = [p for p in prefix if not p.startswith("<@")]
                prefix = prefix[0] if prefix else DEFAULT_PREFIX
        except Exception:
            prefix = DEFAULT_PREFIX

        # ── Build CV2 container (matches screenshot exactly) ─────────────────
        view = ui.LayoutView(timeout=None)
        c = ui.Container(accent_color=DEFAULT_ACCENT)

        # Title (large)
        c.add_item(ui.TextDisplay(f"## Hey, I'm {BOT_NAME}"))

        # Separator line under title (visible)
        c.add_item(ui.Separator(visible=True))

        # Body text — exactly like screenshot
        body_text = (
            f"**Server Prefix:** `{prefix}`\n"
            f"**Get Started:** Run `{prefix}help` to discover all features"
            + (f"\n**Support:** [Join the support server]({SUPPORT_LINK})" if SUPPORT_LINK else "")
        )
        c.add_item(ui.TextDisplay(body_text))

        # Buttons row
        link_buttons = []
        invite_link = getattr(self.bot, "INVITE_URL", "") or INVITE_LINK
        if invite_link:
            link_buttons.append(ui.Button(label="Invite Me", style=discord.ButtonStyle.link, url=invite_link))
        if SUPPORT_LINK:
            link_buttons.append(ui.Button(label="Support Server", style=discord.ButtonStyle.link, url=SUPPORT_LINK))
        if link_buttons:
            c.add_item(ui.ActionRow(*link_buttons))

        # Separator line above footer (visible)
        c.add_item(ui.Separator(visible=True))

        # Footer
        c.add_item(ui.TextDisplay(f"-# {FOOTER_TEXT}"))

        view.add_item(c)

        try:
            await message.channel.send(view=view)
        except discord.Forbidden:
            pass
        except Exception as e:
            print(f"[MentionReply] Error: {e}")


async def setup(bot: commands.Bot):
    await bot.add_cog(MentionReply(bot))