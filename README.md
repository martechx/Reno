# Reno — Discord Multipurpose Bot

Reno is a Python Discord gateway bot with moderation, purge, tickets, antinuke, automod, logging, autorole, autoresponder, reaction roles, giveaways, embeds, and utility commands. The default command prefix is `.`. Members can also run registered commands without a prefix in every server; normal command permissions still apply. There is no Premium tier or paid feature lock.

## Deploy on JustRunMyApp

Use Python 3.10 or newer.

1. Create a new Python application and upload this ZIP as one application.
2. Set the application start command to `python -u main.py`.
3. Add these Environment Variables in the app settings (do not put secrets into the ZIP):
   - `DISCORD_TOKEN` — the bot token from your own Discord application.
   - `OWNER_IDS` — your Discord user ID; multiple IDs can be comma-separated.
   - `BOT_PREFIX` — `.`
   - `RENO_DATA_DIR` — `/data`
   - `PYTHONUNBUFFERED` — `1`
   - `AUTO_UPLOAD_EMOJIS` — `true`
   - `CLIENT_ID` — your Discord Application ID from Developer Portal → General Information (used for first-start emoji upload)
4. Attach a persistent volume mounted at `/data`. Reno stores SQLite databases and configuration JSON files there. Without persistent storage, this data may be lost when the app is recreated or redeployed.
5. In the Discord Developer Portal, enable **Message Content Intent**, **Server Members Intent**, and **Presence Intent** for this bot. These match the intents Reno requests.
6. Invite the bot to your server and grant the permissions required for the features you plan to use. Keep its role below roles it should not manage.
7. Start the application and check the deployment logs. Test `.help`, `.ping`, and the moderation/ticket features in a private test server first. Antinuke quick setup uses conservative repeated-action thresholds; whitelist trusted moderators before enabling it in a live server, then review active filters with `.antinuke filters`.

Reno is a gateway worker and does not host a public website or HTTP server, so no inbound public port is required.

## Optional environment variables

- `SUPPORT_SERVER`, `INVITE_URL`, `WEBSITE`, `STATUS_PAGE`: links displayed by optional help/welcome UI.
- `AUTO_UPLOAD_EMOJIS=false`: disables application-emoji upload (the bot will use portable Unicode icons instead). With the default `true`, `CLIENT_ID` is required for the best icon compatibility. The uploaded emoji cache is stored under `/data` and survives redeploys when the persistent volume is configured.
- `WEBHOOK_COMMANDS`, `WEBHOOK_GUILD_JOIN`, `WEBHOOK_GUILD_LEAVE`, `WEBHOOK_ERRORS`, `WEBHOOK_READY`: optional Discord webhook URLs for logging. Only use newly created webhooks that you control.

## Important notes

- Never upload `.env` or share `DISCORD_TOKEN` in chat, screenshots, logs, or source control. If a token or webhook URL has been exposed, regenerate it in Discord before use.
- Set your own `OWNER_IDS`. If it is empty, owner-only commands will not be assigned to your account.
- The default prefix is `.`, and the prefix can be changed per server using the prefix-management command. Prefixless command execution is available to everyone; server command permissions are still enforced.
- Server administrators can use `custombot name <nickname>` and `custombot reset` to set Reno’s server nickname. Discord does not expose per-server bot avatar/banner customization through this bot-member endpoint.
- This package is prepared for deployment, but it still needs to be tested with your Discord application, server permissions, and host runtime.
- `devjsk` developer shell/eval commands were removed from this build for security. Existing upstream license/author attribution, where present, should be retained.
