# Deploy on Altare (altare.gg)

Step-by-step for **save-restricted-bot** (KingxRestrictionbot).

## 1. New app

1. Altare console → **Apps → New app**
2. Choose **GitHub repository** → connect GitHub (Altare GitHub App) → pick
   `R0Y4L-KING/save-restricted-bot`, branch **main**
   (or paste the public repo URL)
3. **Build and run** — set these:

| Setting | Value |
| --- | --- |
| Runtime | **Python 3.12** |
| Install command | `pip install -r requirements.txt` |
| Build command | *(leave empty)* |
| Start command | `python3 bot.py` |
| Root directory | `/` |

4. Region: **Singapore** (closest to Telegram's Asia DC)
5. Size: 1 GB RAM or more (Altare Always Free = 4 GB / 15 GB disk is plenty)
6. Create app → first deploy starts

> Why the start command is manual: the repo's `Procfile` uses `worker:`,
> Altare looks for a `web:` entry, so it will not auto-detect it.

## 2. Variables

Altare → the app → **Deployments → Settings → Variables** (or `altr env set`).

```
BOT_TOKEN=...
API_ID=...
API_HASH=...
ADMINS=123456789
DB_URI=mongodb+srv://...
DB_NAME=SaveRestricted2
LOG_CHANNEL=-100...
ERROR_MESSAGE=True

IS_VERIFY=True
SHORTLINK_URL=shortxlinks.com
SHORTLINK_API=...
SHORTLINK_HOST=shortxlinks.com,shortxlinks.in
VERIFY_EXPIRE=21600
VERIFY_TOKEN_TTL=600
TUT_VID=https://t.me/H0W_2_USE/85
VERIFY_LINK_MODE=page_first
REQUIRE_REFERER=True

PUBLIC_URL=https://YOUR-APP.go.altare.global
UPI_ID=20213904@axl
UPI_NAME=ModAppsKing
HELP_LINK=https://t.me/SANATANI_B0Y
```

Saving variables redeploys the app.

`SUBSCRIPTION`, `QR_CODE`, `PAY_URL`, `START_PHOTO`, `START_PHOTO_FALLBACK`
have defaults in the code — set them only if you want to change them.

## 3. PUBLIC_URL (must!)

After the first deploy Altare gives the app a URL, e.g.
`https://save-restricted-bot.go.altare.global`.

Put that in `PUBLIC_URL` (no trailing slash) and redeploy.

The verify gateway links (`/r/<token>`, `/v/<token>`) are built from
`PUBLIC_URL`. Without it the ad-gate cannot work.

## 4. Check it is alive

- Logs should show: `Bot Successfully Started`, `MongoDB Connected: N users`,
  `Ad gate: ✅ working (shortxlinks.com)`
- Open `https://YOUR-APP.go.altare.global/` → should answer OK (Flask keep-alive)

## 5. Test

- `/start` → banner
- `/shorttest` (admin) → `✅ working (shortxlinks.com)`
- Send a post link → verify page → ad → 6 hours access

## Notes

- **Port**: `keep_alive.py` listens on `0.0.0.0:$PORT`; Altare sets `PORT`
  automatically — do **not** set `PORT` yourself.
- **Disk**: a 2 GB file needs ~4.4 GB while downloading + splitting. The bot
  deletes temp files after each upload. 15 GB is fine, but a full disk will
  fail downloads.
- **Do not reuse** the `modappsking-files` app — make a separate app for the bot.
- **Secrets** (`BOT_TOKEN`, `DB_URI`, `SHORTLINK_API`) live only in Variables.
  Never commit them.
- If the app is set to sleep when idle, the bot goes offline — turn that off.
