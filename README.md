# PasarGuard Admin Telegram Bot

A comprehensive Telegram bot for managing VPN users on a PasarGuard (or Marzban) panel. This bot allows administrators to manage users, monitor system status, and handle subscriptions directly from Telegram.

## Features

- **User Management**: Create, view, update, delete, and renew users.
- **System Monitoring**: View real-time system statistics (CPU, RAM, Uptime).
- **Secure**: Restricts access to specific Telegram User IDs.
- **Interactive UI**: Easy-to-use menu system with inline buttons.

## Prerequisites

- Python 3.9+
- A running PasarGuard or Marzban panel instance.
- A Telegram Bot Token (from @BotFather).

## Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/pasarguard-telegram-bot.git
   cd pasarguard-telegram-bot
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure the environment:**
   Copy `.env.example` to `.env` and fill in your details.
   ```bash
   cp .env.example .env
   ```

   Edit `.env`:
   - `BOT_TOKEN`: Your Telegram Bot Token.
   - `PANEL_URL`: The URL of your PasarGuard panel (e.g., `https://panel.example.com`).
   - `ADMIN_USERNAME`: Your panel admin username.
   - `ADMIN_PASSWORD`: Your panel admin password.
   - `SUDO_USERS`: Comma-separated list of Telegram User IDs allowed to use the bot.

   *To find your Telegram User ID, you can use @userinfobot on Telegram.*

## Usage

Run the bot:
```bash
python bot.py
```

## Commands

- `/start`: Initialize the bot and show the main menu.
- `/cancel`: Cancel the current operation (e.g., user creation).

## Project Structure

- `bot.py`: Main bot application and handlers.
- `api_client.py`: Client for interacting with the PasarGuard API.
- `config.py`: Configuration loader.
- `utils.py`: Utility functions.

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.

## License

[MIT](https://choosealicense.com/licenses/mit/)
