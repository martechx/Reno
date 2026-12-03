"""Per-server bot nickname customization without a Premium gate."""

import discord
from discord.ext import commands


class CustomBot(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.group(name="custombot", aliases=["cb"], invoke_without_command=True)
    @commands.guild_only()
    @commands.has_guild_permissions(administrator=True)
    async def custombot(self, ctx: commands.Context):
        await ctx.send(
            "**Reno server nickname**\n"
            f"`{ctx.prefix}custombot name <nickname>` - set Reno nickname in this server\n"
            f"`{ctx.prefix}custombot reset` - restore the default bot name"
        )

    @custombot.command(name="name")
    async def custombot_name(self, ctx: commands.Context, *, nickname: str):
        if len(nickname) > 32:
            return await ctx.send("Nickname must be 32 characters or fewer.")
        me = ctx.guild.me
        if me is None:
            return await ctx.send("I could not resolve my server member record.")
        if not me.guild_permissions.manage_nicknames:
            return await ctx.send("I need Manage Nicknames permission.")
        try:
            await me.edit(nick=nickname, reason=f"Nickname changed by {ctx.author} ({ctx.author.id})")
        except discord.Forbidden:
            return await ctx.send("Discord rejected the change. Check my role position and Manage Nicknames permission.")
        except discord.HTTPException as exc:
            return await ctx.send(f"Discord could not update the nickname: {exc}")
        await ctx.send(f"Reno nickname is now {discord.utils.escape_markdown(nickname)} in this server.")

    @custombot.command(name="reset")
    async def custombot_reset(self, ctx: commands.Context):
        me = ctx.guild.me
        if me is None:
            return await ctx.send("I could not resolve my server member record.")
        if not me.guild_permissions.manage_nicknames:
            return await ctx.send("I need Manage Nicknames permission.")
        try:
            await me.edit(nick=None, reason=f"Nickname reset by {ctx.author} ({ctx.author.id})")
        except discord.Forbidden:
            return await ctx.send("Discord rejected the reset. Check my role position and Manage Nicknames permission.")
        except discord.HTTPException as exc:
            return await ctx.send(f"Discord could not reset the nickname: {exc}")
        await ctx.send("Reno server nickname has been reset.")


async def setup(bot: commands.Bot):
    await bot.add_cog(CustomBot(bot))
