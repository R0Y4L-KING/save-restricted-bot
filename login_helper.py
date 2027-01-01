"""
Login helper bot.

Run this on a host whose IP Telegram accepts for login codes (e.g. Render).
It only handles /login, /logout, /cancel and /qrlogin, and writes the
resulting session string into the SAME MongoDB (DB_URI / DB_NAME) that the
main bot reads - so after logging in here, the main bot is authorised too.

Required env: BOT_TOKEN (this helper bot's own token), API_ID, API_HASH,
              DB_URI, DB_NAME, ADMINS
"""
import asyncio
import os

from pyrogram import Client, filters, enums
from pyrogram.handlers import MessageHandler
from pyrogram.types import Message

from config import API_ID, API_HASH
from logger import LOGGER

logger = LOGGER(__name__)

TOKEN = os.environ.get("LOGIN_BOT_TOKEN") or os.environ.get("BOT_TOKEN")
MAIN_BOT = os.environ.get("MAIN_BOT_USERNAME", "")

app = Client("login_helper", api_id=API_ID, api_hash=API_HASH, bot_token=TOKEN)

# --- register the login handlers from cantarella/session.py -----------------
import cantarella.session as session_mod  # noqa: E402

for _name in dir(session_mod):
    _fn = getattr(session_mod, _name)
    for _h, _g in getattr(_fn, "handlers", []) or []:
        app.add_handler(_h, _g)

START_TEXT = (
    "<b>🔑 Login Helper</b>\n\n"
    "Yahan <code>/login</code> bhejo — OTP Telegram app me aayega, "
    "code <b>spaces</b> ke saath bhejo (<code>1 2 3 4 5</code>).\n\n"
    "Login hone ke baad session save ho jaata hai — phir main bot pe wapas "
    "jaake link bhejo.\n\n"
    "• <code>/login</code> — login karo\n"
    "• <code>/logout</code> — session hatao\n"
    "• <code>/qrlogin</code> — QR se login\n"
    "• <code>/cancel</code> — cancel"
)


async def start_cmd(bot: Client, message: Message):
    await message.reply(START_TEXT, parse_mode=enums.ParseMode.HTML)


app.add_handler(MessageHandler(start_cmd, filters.command("start") & filters.private))


# --- keep Render's web service alive (needs a port) -------------------------
try:
    from keep_alive import keep_alive
    keep_alive()
except Exception as e:  # noqa: BLE001
    logger.warning(f"keep_alive not started: {e}")


if __name__ == "__main__":
    logger.info("Login helper bot starting...")
    app.run()
