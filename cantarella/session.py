# Developed by: LastPerson07 × cantarella
# Telegram: @cantarellabots | @THEUPDATEDGUYS

import asyncio
import base64
import io
import os
from pyrogram import Client, filters
from pyrogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
    InlineKeyboardMarkup, InlineKeyboardButton, InputMediaPhoto,
)
from pyrogram.errors import (
    ApiIdInvalid,
    PhoneNumberInvalid,
    PhoneCodeInvalid,
    PhoneCodeExpired,
    SessionPasswordNeeded,
    PasswordHashInvalid
)
from pyrogram import enums
from config import API_ID, API_HASH, ADMINS
from database.db import db
from logger import LOGGER

logger = LOGGER(__name__)

# Telegram does NOT deliver login codes to clients that report a generic
# desktop profile ("Pyrogram / Linux"). A real mobile profile (with an
# en-US locale) makes the code arrive again.
LOGIN_DEVICE = dict(
    device_model="Pixel 5",
    system_version="11",
    app_version="8.4.1",
    lang_code="en-US",
)

# Optional: run the Telegram auth on a different host (Render) and call it
# over HTTP. Set LOGIN_API_URL + LOGIN_API_KEY in the bot's env.
LOGIN_API_URL = os.environ.get("LOGIN_API_URL", "").rstrip("/")
LOGIN_API_KEY = os.environ.get("LOGIN_API_KEY", "")


async def _login_api(path, payload):
    import aiohttp
    url = LOGIN_API_URL + path
    headers = {"X-Api-Key": LOGIN_API_KEY} if LOGIN_API_KEY else {}
    timeout = aiohttp.ClientTimeout(total=90)
    async with aiohttp.ClientSession(timeout=timeout) as sess:
        async with sess.post(url, json=payload, headers=headers) as r:
            try:
                return await r.json()
            except Exception:
                txt = await r.text()
                return {"ok": False, "error": f"HTTP {r.status}: {txt[:200]}"}


async def finalize_session(status_msg: Message, session_string: str, user_id: int):
    try:
        await db.set_session(user_id, session=session_string)
        LOGIN_STATE.pop(user_id, None)
        await status_msg.reply(
            "<b>🎉 Login Successful! 🌟</b>\n\n"
            "<i>Your session has been saved securely. 🔒</i>\n\n"
            "You can now use all features! 🚀",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=remove_keyboard,
        )
        try:
            await status_msg.delete()
        except Exception:
            pass
    except Exception as e:
        await status_msg.reply(f"<b>❌ Failed to save session: {e} 😔</b>",
                               parse_mode=enums.ParseMode.HTML)


async def _login_via_api(message: Message, user_id, state, step, text):
    data = state["data"]
    progress = PROGRESS_STEPS.get(step, "")

    if step == "WAITING_PHONE":
        phone_number = "".join(text.split())
        status_msg = await message.reply(
            f"<b>🔄 Connecting to Telegram... 🌐</b>\n\n<i>Progress: {progress}</i>",
            parse_mode=enums.ParseMode.HTML)
        try:
            res = await _login_api("/start", {"phone": phone_number})
        except Exception as e:
            return await status_msg.edit(f"<b>❌ Login service error:</b> <code>{e}</code>",
                                         parse_mode=enums.ParseMode.HTML)
        if not res.get("ok"):
            return await status_msg.edit(f"<b>❌ {res.get('error')}</b>",
                                         parse_mode=enums.ParseMode.HTML)
        data["sid"] = res["id"]
        data["phone"] = phone_number
        state["step"] = "WAITING_CODE"
        ctype = (res.get("type") or "").upper()
        if "SMS" in ctype:
            where = "📱 Code <b>SMS</b> me bheja gaya hai."
        elif "CALL" in ctype:
            where = "📞 Code <b>call</b> pe aayega."
        elif "EMAIL" in ctype:
            where = "📧 Code <b>email</b> pe bheja gaya hai."
        else:
            where = ("📲 Code aapke <b>Telegram app</b> me hai — official "
                     "<b>Telegram</b> chat (blue tick) me dekho.")
        await status_msg.edit(
            f"<b>📩 OTP Sent! 📲</b>\n\n{where}\n\n"
            f"<i>Progress: {PROGRESS_STEPS['WAITING_CODE']}</i>\n\n"
            "<b>⚠️ Send it WITH spaces between the digits:</b>\n<code>1 2 3 4 5</code>",
            parse_mode=enums.ParseMode.HTML)
        return

    if step == "WAITING_CODE":
        raw = text.strip()
        phone_code = "".join(raw.split())
        try:
            await message.delete()
        except Exception:
            pass
        if len(raw.split()) < 2:
            example = " ".join(phone_code) if phone_code.isdigit() else "1 2 3 4 5"
            return await message.reply(
                "<b>⚠️ Please send the code WITH spaces between the digits.</b>\n\n"
                f"<b>Send it like this:</b> <code>{example}</code>",
                parse_mode=enums.ParseMode.HTML)
        status_msg = await message.reply("<b>🔍 Verifying code... 🔍</b>",
                                         parse_mode=enums.ParseMode.HTML)
        try:
            res = await _login_api("/code", {"id": data.get("sid"), "code": phone_code})
        except Exception as e:
            return await status_msg.edit(f"<b>❌ Login service error:</b> <code>{e}</code>",
                                         parse_mode=enums.ParseMode.HTML)
        if res.get("session"):
            return await finalize_session(status_msg, res["session"], user_id)
        if res.get("need_password"):
            state["step"] = "WAITING_PASSWORD"
            return await status_msg.edit(
                "<b>🔐 Two-Step Verification Detected 🔒</b>\n\n"
                f"<i>Progress: {PROGRESS_STEPS['WAITING_PASSWORD']}</i>\n\n"
                "Please enter your <b>Two-Step Verification password</b>.",
                parse_mode=enums.ParseMode.HTML)
        err = res.get("error", "unknown")
        if err == "code_expired":
            state["step"] = "WAITING_PHONE"
            return await status_msg.edit(
                "<b>⏰ Code expired.</b>\n\nSend /login again.", parse_mode=enums.ParseMode.HTML)
        return await status_msg.edit(f"<b>❌ {err}</b>\n\nPlease check and try again.",
                                     parse_mode=enums.ParseMode.HTML)

    if step == "WAITING_PASSWORD":
        password = text
        try:
            await message.delete()
        except Exception:
            pass
        status_msg = await message.reply("<b>🔑 Checking password... 🔑</b>",
                                         parse_mode=enums.ParseMode.HTML)
        try:
            res = await _login_api("/password", {"id": data.get("sid"), "password": password})
        except Exception as e:
            return await status_msg.edit(f"<b>❌ Login service error:</b> <code>{e}</code>",
                                         parse_mode=enums.ParseMode.HTML)
        if res.get("session"):
            return await finalize_session(status_msg, res["session"], user_id)
        return await status_msg.edit(f"<b>❌ {res.get('error', 'failed')}</b>",
                                     parse_mode=enums.ParseMode.HTML)


LOGIN_STATE = {}
cancel_keyboard = ReplyKeyboardMarkup(
    [[KeyboardButton("❌ Cancel")]],
    resize_keyboard=True
)
remove_keyboard = ReplyKeyboardRemove()

PROGRESS_STEPS = {
    "WAITING_PHONE": "🟢 Phone Number → 🔵 Code → 🔵 Password",
    "WAITING_CODE": "✅ Phone Number → 🟢 Code → 🔵 Password",
    "WAITING_PASSWORD": "✅ Phone Number → ✅ Code → 🟢 Password"
}

LOADING_FRAMES = [
    "🔄 Connecting •••",
    "🔄 Connecting ••○",
    "🔄 Connecting •○○",
    "🔄 Connecting ○○○",
    "🔄 Connecting ○○•",
    "🔄 Connecting ○••",
    "🔄 Connecting •••"
]
async def animate_loading(message: Message, duration: int = 5):
    for _ in range(duration):
        for frame in LOADING_FRAMES:
            try:
                await message.edit_text(f"<b>{frame}</b>", parse_mode=enums.ParseMode.HTML)
                await asyncio.sleep(0.5)
            except:
                return

@Client.on_message(filters.private & filters.command("login"))
async def login_start(client: Client, message: Message):
    user_id = message.from_user.id
   
    user_data = await db.get_session(user_id)
    if user_data:
        return await message.reply(
            "<b>✅ You're already logged in! 🎉</b>\n\n"
            "To switch accounts, first use /logout.",
            parse_mode=enums.ParseMode.HTML
        )
   
    LOGIN_STATE[user_id] = {"step": "WAITING_PHONE", "data": {}}
   
    progress = PROGRESS_STEPS["WAITING_PHONE"]
    await message.reply(
        f"<b>👋 Hey! Let's log you in smoothly 🌟</b>\n\n"
        f"<i>Progress: {progress}</i>\n\n"
        "📞 Please send your <b>Telegram Phone Number</b> with country code.\n\n"
        "<blockquote>Example: +919876543210</blockquote>\n\n"
        "<i>💡 Your number is used only for verification and is kept secure. 🔒</i>\n\n"
        "❌ Tap the <b>Cancel</b> button or send /cancel to stop.\n\n"
        "💡 <b>Code na aaye to</b> <code>/qrlogin</code> bhejo — QR se login ho jaayega.",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=cancel_keyboard
    )

@Client.on_message(filters.private & filters.command("logout"))
async def logout(client: Client, message: Message):
    user_id = message.from_user.id
   
    if user_id in LOGIN_STATE:
        del LOGIN_STATE[user_id]
   
    await db.set_session(user_id, session=None)
    await message.reply(
        "<b>🚪 Logout Successful! 👋</b>\n\n"
        "<i>Your session has been cleared. You can log in again anytime! 🔄</i>",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=remove_keyboard
    )

@Client.on_message(filters.private & filters.command(["cancel", "cancellogin"]))
async def cancel_login(client: Client, message: Message):
    user_id = message.from_user.id

    # Also stop any running batch download and clear the interactive /batch flow
    try:
        from cantarella.start import BATCH_STATE, batch_temp
        batch_temp.IS_BATCH[user_id] = True
        BATCH_STATE.pop(user_id, None)
    except Exception:
        pass
   
    if user_id in LOGIN_STATE:
        state = LOGIN_STATE[user_id]
       
        if "data" in state and "client" in state["data"]:
            try:
                await state["data"]["client"].disconnect()
            except:
                pass
       
        del LOGIN_STATE[user_id]
        await message.reply(
            "<b>❌ Login process cancelled. 😌</b>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=remove_keyboard
        )
    else:
        await message.reply(
            "<b>❌ Cancelled.</b>\n<i>Any running task has been stopped.</i>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=remove_keyboard
        )

@Client.on_callback_query(filters.regex(r"^login_resend$"))
async def login_resend(bot: Client, cq):
    user_id = cq.from_user.id
    state = LOGIN_STATE.get(user_id)
    if not state or state.get("step") != "WAITING_CODE":
        return await cq.answer("Login session expired — send /login again.", show_alert=True)
    d = state["data"]
    try:
        new_code = await d["client"].resend_code(d["phone"], d["hash"])
        d["hash"] = new_code.phone_code_hash
        ctype = str(getattr(new_code, "type", "")).split(".")[-1].upper()
        logger.info(f"resend_code for {user_id}: type={ctype}")
        await cq.answer("Code resent ✅")
        await cq.message.reply_text(
            f"<b>📩 Naya code bhej diya gaya ({ctype or 'APP'})</b>\n\n"
            "Telegram app (official <b>Telegram</b> chat) ya SMS check karo — "
            "aur code <b>spaces</b> ke saath bhejo: <code>1 2 3 4 5</code>",
            parse_mode=enums.ParseMode.HTML,
        )
    except Exception as e:
        logger.error(f"resend_code failed for {user_id}: {e}")
        await cq.answer(f"Resend failed: {e}", show_alert=True)



# ======================================================
# QR login  (Telegram no longer delivers login codes to
# third-party clients reliably -> QR is the working path)
# ======================================================
QR_TASKS = {}

QR_TEXT = (
    "<b>📷 QR Login</b>\n\n"
    "Telegram ab third-party apps ko login code nahi bhejta (code aata hi nahi). "
    "QR se login karo — code ki zaroorat nahi.\n\n"
    "<b>Kaise kare:</b>\n"
    "<blockquote>1️⃣ Apne phone me Telegram kholo\n"
    "2️⃣ Settings → Devices → <b>Link Desktop Device</b>\n"
    "3️⃣ Ye QR scan karo ✅</blockquote>\n\n"
    "<i>QR har ~30 second me khud badal jaata hai.</i>\n\n"
    "📱 <b>Doosra phone nahi hai?</b> Neeche <b>Tap to Login</b> button dabao — "
    "usi phone pe Telegram login confirm kar dega."
)


def _qr_png(token_bytes: bytes):
    import qrcode
    from qrcode.image.pil import PilImage

    url = "tg://login?token=" + base64.urlsafe_b64encode(token_bytes).decode().rstrip("=")
    img = qrcode.make(url, image_factory=PilImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    buf.name = "login_qr.png"
    return buf


@Client.on_message(filters.private & filters.command("qrlogin"))
async def qr_login_start(bot: Client, message: Message):
    user_id = message.from_user.id

    if await db.get_session(user_id):
        return await message.reply(
            "<b>✅ You're already logged in!</b>\n\nTo switch accounts use /logout first.",
            parse_mode=enums.ParseMode.HTML,
        )

    from pyrogram.raw.functions.auth import ExportLoginToken, ImportLoginToken
    from pyrogram.raw.types.auth import LoginTokenSuccess

    old = QR_TASKS.pop(user_id, None)
    if old:
        old.cancel()

    temp_client = Client(
        name=f"qr_{user_id}", api_id=API_ID, api_hash=API_HASH, in_memory=True,
        **LOGIN_DEVICE,
    )
    status = await message.reply("<b>📷 QR ban raha hai…</b>", parse_mode=enums.ParseMode.HTML)

    try:
        await temp_client.connect()
        res = await temp_client.invoke(
            ExportLoginToken(api_id=API_ID, api_hash=API_HASH, except_ids=[])
        )
    except Exception as e:
        try:
            await status.delete()
        except Exception:
            pass
        await message.reply(f"<b>❌ QR start failed:</b> <code>{e}</code>",
                            parse_mode=enums.ParseMode.HTML)
        try:
            await temp_client.disconnect()
        except Exception:
            pass
        return

    if isinstance(res, LoginTokenSuccess):
        await finalize_login(status, temp_client, user_id)
        return

    token = res.token
    try:
        await status.delete()
    except Exception:
        pass
    def _qr_kb(tok):
        link = "tg://login?token=" + base64.urlsafe_b64encode(tok).decode().rstrip("=")
        return InlineKeyboardMarkup([[InlineKeyboardButton("👉 Tap to Login (same phone)", url=link)]])

    qr_msg = await message.reply_photo(_qr_png(token), caption=QR_TEXT,
                                       parse_mode=enums.ParseMode.HTML,
                                       reply_markup=_qr_kb(token))

    async def poll():
        nonlocal token
        while True:
            await asyncio.sleep(2.5)
            try:
                r = await temp_client.invoke(ImportLoginToken(token=token))
            except SessionPasswordNeeded:
                LOGIN_STATE[user_id] = {"step": "WAITING_PASSWORD",
                                        "data": {"client": temp_client}}
                await qr_msg.reply_text(
                    "<b>🔐 Two-Step Verification password bhejo</b>\n\n"
                    "<i>QR scan ho gaya — ab apna Telegram 2FA password bhejo.</i>",
                    parse_mode=enums.ParseMode.HTML,
                )
                return
            except Exception as e:
                name = type(e).__name__
                if "Expired" in name or "Invalid" in name:
                    try:
                        new = await temp_client.invoke(
                            ExportLoginToken(api_id=API_ID, api_hash=API_HASH, except_ids=[])
                        )
                        token = new.token
                        await qr_msg.edit_media(InputMediaPhoto(_qr_png(token)),
                                               reply_markup=_qr_kb(token))
                        continue
                    except Exception as e2:
                        logger.error(f"QR refresh failed for {user_id}: {e2}")
                        continue
                logger.error(f"QR poll error for {user_id}: {e}")
                # surface the error on the QR message so it can be diagnosed
                try:
                    await qr_msg.edit_caption(
                        caption=QR_TEXT + f"\n\n⚠️ <code>{type(e).__name__}: {e}</code>",
                        parse_mode=enums.ParseMode.HTML,
                    )
                except Exception:
                    pass
                continue

            if isinstance(r, LoginTokenSuccess):
                await finalize_login(qr_msg, temp_client, user_id)
                return

    QR_TASKS[user_id] = asyncio.create_task(poll())


async def check_login_state(_, __, message):
    return message.from_user.id in LOGIN_STATE
login_state_filter = filters.create(check_login_state)

@Client.on_message(filters.private & filters.text & login_state_filter & ~filters.regex("^/"))
async def login_handler(bot: Client, message: Message):
    user_id = message.from_user.id
    text = message.text
    state = LOGIN_STATE[user_id]
    step = state["step"]
    progress = PROGRESS_STEPS.get(step, "")
   
    if text.strip().lower() == "❌ cancel":
        if "data" in state and "client" in state["data"]:
            try:
                await state["data"]["client"].disconnect()
            except:
                pass
        del LOGIN_STATE[user_id]
        await message.reply(
            "<b>❌ Login process cancelled. 😌</b>",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=remove_keyboard
        )
        return

    # If a login service is configured (Render), let it do the Telegram auth.
    if LOGIN_API_URL and step in ("WAITING_PHONE", "WAITING_CODE", "WAITING_PASSWORD"):
        await _login_via_api(message, user_id, state, step, text)
        return

    if step == "WAITING_PHONE":
        phone_number = "".join(text.split())
       
        temp_client = Client(
            name=f"session_{user_id}",
            api_id=API_ID,
            api_hash=API_HASH,
            in_memory=True,
            **LOGIN_DEVICE,
        )
       
        status_msg = await message.reply(
            f"<b>🔄 Connecting to Telegram... 🌐</b>\n\n<i>Progress: {progress}</i>",
            parse_mode=enums.ParseMode.HTML
        )
       
        animation_task = asyncio.create_task(animate_loading(status_msg))
       
        await temp_client.connect()
        animation_task.cancel() 
       
        try:
            code = await temp_client.send_code(phone_number)

            ctype = str(getattr(code, "type", "")).split(".")[-1].upper()
            cnext = str(getattr(code, "next_type", "")).split(".")[-1].upper()
            logger.info(f"send_code OK for {user_id}: type={ctype} next={cnext} timeout={getattr(code, 'timeout', None)}")

            if "SMS" in ctype:
                where = "📱 Code <b>SMS</b> me bheja gaya hai — messages check karo."
            elif "CALL" in ctype:
                where = "📞 Code <b>call</b> pe aayega."
            elif "EMAIL" in ctype:
                where = "📧 Code <b>email</b> pe bheja gaya hai."
            else:
                where = ("📲 Code aapke <b>Telegram app</b> me hai — official "
                         "<b>Telegram</b> chat (blue tick) me dekho, ya notification "
                         "panel me.")

            state["data"]["client"] = temp_client
            state["data"]["phone"] = phone_number
            state["data"]["hash"] = code.phone_code_hash
            state["step"] = "WAITING_CODE"
            progress = PROGRESS_STEPS["WAITING_CODE"]

            await status_msg.edit(
                f"<b>📩 OTP Sent! 📲</b>\n\n"
                f"{where}\n\n"
                f"<i>Progress: {progress}</i>\n\n"
                "<b>⚠️ Send it WITH spaces between the digits:</b>\n"
                "<code>1 2 3 4 5</code>\n\n"
                "<blockquote>Telegram blocks a login if the code is sent as one number "
                "(it treats it as a shared code). Spacing avoids that.\n\n"
                "💡 Enter it within 2-3 minutes, and don't run /login again.</blockquote>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("📩 Resend code via SMS", callback_data="login_resend")
                ]])
            )
           
        except PhoneNumberInvalid:
            try:
                await status_msg.delete()
            except Exception:
                pass
            await message.reply(
                "<b>❌ Oops! Invalid phone number format. 😅</b>\n\n"
                f"<i>Progress: {progress}</i>\n\n"
                "Please try again (e.g., +919876543210).",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=remove_keyboard
            )
            await temp_client.disconnect()
            del LOGIN_STATE[user_id]
        except Exception as e:
            try:
                await status_msg.delete()
            except Exception:
                pass
            await message.reply(
                f"<b>❌ Something went wrong: {e} 🤔</b>\n\n"
                f"<i>Progress: {progress}</i>\n\nPlease try /login again.",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=remove_keyboard
            )
            await temp_client.disconnect()
            del LOGIN_STATE[user_id]
   
    elif step == "WAITING_CODE":
        raw = text.strip()
        # The code we sign in with must be plain digits, but Telegram blocks the
        # login when the code is SENT as one solid number ("code was previously
        # shared"). Requiring spaces avoids that flag.
        phone_code = "".join(raw.split())

        temp_client = state["data"]["client"]
        phone_number = state["data"]["phone"]
        phone_hash = state["data"]["hash"]

        # Don't leave the code sitting in the chat
        try:
            await message.delete()
        except Exception:
            pass

        if len(raw.split()) < 2:
            # Sent without spaces -> Telegram would block it. Get a fresh code
            # and ask for it with spaces instead of burning this one.
            resent = False
            try:
                new_code = await temp_client.send_code(phone_number)
                state["data"]["hash"] = new_code.phone_code_hash
                resent = True
            except Exception as e:
                logger.error(f"Could not resend code for {user_id}: {e}")

            example = " ".join(phone_code) if phone_code.isdigit() else "1 2 3 4 5"
            extra = (
                "\n\n📩 A <b>fresh code</b> has been sent — use the new one."
                if resent else ""
            )
            await message.reply(
                "<b>⚠️ Please send the code WITH spaces between the digits.</b>\n\n"
                "Telegram blocks a login when the code is sent as one number "
                "(it treats it as a shared code).\n\n"
                f"<b>Send it like this:</b> <code>{example}</code>"
                f"{extra}",
                parse_mode=enums.ParseMode.HTML
            )
            return

        status_msg = await message.reply(
            f"<b>🔍 Verifying code... 🔍</b>\n\n<i>Progress: {progress}</i>",
            parse_mode=enums.ParseMode.HTML
        )
       
        animation_task = asyncio.create_task(animate_loading(status_msg, duration=3))
       
        try:
            await temp_client.sign_in(phone_number, phone_hash, phone_code)
            animation_task.cancel()
           
            await finalize_login(status_msg, temp_client, user_id)
        except PhoneCodeInvalid:
            animation_task.cancel()
            await status_msg.edit(
                "<b>❌ Hmm, that code doesn't look right. 🔍</b>\n\n"
                f"<i>Progress: {progress}</i>\n\nPlease check your Telegram app and try again.",
                parse_mode=enums.ParseMode.HTML
            )
        except PhoneCodeExpired:
            animation_task.cancel()
            logger.warning(f"PhoneCodeExpired for {user_id} - sending a fresh code")
            # Telegram invalidates the old phone_code_hash (a second /login, a
            # resend, a restart...). Instead of killing the session, request a
            # fresh code and stay on the same step.
            resent = False
            try:
                new_code = await temp_client.send_code(phone_number)
                state["data"]["hash"] = new_code.phone_code_hash
                state["step"] = "WAITING_CODE"
                resent = True
                await status_msg.edit(
                    "<b>⏰ That code expired.</b>\n\n"
                    f"<i>Progress: {progress}</i>\n\n"
                    "📩 A <b>fresh code</b> has just been sent to your Telegram app.\n\n"
                    "Please send the <b>new</b> code <b>with spaces</b>, like <code>1 2 3 4 5</code>.",
                    parse_mode=enums.ParseMode.HTML
                )
            except Exception as e:
                logger.error(f"Could not resend code for {user_id}: {e}")

            if resent:
                return

            try:
                await status_msg.delete()
            except Exception:
                pass
            await message.reply(
                "<b>⏰ Code has expired. ⏳</b>\n\n"
                f"<i>Progress: {progress}</i>\n\nPlease start over with /login.",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=remove_keyboard
            )
            try:
                await temp_client.disconnect()
            except Exception:
                pass
            LOGIN_STATE.pop(user_id, None)
        except SessionPasswordNeeded:
            animation_task.cancel()
           
            state["step"] = "WAITING_PASSWORD"
            progress = PROGRESS_STEPS["WAITING_PASSWORD"]
            await status_msg.edit(
                f"<b>🔐 Two-Step Verification Detected 🔒</b>\n\n"
                f"<i>Progress: {progress}</i>\n\n"
                "Please enter your <b>Two-Step Verification password</b>.\n\n"
                "<blockquote>Send it exactly as it is — capitals and spaces matter. "
                "It is your Telegram 2FA password, not your phone code.</blockquote>\n\n"
                "<i>Your message is deleted right after for safety. 🛡️</i>",
                parse_mode=enums.ParseMode.HTML
            )
        except Exception as e:
            animation_task.cancel()
            try:
                await status_msg.delete()
            except Exception:
                pass
            await message.reply(
                f"<b>❌ Something went wrong: {e} 🤔</b>\n\n<i>Progress: {progress}</i>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=remove_keyboard
            )
            await temp_client.disconnect()
            del LOGIN_STATE[user_id]
   
    elif step == "WAITING_PASSWORD":
        # Passwords can contain spaces - never strip them. Delete the message so
        # the password does not sit in the chat history.
        password = text
        temp_client = state["data"]["client"]

        try:
            await message.delete()
        except Exception:
            pass
       
        status_msg = await message.reply(
            f"<b>🔑 Checking password... 🔑</b>\n\n<i>Progress: {progress}</i>",
            parse_mode=enums.ParseMode.HTML
        )
       
        animation_task = asyncio.create_task(animate_loading(status_msg, duration=3))
       
        try:
            await temp_client.check_password(password=password)
            animation_task.cancel()
            await finalize_login(status_msg, temp_client, user_id)
        except PasswordHashInvalid:
            animation_task.cancel()
            await status_msg.edit(
                "<b>❌ Incorrect password. 🔑</b>\n\n"
                f"<i>Progress: {progress}</i>\n\n"
                "Check it carefully — <b>capitals and spaces matter</b>. "
                "Please send it again.",
                parse_mode=enums.ParseMode.HTML
            )
        except Exception as e:
            animation_task.cancel()
            try:
                await status_msg.delete()
            except Exception:
                pass
            await message.reply(
                f"<b>❌ Something went wrong: {e} 🤔</b>\n\n<i>Progress: {progress}</i>",
                parse_mode=enums.ParseMode.HTML,
                reply_markup=remove_keyboard
            )
            await temp_client.disconnect()
            del LOGIN_STATE[user_id]

async def finalize_login(status_msg: Message, temp_client, user_id):
    try:
        session_string = await temp_client.export_session_string()
        await temp_client.disconnect()
       
        await db.set_session(user_id, session=session_string)
       
        if user_id in LOGIN_STATE:
            del LOGIN_STATE[user_id]
           
        await status_msg.reply(
            "<b>🎉 Login Successful! 🌟</b>\n\n"
            "<i>Progress: ✅ Phone Number → ✅ Code → ✅ Password</i>\n\n"
            "<i>Your session has been saved securely. 🔒</i>\n\n"
            "You can now use all features! 🚀",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=remove_keyboard
        )
        try:
            await status_msg.delete()
        except Exception:
            pass
    except Exception as e:
        await status_msg.reply(
            f"<b>❌ Failed to save session: {e} 😔</b>\n\nPlease try /login again.",
            parse_mode=enums.ParseMode.HTML,
            reply_markup=remove_keyboard
        )
        try:
            await status_msg.delete()
        except Exception:
            pass
        if user_id in LOGIN_STATE:
            del LOGIN_STATE[user_id]


@Client.on_message(filters.private & filters.command("logintest") & filters.user(ADMINS))
async def login_test(bot: Client, message: Message):
    """/logintest <phone>  -> shows exactly what Telegram answers to send_code."""
    if len(message.command) < 2:
        return await message.reply("Usage: <code>/logintest +91xxxxxxxxxx</code>",
                                   parse_mode=enums.ParseMode.HTML)
    phone = "".join(message.command[1].split())
    st = await message.reply("🔄 send_code test…")
    c = Client(name=f"lt_{message.from_user.id}", api_id=API_ID, api_hash=API_HASH,
               in_memory=True, **LOGIN_DEVICE)
    try:
        await c.connect()
        code = await c.send_code(phone)
        t = str(getattr(code, "type", "")).split(".")[-1]
        nt = str(getattr(code, "next_type", "")).split(".")[-1]
        to = getattr(code, "timeout", None)
        await st.edit(
            "<b>send_code OK</b>\n\n"
            f"type: <code>{t}</code>\n"
            f"next_type: <code>{nt}</code>\n"
            f"timeout: <code>{to}</code>\n"
            f"device: <code>{LOGIN_DEVICE['device_model']} / {LOGIN_DEVICE['system_version']} / "
            f"{LOGIN_DEVICE['app_version']} / {LOGIN_DEVICE['lang_code']}</code>",
            parse_mode=enums.ParseMode.HTML,
        )
        try:
            await c.disconnect()
        except Exception:
            pass
    except Exception as e:
        await st.edit(f"<b>send_code FAILED</b>\n\n<code>{type(e).__name__}: {e}</code>",
                      parse_mode=enums.ParseMode.HTML)
