import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PANEL_URL = os.getenv("PANEL_URL", "https://panel.example.com")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
SUDO_USERS = [int(id) for id in os.getenv("SUDO_USERS", "").split(",") if id]

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in environment variables")
if not PANEL_URL:
    raise ValueError("PANEL_URL is not set in environment variables")
