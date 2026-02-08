# Deployment Guide

## Why not Vercel?
Vercel is designed for **Serverless Functions** and frontend applications. It has strict execution time limits (usually 10-60 seconds) and shuts down your code when it's idle.
This Telegram Bot uses `ConversationHandler` (for login steps) which stores user state in memory. On Vercel:
1. The bot would "sleep" and lose all login sessions instantly.
2. Long-polling (which this bot uses) is not supported on Vercel.
3. Webhooks on Vercel require a database to store conversation state, which adds significant complexity.

## Recommended Deployment: Docker (VPS)
Since you likely have a VPS for your PasarGuard Panel, the best place to run this bot is **on the same server**.

### Steps to Deploy
1. **Upload** this project folder to your server (e.g., using SCP or FileZilla).
2. **Install Docker** (if not already installed):
   ```bash
   curl -fsSL https://get.docker.com | sh
   ```
3. **Run the Bot**:
   ```bash
   cd pasargaurd-telegram-bot
   docker compose up -d
   ```

The bot will run in the background, restart automatically if the server reboots, and persist user logins in the `bot_persistence` file.

## Logs
To see logs:
```bash
docker compose logs -f
```

## Update
To update the bot after changing code:
```bash
docker compose build
docker compose up -d
```
