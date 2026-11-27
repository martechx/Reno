# Reno — Discord Multipurpose Bot

Reno is a Python Discord gateway bot with moderation, purge, tickets, antinuke, automod, logging, autorole, autoresponder, reaction roles, giveaways, embeds, and utility commands. The default command prefix is `.`.

## Runtime checks

- Python 3.10+ (Docker image uses Python 3.12).
- Start command: `python -u main.py`.
- Required secret: `DISCORD_TOKEN`.
- Set `OWNER_IDS` to your numeric Discord user ID.
- Enable Message Content Intent, Server Members Intent, and Presence Intent in the Discord Developer Portal.
- Reno is a gateway worker; it does not require an inbound HTTP port.

## Deploy on Fly.io

The repository includes a Dockerfile and `fly.toml`.

1. Create a Fly.io app in the `evxxan` organization, choosing a globally available app name.
2. Create a 1 GB persistent volume in the `sin` region: `fly volumes create reno_data --region sin --size 1 --app YOUR_APP_NAME`.
3. Set secrets: `fly secrets set DISCORD_TOKEN=... OWNER_IDS=... --app YOUR_APP_NAME`. Add `CLIENT_ID=...` only if you want application emoji upload.
4. Deploy: `fly deploy --app YOUR_APP_NAME --org evxxan`.
5. Check startup: `fly logs --app YOUR_APP_NAME`. A successful connection prints `Reno is Online!`.

The volume is mounted at `/data`; SQLite databases and JSON configuration are stored there. Do not run multiple bot Machines against the same SQLite volume.

## Deploy on JustRunMyApp

1. Create a Python application and upload the project.
2. Set the start command to `python -u main.py`.
3. Add `DISCORD_TOKEN`, `OWNER_IDS`, `BOT_PREFIX=.`, `RENO_DATA_DIR=/data`, and `PYTHONUNBUFFERED=1` as environment variables.
4. Attach persistent storage at `/data`.
5. Enable the three Discord gateway intents listed above.

## Optional environment variables

- `CLIENT_ID`: Discord Application ID, used for optional application-emoji upload.
- `AUTO_UPLOAD_EMOJIS=true`: enables first-start application emoji upload; set false to use bundled fallbacks.
- `SUPPORT_SERVER`, `INVITE_URL`, `WEBSITE`, `STATUS_PAGE`: links displayed in help/welcome UI.
- `NOPREFIX_LOG_CHANNEL_ID`, `NOPREFIX_CLAIM_CHANNEL_ID`: optional NoPrefix system channels; 0 disables each.
- `WEBHOOK_COMMANDS`, `WEBHOOK_GUILD_JOIN`, `WEBHOOK_GUILD_LEAVE`, `WEBHOOK_ERRORS`, `WEBHOOK_READY`: optional Discord webhook URLs.

## Security

Never commit `.env`, bot tokens, or webhook URLs. If a token or webhook URL is exposed, regenerate it in Discord. Keep Reno's bot role below roles it should not manage. Test moderation and antinuke settings in a private server before enabling them in a live community.

This project has passed Python syntax compilation and JSON parsing in the current review. Runtime behavior still requires dependency installation and a real Discord test environment.
