"""
HTTP login service (run this on a host whose IP Telegram accepts, e.g. Render).

The main bot (running on Altare) calls these endpoints to do the Telegram
authorisation and receives the session string back.

Env:
  API_ID, API_HASH        - from my.telegram.org
  LOGIN_API_KEY           - shared secret (any string); the bot sends it in X-Api-Key
  PORT                    - Render sets it automatically

Endpoints:
  POST /start     {"phone": "+91..."}       -> {"ok":true,"id":"...","type":"APP"}
  POST /code      {"id":"...","code":"12345"} -> {"ok":true,"session":"..."} | {"ok":true,"need_password":true} | {"ok":false,"error":"..."}
  POST /password  {"id":"...","password":"..."} -> {"ok":true,"session":"..."}
"""
import asyncio
import os
import secrets
import threading
import time

from flask import Flask, jsonify, request
from pyrogram import Client
from pyrogram.errors import (
    PhoneNumberInvalid,
    PhoneCodeInvalid,
    PhoneCodeExpired,
    SessionPasswordNeeded,
    PasswordHashInvalid,
    FloodWait,
)

from config import API_ID, API_HASH

app = Flask(__name__)
API_KEY = os.environ.get("LOGIN_API_KEY", "")

DEVICE = dict(
    device_model="Pixel 5",
    system_version="11",
    app_version="8.4.1",
    lang_code="en-US",
)

_LOOP = asyncio.new_event_loop()
threading.Thread(target=_LOOP.run_forever, daemon=True).start()

_SESSIONS = {}   # id -> {client, phone, hash, step, ts}
_TTL = 15 * 60


def _run(coro, timeout=90):
    return asyncio.run_coroutine_threadsafe(coro, _LOOP).result(timeout=timeout)


def _auth():
    if API_KEY and request.headers.get("X-Api-Key", "") != API_KEY:
        return jsonify(ok=False, error="unauthorized"), 401
    return None


def _cleanup():
    now = time.time()
    for k, v in list(_SESSIONS.items()):
        if now - v.get("ts", 0) > _TTL:
            _SESSIONS.pop(k, None)


@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def health():
    return "ok"


@app.route("/start", methods=["POST"])
def api_start():
    bad = _auth()
    if bad:
        return bad
    phone = ((request.get_json(silent=True) or {}).get("phone") or "").strip()
    if not phone:
        return jsonify(ok=False, error="phone_missing")
    _cleanup()

    async def go():
        c = Client(f"api_{secrets.token_hex(4)}", api_id=API_ID, api_hash=API_HASH,
                   in_memory=True, **DEVICE)
        await c.connect()
        try:
            code = await c.send_code(phone)
        except Exception:
            try:
                await c.disconnect()
            except Exception:
                pass
            raise
        sid = secrets.token_hex(8)
        _SESSIONS[sid] = {
            "client": c, "phone": phone, "hash": code.phone_code_hash,
            "step": "code", "ts": time.time(),
        }
        ctype = str(getattr(code, "type", "")).split(".")[-1]
        return {"ok": True, "id": sid, "type": ctype}

    try:
        return jsonify(_run(go()))
    except PhoneNumberInvalid:
        return jsonify(ok=False, error="phone_invalid")
    except FloodWait as e:
        return jsonify(ok=False, error=f"flood_wait_{getattr(e, 'value', 0)}")
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, error=f"{type(e).__name__}: {e}")


@app.route("/code", methods=["POST"])
def api_code():
    bad = _auth()
    if bad:
        return bad
    body = request.get_json(silent=True) or {}
    sid, code = body.get("id"), body.get("code")
    s = _SESSIONS.get(sid or "")
    if not s:
        return jsonify(ok=False, error="no_session")

    async def go():
        try:
            await s["client"].sign_in(s["phone"], s["hash"], code)
        except SessionPasswordNeeded:
            s["step"] = "password"
            return {"ok": True, "need_password": True}
        except PhoneCodeInvalid:
            return {"ok": False, "error": "code_invalid"}
        except PhoneCodeExpired:
            return {"ok": False, "error": "code_expired"}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}
        session = await s["client"].export_session_string()
        try:
            await s["client"].disconnect()
        except Exception:
            pass
        _SESSIONS.pop(sid, None)
        return {"ok": True, "session": session}

    return jsonify(_run(go()))


@app.route("/password", methods=["POST"])
def api_password():
    bad = _auth()
    if bad:
        return bad
    body = request.get_json(silent=True) or {}
    sid, password = body.get("id"), body.get("password")
    s = _SESSIONS.get(sid or "")
    if not s:
        return jsonify(ok=False, error="no_session")

    async def go():
        try:
            await s["client"].check_password(password=password)
        except PasswordHashInvalid:
            return {"ok": False, "error": "password_invalid"}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}
        session = await s["client"].export_session_string()
        try:
            await s["client"].disconnect()
        except Exception:
            pass
        _SESSIONS.pop(sid, None)
        return {"ok": True, "session": session}

    return jsonify(_run(go()))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), threaded=True)
