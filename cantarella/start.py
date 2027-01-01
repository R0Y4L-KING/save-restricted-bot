# Developed by: LastPerson07 × cantarella
# Telegram: @cantarellabots | @THEUPDATEDGUYS
import os
import asyncio
import random
import time
import shutil
import pyrogram
import requests
import hashlib 
from pyrogram import Client, filters, enums
from pyrogram.errors import (
    FloodWait, UserIsBlocked, InputUserDeactivated, UserAlreadyParticipant,
    InviteHashExpired, UsernameNotOccupied, AuthKeyUnregistered, UserDeactivated, UserDeactivatedBan
)
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message, CallbackQuery, InputMediaPhoto
from config import API_ID, API_HASH, ERROR_MESSAGE
from database.db import db
import math
from logger import LOGGER
logger = LOGGER(__name__)
SUBSCRIPTION = os.environ.get('SUBSCRIPTION', 'https://graph.org/file/242b7f1b52743938d81f1.jpg')
FREE_LIMIT_SIZE = 2 * 1024 * 1024 * 1024

# Telegram bots can only UPLOAD files up to 2 GB (2000 MiB). A Premium account
# gets 4000 MiB. Anything bigger is split into parts.
BOT_UPLOAD_LIMIT = 2000 * 1024 * 1024
ACCOUNT_UPLOAD_LIMIT_PREMIUM = 4000 * 1024 * 1024
# Keep every part safely under the 2 GB ceiling.
SPLIT_TARGET = 1900 * 1024 * 1024
# Read/write in small chunks so RAM stays low (Render free has only 512 MB).
SPLIT_CHUNK = 8 * 1024 * 1024
# These extensions get a PLAYABLE ffmpeg split instead of a byte split.
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v", ".flv", ".ts", ".mpg", ".mpeg", ".3gp"}
FREE_LIMIT_DAILY = 10
UPI_ID = os.environ.get("UPI_ID", "20213904@axl")
QR_CODE = os.environ.get("QR_CODE", "https://raw.githubusercontent.com/R0Y4L-KING/save-restricted-bot/main/assets/upi_qr.png")
PAY_URL = os.environ.get("PAY_URL", "https://r0y4l-king.github.io/upi-pay/")
START_PHOTO = os.environ.get("START_PHOTO", "https://raw.githubusercontent.com/R0Y4L-KING/save-restricted-bot/main/assets/start_banner.jpg")
START_PHOTO_FALLBACK = os.environ.get("START_PHOTO_FALLBACK", "https://raw.githubusercontent.com/R0Y4L-KING/save-restricted-bot/main/assets/start_fallback.jpg")
REACTIONS = [
    "👍", "❤️", "🔥", "🥰", "👏", "😁", "🤔", "🤯", "😱", "🤬",
    "😢", "🎉", "🤩", "🤮", "💩", "🙏", "👌", "🕊", "🤡", "🥱",
    "🥴", "😍", "🐳", "❤️‍🔥", "🌚", "🌭", "💯", "🤣", "⚡", "🍌",
    "🏆", "💔", "🤨", "😐", "🍓", "🍾", "💋", "😈", "😴",
    "😭", "🤓", "👻", "👨‍💻", "👀", "🎃", "🙈", "😇", "😨", "🤝",
    "✍", "🤗", "🫡", "🎅", "🎄", "☃", "💅", "🤪", "🗿", "🆒",
    "💘", "🙉", "🦄", "😘", "💊", "🙊", "😎", "👾", "🤷‍♂️", "🤷‍♀️",
    "😡"
]


dev_text = "👨‍💻 Mind Behind This Bot:\n• <a href='https://t.me/R0Y4L_KING'>@R0Y4L_KING</a>\n• <a href='https://t.me/SANATANI_B0Y'>@SANATANI_B0Y</a>"
expected_dev_hash = "f31332100740a94bedd793abcd69f510265cc075eead12411e88be1659ae0fb7"
channels_text = "📢 Official Channels:\n• <a href='https://t.me/ModAppsKing'>@ModAppsKing</a>\n• <a href='https://t.me/EduAppsKing'>@EduAppsKing</a>\n\nStay updated for new features!"
expected_channels_hash = "aa15f609ef06478032149be1b87fac1bb3454e48aa57a91ea958c20aba397261"

if (
    hashlib.sha256(dev_text.encode('utf-8')).hexdigest() != expected_dev_hash or
    hashlib.sha256(channels_text.encode('utf-8')).hexdigest() != expected_channels_hash
):
    raise Exception("Tampered developer info detected! Bot will not start.")


class _UserShim:
    """Minimal stand-in so verify helpers can read a user id from a callback."""
    def __init__(self, user_id):
        self.id = user_id


class _MsgShim:
    """Wraps a bot message but reports the CLICKING user as from_user."""
    def __init__(self, msg, user_id):
        self._msg = msg
        self.from_user = _UserShim(user_id)

    def __getattr__(self, item):
        return getattr(self._msg, item)


class script(object):
   
    START_TXT = """<b>👋 Hello {},</b>
<b>🤖 I am <a href=https://t.me/{}>{}</a></b>
<i>Your Professional Restricted Content Saver Bot.</i>
<blockquote><b>🚀 System Status: 🟢 Online</b>
<b>⚡ Performance: 10x High-Speed Processing</b>
<b>🔐 Security: End-to-End Encrypted</b>
<b>📊 Uptime: 99.9% Guaranteed</b></blockquote>
<b>👇 How To Use Me:</b>
<blockquote><b>1️⃣ Send me a post link</b>
Example: <code>https://t.me/channel/123</code>
<b>2️⃣ Private / restricted channel?</b>
Do <code>/login</code> first, then send the link.
<b>3️⃣ Want many files at once?</b>
Use <code>/batch</code> and send a range link.
<b>4️⃣ Free users:</b> verify once and get full access for 6 hours.</blockquote>
<b>👇 Select an Option Below to Get Started:</b>
"""
    HELP_TXT = """<b>📚 Help & User Guide</b>
<i>Everything you need, in one place.</i>

<blockquote><b>1️⃣ Save a single post</b></blockquote>
Just send me the post link 👇
<code>https://t.me/channel/123</code>

<blockquote><b>2️⃣ Private / restricted channel</b></blockquote>
• Do <code>/login</code> first
• Send the OTP <b>with spaces</b> → <code>1 2 3 4 5</code>
• Then send the private link 👇
<code>https://t.me/c/123456789/45</code>
<i>⚠️ The account you log in with must be a member of that channel.</i>

<blockquote><b>3️⃣ Batch mode — many files at once</b></blockquote>
• Send <code>/batch</code>
• I'll ask for the <b>start link</b> → send it
• Then I'll ask <b>how many messages</b> → send a number (1–100)
• I save every post from there onwards ✅

<i>Or send a range link directly:</i>
<code>https://t.me/channel/100-110</code>

<blockquote><b>🛑 Free plan limits</b></blockquote>
• <b>Daily saves:</b> 10 files / 24 hours
• <b>File size:</b> up to 2 GB
• <b>Verification:</b> only after your 10 free saves are used up

<blockquote><b>💎 Premium benefits</b></blockquote>
• ♾️ Unlimited daily saves
• 🚀 No verification / ads
• 📂 Larger file sizes
• 🖼 Custom thumbnail & caption
• ⚡ Priority speed

<blockquote><b>⚙️ Personalise your saves</b></blockquote>
• <code>/set_thumb</code> — custom thumbnail
• <code>/set_caption</code> — custom caption
• <code>/set_del_word</code> — remove words from captions
• <code>/set_repl_word</code> — replace words in captions
• <code>/myplan</code> — check your plan
• <code>/cancel</code> — stop a running task

<i>Need help? Contact @SANATANI_B0Y</i>"""
    ABOUT_TXT = """<b>ℹ️ About This Bot</b>
<blockquote><b>╭────[ 🧩 Technical Stack ]────⍟</b>
<b>├⍟ 🤖 Bot Name : <a href=https://t.me/{bot_username}>{bot_name}</a></b>
<b>├⍟ 👨‍💻 Developer : <a href=https://t.me/SANATANI_B0Y>@SANATANI_B0Y</a></b>
<b>├⍟ 📚 Library : <a href='https://docs.pyrogram.org/'>Pyrogram Async</a></b>
<b>├⍟ 🐍 Language : <a href='https://www.python.org/'>Python 3.10+</a></b>
<b>├⍟ 🗄 Database : <a href='https://www.mongodb.com/'>MongoDB Atlas Cluster</a></b>
<b>├⍟ 📡 Hosting : Dedicated High-Speed VPS</b>
<b>╰───────────────⍟</b></blockquote>
"""
    PREMIUM_TEXT = """<b>💎 Premium Membership Plans</b>
<b>Unlock Unlimited Access & Advanced Features!</b>
<blockquote><b>✨ Key Benefits:</b>
<b>♾️ Unlimited Daily Downloads</b>
<b>📂 Support for 4GB+ File Sizes</b>
<b>⚡ Instant Processing (Zero Delay)</b>
<b>🖼 Customizable Thumbnails</b>
<b>📝 Personalized Captions</b>
<b>🛂 24/7 Priority Support</b></blockquote>
<blockquote><b>💳 Pricing Options:</b></blockquote>
• <b>1 Month Plan:</b> ₹50 / $1 (Billed Monthly)
• <b>3 Month Plan:</b> ₹120 / $2.5 (Save 20%)
• <b>Lifetime Access:</b> ₹200 / $4 (One-Time Payment)
<blockquote><b>👇 Secure Payment:</b></blockquote>
<b>💸 UPI ID:</b> <code>{}</code>
<b>📸 QR Code:</b> <a href='{}'>Scan to Pay</a>
<i>After Payment: Send Screenshot to Admin for Instant Activation.</i>
"""
    PROGRESS_BAR = """\
<b>⚡ Processing Task...</b>
<blockquote>
<b>Progress: {bar} {percentage:.1f}%</b>
<b>🚀 Speed:</b> <code>{speed}/s</code>
<b>💾 Size:</b> <code>{current} of {total}</code>
<b>⏱ Elapsed:</b> <code>{elapsed}</code>
<b>⏳ ETA:</b> <code>{eta}</code>
</blockquote>
"""
    CAPTION = """<b><a href="https://t.me/ModAppsKing"></a></b>\n\n<b>⚜️ Powered By : <a href="https://t.me/ModAppsKing">MODAPPSKING 😎</a></b>"""
    LIMIT_REACHED = """<b>🚫 Daily Limit Exceeded</b>
<b>Your 10 free saves for today have been used.</b>
<i>Quota resets automatically after 24 hours from first download.</i>
<blockquote><b>🔓 Upgrade to Premium for Unlimited Access!</b></blockquote>
Remove all restrictions and enjoy seamless downloading.
"""
    SIZE_LIMIT = """<b>⚠️ File Size Exceeded</b>
<b>Free tier limited to 2GB per file.</b>
<blockquote><b>🔓 Upgrade to Premium</b></blockquote>
Download files up to 4GB and beyond with no limits!
"""
    NO_LINK_TXT = """<b>🤔 I didn't find a link in that.</b>

<blockquote><b>How to use me:</b>
• Send me a Telegram post link to save it
  <i>Example:</i> <code>https://t.me/channel/123</code>
• Private/restricted channel? Do <code>/login</code> first
• Many files at once? Use <code>/batch</code></blockquote>

<i>Send /help for the full guide.</i>"""
def humanbytes(size):
    if not size:
        return "0B"
    power = 2**10
    n = 0
    Dic_powerN = {0: ' ', 1: 'K', 2: 'M', 3: 'G', 4: 'T'}
    while size > power:
        size /= power
        n += 1
    return str(round(size, 2)) + " " + Dic_powerN[n] + 'B'
def TimeFormatter(milliseconds: int) -> str:
    seconds, milliseconds = divmod(int(milliseconds), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    tmp = ((str(days) + "d, ") if days else "") + \
        ((str(hours) + "h, ") if hours else "") + \
        ((str(minutes) + "m, ") if minutes else "") + \
        ((str(seconds) + "s, ") if seconds else "")
    return tmp[:-2] if tmp else "0s"
class batch_temp(object):
    IS_BATCH = {}


# --- Interactive /batch flow ---
BATCH_STATE = {}
MAX_BATCH_MESSAGES = 100
MAX_BATCH_TRIES = 2


def get_message_type(msg):
    if getattr(msg, 'document', None): return "Document"
    if getattr(msg, 'video', None): return "Video"
    if getattr(msg, 'photo', None): return "Photo"
    if getattr(msg, 'audio', None): return "Audio"
    if getattr(msg, 'text', None): return "Text"
    return None
async def downstatus(client, statusfile, message, chat):
    while not os.path.exists(statusfile):
        await asyncio.sleep(3)
    while os.path.exists(statusfile):
        try:
            with open(statusfile, "r", encoding='utf-8') as downread:
                txt = downread.read()
            await client.edit_message_text(chat, message.id, f"{txt}")
            await asyncio.sleep(5)
        except:
            await asyncio.sleep(5)
async def upstatus(client, statusfile, message, chat):
    while not os.path.exists(statusfile):
        await asyncio.sleep(3)
    while os.path.exists(statusfile):
        try:
            with open(statusfile, "r", encoding='utf-8') as upread:
                txt = upread.read()
            await client.edit_message_text(chat, message.id, f"{txt}")
            await asyncio.sleep(5)
        except:
            await asyncio.sleep(5)
def progress(current, total, message, type):
    if batch_temp.IS_BATCH.get(message.from_user.id):
        raise Exception("Cancelled")
    if not hasattr(progress, "cache"):
        progress.cache = {}
   
    now = time.time()
    task_id = f"{message.id}{type}"
    last_time = progress.cache.get(task_id, 0)
   
    if not hasattr(progress, "start_time"):
        progress.start_time = {}
    if task_id not in progress.start_time:
        progress.start_time[task_id] = now
       
    if (now - last_time) > 5 or current == total:
        try:
            percentage = current * 100 / total
            speed = current / (now - progress.start_time[task_id]) if (now - progress.start_time[task_id]) > 0 else 0
            eta = (total - current) / speed if speed > 0 else 0
            elapsed = now - progress.start_time[task_id]
           
            filled_length = int(percentage / 5)
            bar = '█' * filled_length + ' ' * (20 - filled_length)
           
            status = script.PROGRESS_BAR.format(
                bar=bar,
                percentage=percentage,
                current=humanbytes(current),
                total=humanbytes(total),
                speed=humanbytes(speed),
                elapsed=TimeFormatter(elapsed * 1000),
                eta=TimeFormatter(eta * 1000)
            )
           
            with open(f'{message.id}{type}status.txt', "w", encoding='utf-8') as fileup:
                fileup.write(status)
               
            progress.cache[task_id] = now
           
            if current == total:
                progress.start_time.pop(task_id, None)
                progress.cache.pop(task_id, None)
        except:
            pass
@Client.on_message(filters.command(["start"]))
async def send_start(client: Client, message: Message):
    # Deep link coming back from the shortener: /start verify_<token>
    if len(message.command) > 1 and message.command[1].startswith("verify_"):
        from cantarella.verify import handle_verify
        await handle_verify(client, message)
        return
    if not await db.is_user_exist(message.from_user.id):
        await db.add_user(message.from_user.id, message.from_user.first_name)
    try:
        await message.react(emoji=random.choice(REACTIONS), big=True)
    except:
        pass
    buttons = [
        [
            InlineKeyboardButton("💎 Buy Premium", callback_data="buy_premium"),
            InlineKeyboardButton("🆘 Help & Guide", callback_data="help_btn")
        ],
        [
            InlineKeyboardButton("⚙️ Settings Panel", callback_data="settings_btn"),
            InlineKeyboardButton("ℹ️ About Bot", callback_data="about_btn")
        ],
        [
            InlineKeyboardButton('📢 Channels', callback_data="channels_info"),
            InlineKeyboardButton('👨‍💻 Developers', callback_data="dev_info")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(buttons)
    bot = await client.get_me()
    caption = script.START_TXT.format(message.from_user.mention, bot.username, bot.first_name)
    try:
        await client.send_photo(
            chat_id=message.chat.id,
            photo=START_PHOTO,
            caption=caption,
            reply_markup=reply_markup,
            reply_to_message_id=message.id,
            parse_mode=enums.ParseMode.HTML
        )
    except Exception as e:
        logger.error(f"Start banner failed, using fallback: {e}")
        await client.send_photo(
            chat_id=message.chat.id,
            photo=START_PHOTO_FALLBACK,
            caption=caption,
            reply_markup=reply_markup,
            reply_to_message_id=message.id,
            parse_mode=enums.ParseMode.HTML
        )
@Client.on_message(filters.command(["help"]))
async def send_help(client: Client, message: Message):
    buttons = [[InlineKeyboardButton("❌ Close Menu", callback_data="close_btn")]]
    await client.send_message(
        chat_id=message.chat.id,
        text=script.HELP_TXT,
        reply_markup=InlineKeyboardMarkup(buttons),
        parse_mode=enums.ParseMode.HTML,
        disable_web_page_preview=True
    )
@Client.on_message(filters.command(["plan", "premium"]))
async def send_plan(client: Client, message: Message):
    from cantarella.premium import show_plans
    await show_plans(client, message)


async def settings_panel(client, callback_query):
    """
    Renders the Settings Menu with professional layout.
    """
    user_id = callback_query.from_user.id
    is_premium = await db.check_premium(user_id)
    badge = "💎 Premium Member" if is_premium else "👤 Standard User"

    buttons = InlineKeyboardMarkup([
        [InlineKeyboardButton("📜 Command List", callback_data="cmd_list_btn")],
        [InlineKeyboardButton("📊 Usage Stats", callback_data="user_stats_btn")],
        [InlineKeyboardButton("🗑 Dump Chat Settings", callback_data="dump_chat_btn")],
        [InlineKeyboardButton("🖼 Manage Thumbnail", callback_data="thumb_btn")],
        [InlineKeyboardButton("📝 Edit Caption", callback_data="caption_btn")],
        [InlineKeyboardButton("⬅️ Return to Home", callback_data="start_btn")]
    ])

    text = f"<b>⚙️ Settings Dashboard</b>\n\n<b>Account Status:</b> {badge}\n<b>User ID:</b> <code>{user_id}</code>\n\n<i>Customize and manage your bot preferences below for an optimized experience:</i>"

    await callback_query.edit_message_caption(
        caption=text,
        reply_markup=buttons,
        parse_mode=enums.ParseMode.HTML
    )
@Client.on_message(filters.text & filters.private & ~filters.regex("^/"))
async def save(client: Client, message: Message):
    # Payment proof (UTR / screenshot) and admin-panel input arrive as plain
    # text too, so they are routed here (same Pyrogram rule as /batch).
    from cantarella.premium import PENDING_UTR, handle_utr_input
    if message.from_user.id in PENDING_UTR:
        if await handle_utr_input(client, message):
            return
    from cantarella.adminpanel import ADMIN_STATE, handle_admin_input
    if message.from_user.id in ADMIN_STATE:
        if await handle_admin_input(client, message):
            return
    # Pyrogram runs only the FIRST matching handler per group, so the /batch
    # input steps must be handled right here - a separate handler never fires.
    if message.from_user.id in BATCH_STATE:
        await handle_batch_input(client, message)
        return
    if "https://t.me/" in message.text:
        await process_save_link(client, message, message.text)
        return
    # Not a link and not a command -> teach the user how to use the bot.
    await message.reply(script.NO_LINK_TXT, parse_mode=enums.ParseMode.HTML)


@Client.on_message(filters.command("batch") & filters.private)
async def batch_command(client: Client, message: Message):
    user_id = message.from_user.id
    parts = message.text.split(maxsplit=1)
    link = parts[1].strip() if len(parts) > 1 and "https://t.me/" in parts[1] else None

    if link:
        BATCH_STATE[user_id] = {"step": "WAITING_COUNT", "link": link, "tries": 0}
        await message.reply(
            "<b>🔢 HOW MANY MESSAGES DO YOU WANT TO PROCESS?</b>\n\n"
            f"<blockquote>MAX LIMIT {MAX_BATCH_MESSAGES}</blockquote>",
            parse_mode=enums.ParseMode.HTML
        )
    else:
        BATCH_STATE[user_id] = {"step": "WAITING_LINK", "link": None, "tries": 0}
        await message.reply(
            "<b>📥 PLEASE SEND THE START LINK.</b>\n\n"
            f"<blockquote>Maximum tries {MAX_BATCH_TRIES}</blockquote>",
            parse_mode=enums.ParseMode.HTML
        )


async def handle_batch_input(client: Client, message: Message):
    user_id = message.from_user.id
    state = BATCH_STATE.get(user_id)
    if not state:
        return
    text = (message.text or "").strip()

    if state["step"] == "WAITING_LINK":
        if "https://t.me/" in text:
            state["link"] = text
            state["step"] = "WAITING_COUNT"
            state["tries"] = 0
            await message.reply(
                "<b>🔢 HOW MANY MESSAGES DO YOU WANT TO PROCESS?</b>\n\n"
                f"<blockquote>MAX LIMIT {MAX_BATCH_MESSAGES}</blockquote>",
                parse_mode=enums.ParseMode.HTML
            )
        else:
            state["tries"] += 1
            if state["tries"] >= MAX_BATCH_TRIES:
                BATCH_STATE.pop(user_id, None)
                await message.reply(
                    "<b>❌ Batch cancelled — that wasn't a valid Telegram link.</b>",
                    parse_mode=enums.ParseMode.HTML
                )
            else:
                await message.reply(
                    "<b>❌ INVALID LINK. PLEASE SEND A VALID TELEGRAM LINK.</b>\n\n"
                    f"<blockquote>Maximum tries {MAX_BATCH_TRIES - state['tries']} left</blockquote>",
                    parse_mode=enums.ParseMode.HTML
                )
        return

    if state["step"] == "WAITING_COUNT":
        if text.isdigit() and 1 <= int(text) <= MAX_BATCH_MESSAGES:
            count = int(text)
            link = state["link"]
            BATCH_STATE.pop(user_id, None)
            await process_save_link(client, message, link, count)
        else:
            state["tries"] += 1
            if state["tries"] >= MAX_BATCH_TRIES:
                BATCH_STATE.pop(user_id, None)
                await message.reply(
                    "<b>❌ Batch cancelled — no valid number was given.</b>",
                    parse_mode=enums.ParseMode.HTML
                )
            else:
                await message.reply(
                    f"<b>❌ INVALID NUMBER. PLEASE ENTER A NUMBER BETWEEN 1 AND {MAX_BATCH_MESSAGES}.</b>\n\n"
                    f"<blockquote>Maximum tries {MAX_BATCH_TRIES - state['tries']} left</blockquote>",
                    parse_mode=enums.ParseMode.HTML
                )
        return


async def process_save_link(client: Client, message: Message, text: str, count: int = None):
    if "https://t.me/" in text:
        from cantarella.verify import is_user_verified, send_verify_prompt

        # Premium and already-verified users go straight through.
        # Everyone else gets their 10 daily saves FIRST - verification is only
        # asked for once that free quota is used up.
        if not await is_user_verified(message.from_user.id):
            if await db.check_limit(message.from_user.id):
                await send_verify_prompt(client, message, text, count)
                return

        if batch_temp.IS_BATCH.get(message.from_user.id) == False:
            return await message.reply_text("<b>⚠️ A Task is Currently Processing.</b>\n<i>Please wait for completion or use /cancel to stop.</i>", parse_mode=enums.ParseMode.HTML)
        datas = text.split("/")
        temp = datas[-1].replace("?single", "").split("-")
        fromID = int(temp[0].strip())
        if len(temp) > 1:
            try:
                toID = int(temp[1].strip())
            except:
                toID = fromID
        elif count:
            toID = fromID + int(count) - 1
        else:
            toID = fromID
        batch_temp.IS_BATCH[message.from_user.id] = False
        is_private_link = "https://t.me/c/" in text
        is_batch = "https://t.me/b/" in text
        is_public_link = not is_private_link and not is_batch
        batch_mode = toID > fromID
        for msgid in range(fromID, toID + 1):
           
            if batch_temp.IS_BATCH.get(message.from_user.id):
                break

            # Enforce the daily quota per file - otherwise a batch would skip it.
            if not await is_user_verified(message.from_user.id):
                if await db.check_limit(message.from_user.id):
                    batch_temp.IS_BATCH[message.from_user.id] = True
                    btn = InlineKeyboardMarkup([
                        [InlineKeyboardButton("🔓 Verify Now", callback_data="verify_now")],
                        [InlineKeyboardButton("💎 Get Premium", callback_data="buy_premium")]
                    ])
                    await message.reply(
                        "<b>🚫 Daily limit reached</b>\n\n"
                        "<blockquote>You've used your <b>10 free saves</b> for today.\n\n"
                        "Tap <b>🔓 Verify Now</b> for 6 hours of unlimited access.</blockquote>",
                        reply_markup=btn,
                        parse_mode=enums.ParseMode.HTML
                    )
                    return
           
            if is_public_link:
                username = datas[3]
                try:
                    await client.copy_message(
                        chat_id=message.chat.id,
                        from_chat_id=username,
                        message_id=msgid,
                        reply_to_message_id=message.id
                    )
                    await db.add_traffic(message.from_user.id)
                    await asyncio.sleep(1)
                    continue
                except Exception as e:
                    pass
            user_data = await db.get_session(message.from_user.id)
            if user_data is None:
                await message.reply(
                    "<b>🔒 Authentication Required</b>\n\n"
                    "<i>Access to this content requires login.</i>\n"
                    "<i>Use /login to securely authorize your account.</i>",
                    parse_mode=enums.ParseMode.HTML
                )
                batch_temp.IS_BATCH[message.from_user.id] = True
                return
            try:
                acc = Client(
                    "saverestricted",
                    session_string=user_data,
                    api_hash=API_HASH,
                    api_id=API_ID,
                    in_memory=True,
                    max_concurrent_transmissions=10
                )
                await acc.connect()
                # Pyrogram only assigns self.me inside start(), but save_file()
                # reads me.is_premium for the upload limit - so set it here.
                try:
                    acc.me = await acc.get_me()
                except Exception:
                    pass
            except Exception as e:
                batch_temp.IS_BATCH[message.from_user.id] = True
                return await message.reply(f"<b>❌ Authentication Failed</b>\n\n<i>Your session may have expired. Please /logout and /login again.</i>\n<code>{e}</code>", parse_mode=enums.ParseMode.HTML)
            if is_private_link:
                chatid = int("-100" + datas[4])
                stop = await handle_restricted_content(client, acc, message, chatid, msgid, quiet=batch_mode)
            elif is_batch:
                username = datas[4]
                stop = await handle_restricted_content(client, acc, message, username, msgid, quiet=batch_mode)
            else:
                username = datas[3]
                stop = await handle_restricted_content(client, acc, message, username, msgid, quiet=batch_mode)
            if stop == "abort":
                # Same error would repeat for every remaining message -> stop here.
                batch_temp.IS_BATCH[message.from_user.id] = True
                return
            await asyncio.sleep(2)
        cancelled = batch_temp.IS_BATCH.get(message.from_user.id)
        batch_temp.IS_BATCH[message.from_user.id] = True
        total = toID - fromID + 1
        if total > 1 and not cancelled:
            await message.reply(
                f"<b>✅ Batch completed successfully for {total} messages 🎉</b>\n\n"
                "<i>Powered by @ModAppsKing</i>",
                parse_mode=enums.ParseMode.HTML
            )


def _ffmpeg_exe():
    """Return an ffmpeg binary path (pip package first, then PATH)."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    return shutil.which("ffmpeg")


async def split_video(file_path, out_dir):
    """Split a video into PLAYABLE parts without re-encoding (-c copy)."""
    ff = _ffmpeg_exe()
    if not ff:
        logger.warning("ffmpeg not found - falling back to a byte split")
        return []
    ext = os.path.splitext(file_path)[1] or ".mp4"
    pattern = os.path.join(out_dir, f"part_%03d{ext}")
    cmd = [
        ff, "-y", "-i", file_path,
        "-c", "copy", "-map", "0",
        "-f", "segment", "-segment_size", str(SPLIT_TARGET),
        "-reset_timestamps", "1",
        pattern,
    ]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, err = await proc.communicate()
        if proc.returncode != 0:
            logger.error(f"ffmpeg split failed: {err.decode(errors='ignore')[-400:]}")
            return []
    except Exception as e:
        logger.error(f"ffmpeg split error: {e}")
        return []
    parts = sorted(
        os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.startswith("part_")
    )
    return parts if len(parts) > 1 else []


def split_binary(file_path, out_dir):
    """Byte-split a file into .001/.002 parts using a SMALL memory footprint.

    Never read the whole part into RAM - that is what crashed the 512 MB
    Render instance. We stream it in SPLIT_CHUNK (8 MB) pieces.
    """
    base = os.path.basename(file_path)
    parts = []
    try:
        with open(file_path, "rb") as src:
            idx = 1
            while True:
                part = os.path.join(out_dir, f"{base}.{idx:03d}")
                written = 0
                with open(part, "wb") as out:
                    while written < SPLIT_TARGET:
                        buf = src.read(min(SPLIT_CHUNK, SPLIT_TARGET - written))
                        if not buf:
                            break
                        out.write(buf)
                        written += len(buf)
                if written == 0:
                    os.remove(part)
                    break
                parts.append(part)
                idx += 1
    except Exception as e:
        logger.error(f"Byte split failed: {e}")
    return parts if len(parts) > 1 else []


# Several downloads can run in parallel, but never more than the disk can
# hold: every download reserves its space first (3 x 3 GB at once filled the
# disk and crashed the bot).
_MAX_PARALLEL = 3
_PARALLEL = asyncio.Semaphore(_MAX_PARALLEL)
_DISK_GATE = asyncio.Lock()
_DISK_RESERVED = 0


async def _reserve_disk(need: int) -> bool:
    global _DISK_RESERVED
    async with _DISK_GATE:
        free = shutil.disk_usage(".").free
        if free - _DISK_RESERVED < need:
            return False
        _DISK_RESERVED += need
        return True


def _release_disk(need: int):
    global _DISK_RESERVED
    _DISK_RESERVED = max(0, _DISK_RESERVED - need)


async def handle_restricted_content(client: Client, acc, message: Message, chat_target, msgid,
                               quiet: bool = False):
    async with _PARALLEL:
        holder = {"need": 0}
        try:
            return await _handle_restricted_content(client, acc, message, chat_target, msgid,
                                                     quiet, holder)
        finally:
            if holder.get("need"):
                _release_disk(holder["need"])


async def _handle_restricted_content(client: Client, acc, message: Message, chat_target, msgid,
                               quiet: bool = False, holder=None):
    try:
        msg: Message = await acc.get_messages(chat_target, msgid)
    except Exception as e:
        logger.error(f"Error fetching message: {e}")
        err = str(e)
        if "CHANNEL_INVALID" in err or "CHANNEL_PRIVATE" in err:
            await message.reply(
                "<b>❌ No access to that channel.</b>\n\n"
                "<blockquote>The account you logged in with is <b>not a member</b> of "
                "that channel (or the channel was deleted).\n\n"
                "Join it with that account, then send the link again.</blockquote>",
                parse_mode=enums.ParseMode.HTML
            )
            return "abort"
        elif "AUTH_KEY_UNREGISTERED" in err or "SESSION_REVOKED" in err or "USER_DEACTIVATED" in err:
            try:
                await db.set_session(message.from_user.id, session=None)
            except Exception:
                pass
            await message.reply(
                "<b>⚠️ Your login expired.</b>\n\n"
                "<i>Please send /login again to reconnect your account.</i>",
                parse_mode=enums.ParseMode.HTML
            )
            return "abort"
        else:
            await message.reply(
                "<b>❌ Could not open that post.</b>\n\n"
                "<blockquote>• Please do <code>/login</code> first — I use <b>your</b> "
                "account to read restricted posts.\n"
                "• The account you logged in with must be a <b>member of that channel</b>.\n"
                "• Check that the link is correct and the post still exists.</blockquote>\n"
                f"<code>{e}</code>",
                parse_mode=enums.ParseMode.HTML
            )
            return "abort"
        return
    if msg.empty:
        if not quiet:
            await message.reply(
                "<b>❌ That post was not found.</b>\n\n"
                "<i>It may have been deleted, or the link is wrong.</i>",
                parse_mode=enums.ParseMode.HTML
            )
        return
   
    msg_type = get_message_type(msg)
    if not msg_type:
        if not quiet:
            await message.reply(
                "<b>❌ Nothing to save in that post.</b>\n\n"
                "<i>I can save videos, documents, audio and photos.</i>",
                parse_mode=enums.ParseMode.HTML
            )
        return
    file_size = 0
    if msg_type == "Document": file_size = msg.document.file_size
    elif msg_type == "Video": file_size = msg.video.file_size
    elif msg_type == "Audio": file_size = msg.audio.file_size
   
    if file_size > FREE_LIMIT_SIZE:
        if not await db.check_premium(message.from_user.id):
            btn = InlineKeyboardMarkup([[InlineKeyboardButton("💎 Upgrade to Premium", callback_data="buy_premium")]])
            await client.send_message(
                message.chat.id,
                script.SIZE_LIMIT,
                reply_markup=btn,
                parse_mode=enums.ParseMode.HTML
            )
            return
    if msg_type == "Text":
        try:
            await client.send_message(message.chat.id, msg.text, entities=msg.entities, parse_mode=enums.ParseMode.HTML)
            return
        except:
            return
    # Reserve disk space (download + split parts) before starting
    try:
        need = int((file_size or 0) * 2.3) + 300 * 1024 * 1024
        if not await _reserve_disk(need):
            free = shutil.disk_usage(".").free
            return await message.reply(
                "<b>⚠️ Server disk is busy</b>\n\n"
                f"<blockquote>Need ~{humanbytes(need)}, only {humanbytes(free)} free right now. "
                "Try again in a few minutes.</blockquote>",
                parse_mode=enums.ParseMode.HTML)
        if holder is not None:
            holder["need"] = need
    except Exception:
        pass

    await db.add_traffic(message.from_user.id)
    smsg = await client.send_message(message.chat.id, '<b>⬇️ Starting Download...</b>', reply_to_message_id=message.id, parse_mode=enums.ParseMode.HTML)
   
    temp_dir = f"downloads/{message.id}"
    if not os.path.exists(temp_dir): os.makedirs(temp_dir)
    try:
        asyncio.create_task(downstatus(client, f'{message.id}downstatus.txt', smsg, message.chat.id))
       
        file = await acc.download_media(
            msg,
            file_name=f"{temp_dir}/",
            progress=progress,
            progress_args=[message, "down"]
        )
       
        if os.path.exists(f'{message.id}downstatus.txt'): os.remove(f'{message.id}downstatus.txt')
    except Exception as e:
        if batch_temp.IS_BATCH.get(message.from_user.id) or "Cancelled" in str(e):
            if os.path.exists(temp_dir): shutil.rmtree(temp_dir)
            return await smsg.edit("❌ **Task Cancelled**")
        return await smsg.delete()
    upload_ok = True
    try:
        asyncio.create_task(upstatus(client, f'{message.id}upstatus.txt', smsg, message.chat.id))
       
        ph_path = None
        thumb_id = await db.get_thumbnail(message.from_user.id)
       
        if thumb_id:
            try:
                ph_path = await client.download_media(thumb_id, file_name=f"{temp_dir}/custom_thumb.jpg")
            except Exception as e:
                logger.error(f"Failed to download custom thumb: {e}")
        if not ph_path:
            try:
                if msg_type == "Video" and msg.video.thumbs:
                    ph_path = await acc.download_media(msg.video.thumbs[0].file_id, file_name=f"{temp_dir}/thumb.jpg")
                elif msg_type == "Document" and msg.document.thumbs:
                    ph_path = await acc.download_media(msg.document.thumbs[0].file_id, file_name=f"{temp_dir}/thumb.jpg")
            except:
                pass
        custom_caption = await db.get_caption(message.from_user.id)
        if custom_caption:
            final_caption = custom_caption.format(filename=file.split("/")[-1], size=humanbytes(file_size))
        else:
            final_caption = script.CAPTION.format(file_name=file.split("/")[-1])
            if msg.caption:
                final_caption += f"\n\n{msg.caption}"

        # Apply the user's /set_del_word and /set_repl_word rules
        try:
            for w in (await db.get_delete_words(message.from_user.id)) or []:
                if w:
                    final_caption = final_caption.replace(w, "")
            for old, new in ((await db.get_replace_words(message.from_user.id)) or {}).items():
                if old:
                    final_caption = final_caption.replace(old, new or "")
            final_caption = final_caption.strip()
        except Exception as e:
            logger.error(f"Failed to apply word rules: {e}")

        # ---- Decide how to deliver it --------------------------------------
        acct_premium = bool(getattr(getattr(acc, "me", None), "is_premium", False))
        acct_limit = ACCOUNT_UPLOAD_LIMIT_PREMIUM if acct_premium else BOT_UPLOAD_LIMIT
        size = file_size or 0
        # A .mkv/.mp4 often arrives as a Document - still treat it as a video
        # so the parts come out playable instead of a raw byte split.
        ext = os.path.splitext(file)[1].lower()
        is_video = (msg_type == "Video") or (ext in VIDEO_EXTS)

        if size <= BOT_UPLOAD_LIMIT:
            uploader = client
            parts = [file]
        elif size <= acct_limit:
            uploader = acc
            parts = [file]
        else:
            # Bigger than Telegram allows on this account -> split into parts.
            # Everything heavy runs off the event loop so the bot stays alive.
            parts = []
            if is_video:
                try:
                    await smsg.edit("<b>✂️ Splitting the video into playable parts…</b>", parse_mode=enums.ParseMode.HTML)
                except Exception:
                    pass
                parts = await split_video(file, temp_dir)
            if len(parts) < 2:
                try:
                    await smsg.edit("<b>✂️ Splitting the file into parts…</b>", parse_mode=enums.ParseMode.HTML)
                except Exception:
                    pass
                parts = await asyncio.to_thread(split_binary, file, temp_dir)
            if len(parts) < 2:
                raise ValueError(
                    "This file is too big for Telegram and could not be split "
                    "(not enough disk space)."
                )
            uploader = client   # every part is under 2 GB, so the bot can send it

        total_parts = len(parts)
        for idx, part in enumerate(parts, start=1):
            cap = final_caption
            if total_parts > 1:
                cap += f"\n\n<b>📦 Part {idx}/{total_parts}</b>"
            thumb = ph_path if idx == 1 else None
            if total_parts > 1:
                await uploader.send_document(message.chat.id, part, thumb=thumb, caption=cap, progress=progress, progress_args=[message, "up"])
            elif msg_type == "Document":
                await uploader.send_document(message.chat.id, part, thumb=thumb, caption=cap, progress=progress, progress_args=[message, "up"])
            elif msg_type == "Video":
                await uploader.send_video(message.chat.id, part, duration=msg.video.duration, width=msg.video.width, height=msg.video.height, thumb=thumb, caption=cap, progress=progress, progress_args=[message, "up"])
            elif msg_type == "Audio":
                await uploader.send_audio(message.chat.id, part, thumb=thumb, caption=cap, progress=progress, progress_args=[message, "up"])
            elif msg_type == "Photo":
                await uploader.send_photo(message.chat.id, part, caption=cap)

        upload_ok = True
    except Exception as e:
        upload_ok = False
        logger.error(f"Upload failed: {e}")
        hint = ""
        if file_size and file_size > BOT_UPLOAD_LIMIT:
            hint = ("\n\n<i>This file is over 2 GB. Telegram only lets a Premium "
                    "account upload that much - try /login with a Premium account.</i>")
        try:
            await smsg.edit(
                f"<b>❌ Upload Failed</b>\n\n<code>{e}</code>{hint}",
                parse_mode=enums.ParseMode.HTML
            )
        except Exception:
            pass
    if os.path.exists(f'{message.id}upstatus.txt'): os.remove(f'{message.id}upstatus.txt')
    if os.path.exists(temp_dir): shutil.rmtree(temp_dir)
    # Keep the message on screen when it failed, so the user (and you) can see why.
    if upload_ok:
        await client.delete_messages(message.chat.id, [smsg.id])
@Client.on_callback_query()
async def button_callbacks(client: Client, callback_query: CallbackQuery):
    data = callback_query.data
    message = callback_query.message
    if not message: return
   # --- DEVELOPER INFO ---
    if data == "dev_info":
        buttons = [[InlineKeyboardButton("⬅️ Back to Home", callback_data="start_btn")]]
        await client.edit_message_caption(
            chat_id=message.chat.id,
            message_id=message.id,
            caption=dev_text,
            reply_markup=InlineKeyboardMarkup(buttons),
            parse_mode=enums.ParseMode.HTML
        )
    elif data == "channels_info":
        buttons = [[InlineKeyboardButton("⬅️ Back to Home", callback_data="start_btn")]]
        await client.edit_message_caption(
            chat_id=message.chat.id,
            message_id=message.id,
            caption=channels_text,
            reply_markup=InlineKeyboardMarkup(buttons),
            parse_mode=enums.ParseMode.HTML
        )
    elif data == "settings_btn":
        await settings_panel(client, callback_query)
    elif data == "verify_now":
        # Real verification flow (the clicking user, not the bot, is the owner)
        from cantarella.verify import is_user_verified, send_verify_prompt
        uid = callback_query.from_user.id
        if await is_user_verified(uid):
            await callback_query.answer("You're already verified ✅", show_alert=True)
        else:
            await callback_query.answer()
            await send_verify_prompt(client, _MsgShim(message, uid))
    elif data == "buy_premium":
        from cantarella.premium import show_plans
        await show_plans(client, callback_query)
    elif data == "help_btn":
        # Captions are limited to 1024 chars, so send a normal text message
        # (limit 4096) instead of editing the photo caption.
        buttons = [[InlineKeyboardButton("⬅️ Back to Home", callback_data="start_btn")]]
        await client.send_message(
            chat_id=message.chat.id,
            text=script.HELP_TXT,
            reply_markup=InlineKeyboardMarkup(buttons),
            parse_mode=enums.ParseMode.HTML,
            disable_web_page_preview=True
        )
  
    elif data == "about_btn":
        bot = await client.get_me()
        buttons = [[InlineKeyboardButton("⬅️ Back to Home", callback_data="start_btn")]]
        await client.edit_message_caption(
            chat_id=message.chat.id,
            message_id=message.id,
            caption=script.ABOUT_TXT.format(bot_username=bot.username, bot_name=bot.first_name),
            reply_markup=InlineKeyboardMarkup(buttons),
            parse_mode=enums.ParseMode.HTML
        )
    elif data == "start_btn":
        bot = await client.get_me()
        buttons = [
            [
                InlineKeyboardButton("💎 Buy Premium", callback_data="buy_premium"),
                InlineKeyboardButton("🆘 Help & Guide", callback_data="help_btn")
            ],
            [
                InlineKeyboardButton("⚙️ Settings Panel", callback_data="settings_btn"),
                InlineKeyboardButton("ℹ️ About Bot", callback_data="about_btn")
            ],
            [
                InlineKeyboardButton('📢 Channels', callback_data="channels_info"),
                InlineKeyboardButton('👨‍💻 Developers', callback_data="dev_info")
            ]
        ]
        caption = script.START_TXT.format(callback_query.from_user.mention, bot.username, bot.first_name)
        try:
            await client.edit_message_media(
                chat_id=message.chat.id,
                message_id=message.id,
                media=InputMediaPhoto(media=START_PHOTO, caption=caption),
                reply_markup=InlineKeyboardMarkup(buttons)
            )
        except Exception as e:
            logger.error(f"Start banner failed, using fallback: {e}")
            await client.edit_message_media(
                chat_id=message.chat.id,
                message_id=message.id,
                media=InputMediaPhoto(media=START_PHOTO_FALLBACK, caption=caption),
                reply_markup=InlineKeyboardMarkup(buttons)
            )
    elif data == "close_btn":
        await message.delete()
    elif data in ["cmd_list_btn", "user_stats_btn", "dump_chat_btn", "thumb_btn", "caption_btn"]:
        pass
    await callback_query.answer()
