#!/usr/bin/env python3
# KAIS · Guest Account Generator Bot (Render Ready)
from __future__ import annotations
import base64, hashlib, hmac, json, os, random, uuid, string, time, asyncio, io
from datetime import datetime
import httpx
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "9286521693:AAHMJDf16OOmWjKFHZUDCZjAKr5JcUlYg4A")
OWNER_USERNAME = "@kais"
BOT_NAME = "KAIS · FF Guest Gen"

CLIENT_VERSION_CODE = "2019118525"
OAUTH_TOKEN_URL = "https://ffmconnect.live.gop.garenanow.com/api/v2/oauth/guest/token:grant"
OAUTH_REGISTER_URL = "https://ffmconnect.live.gop.garenanow.com/api/v2/oauth/guest:register"
CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
LOGIN_URL = "https://loginbp.ggpolarbear.com"

CLIENT_VERSION = "2.132.1"
REMOTE_VERSION = "1.104.1"
RELEASE_VERSION = "OB56"

REGION_LANG = {"ME":"ar","IND":"hi","ID":"id","VN":"vi","TH":"th","BD":"bn","PK":"ur","TW":"zh","CIS":"ru","SG":"en","SAC":"es"}

_AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
_AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

def _varint(v):
    if v < 0: return b''
    chunks = []
    while True:
        chunk = v & 127
        v >>= 7
        if v: chunk |= 128
        chunks.append(chunk)
        if not v: break
    return bytes(chunks)

def _f_varint(f, v): return _varint(f << 3 | 0) + _varint(v)
def _f_len(f, v):
    p = v.encode() if isinstance(v, str) else v
    return _varint(f << 3 | 2) + _varint(len(p)) + p

def build_proto(fields):
    p = bytearray()
    for k, v in fields.items():
        if isinstance(v, dict): p.extend(_f_len(k, build_proto(v)))
        elif isinstance(v, int): p.extend(_f_varint(k, v))
        elif isinstance(v, (str, bytes)): p.extend(_f_len(k, v))
    return bytes(p)

def aes_hex(h):
    return AES.new(_AES_KEY, AES.MODE_CBC, _AES_IV).encrypt(pad(bytes.fromhex(h), AES.block_size))

def sign_body(b):
    return hmac.new(CLIENT_SECRET.encode(), b.encode(), hashlib.sha256).hexdigest()

def gen_device(prefix="02"):
    return f"{prefix}-{uuid.uuid4()}"

def gen_password(prefix):
    chars = string.ascii_uppercase + string.digits
    return f"{prefix}_{''.join(random.choices(chars, k=10))}_{''.join(random.choices(chars, k=5))}"

def gen_name(prefix):
    prefix = (prefix or "KAIS")[:8]
    digits = f'{random.randint(0, 9999):04d}'
    subs = {str(d): c for d, c in zip('0123456789', '₀₁₂₃₄₅₆₇₈₉')}
    return prefix + ''.join(subs[d] for d in digits)

def encode_open_id(original):
    ks = [48,48,48,50,48,49,55,48,48,48,48,48,50,48,49,55,48,48,48,48,48,50,48,49,55,48,48,48,48,48,50,48]
    return ''.join(chr(ord(c) ^ ks[i % len(ks)]) for i, c in enumerate(original))

def decode_jwt(token):
    try:
        p = token.split('.')[1]
        p += '=' * (4 - len(p) % 4)
        d = json.loads(base64.urlsafe_b64decode(p))
        return str(d.get('account_id') or d.get('external_id') or 'N/A')
    except:
        return 'N/A'

async def register_guest(password_prefix):
    password = gen_password(password_prefix)
    body = json.dumps({"app_id": 100067, "client_type": 2, "password": password, "source": 2}, separators=(',', ':'))
    hdrs = {
        "User-Agent": f"GarenaMSDK/4.0.44(ASUS_AI2501_B ;Android 12;en;US;app {CLIENT_VERSION} {CLIENT_VERSION_CODE};)",
        "Authorization": "Signature " + sign_body(body),
        "Content-Type": "application/json; charset=utf-8",
    }
    try:
        async with httpx.AsyncClient(verify=False, timeout=20.0) as c:
            r = await c.post(OAUTH_REGISTER_URL, content=body.encode(), headers=hdrs)
        if r.status_code == 200:
            j = r.json()
            d = j.get('data', j)
            if j.get('code', 0) == 0 and ('uid' in d or 'uid' in j):
                return {'uid': str(d.get('uid') or j.get('uid')), 'password': password}
    except:
        pass
    return None

async def grant_oauth(uid, password):
    body = json.dumps({
        "client_id": 100067, "client_secret": CLIENT_SECRET, "client_type": 2,
        "device_id": gen_device(), "password": password, "response_type": "token", "uid": int(uid)
    }, separators=(',', ':'))
    hdrs = {
        "Host": "ffmconnect.live.gop.garenanow.com",
        "User-Agent": f"GarenaMSDK/4.0.44(ASUS_AI2501_B ;Android 12;en;US;app {CLIENT_VERSION} {CLIENT_VERSION_CODE};)",
        "Content-Type": "application/json; charset=utf-8",
    }
    for _ in range(3):
        try:
            async with httpx.AsyncClient(verify=False, timeout=15.0) as c:
                r = await c.post(OAUTH_TOKEN_URL, content=body.encode(), headers=hdrs)
            if r.status_code == 200:
                j = r.json()
                d = j.get('data') or j
                if d.get('open_id') and d.get('access_token'):
                    return {
                        'open_id': str(d['open_id']),
                        'access_token': d['access_token'],
                        'platform': d.get('platform', 4),
                        'field': encode_open_id(str(d['open_id'])).encode()
                    }
        except:
            pass
        await asyncio.sleep(0.5)
    return None

async def major_login(uid, password, at, oid, platform, region):
    fields = {
        3: str(datetime.now())[:-7], 4: "free fire", 5: 1, 7: REMOTE_VERSION,
        8: "Android OS 13 / API-33", 9: "Handheld", 10: "Singtel", 11: "WIFI",
        12: 1280, 13: 720, 14: "240", 15: "x86-64", 16: 7597, 17: "Adreno (TM) 730",
        18: "OpenGL ES 3.2", 19: "Google|" + str(uuid.uuid4()), 20: "1.1.1.1",
        21: "en", 22: str(oid), 23: str(platform), 24: "Handheld", 25: "OnePlus CPH2411",
        26: "SA", 29: str(at), 30: 1, 41: "Singtel", 42: "WIFI",
        57: "1ac4b80ecf0478a44203bf8fac6120f5", 60: 30000, 61: 15000, 62: 5000, 64: 28000,
        65: 34308, 66: 28000, 67: 34308, 73: 3, 76: 2, 78: 2, 79: 1, 81: "32", 83: CLIENT_VERSION_CODE,
        86: "OpenGLES2", 87: 4095, 88: platform, 92: 12000, 93: "android_max", 97: "1", 98: "1",
        99: str(platform), 100: str(platform), 102: {}, 104: 77149, 105: 1,
    }
    enc = aes_hex(build_proto(fields).hex())
    hdrs = {
        "Accept-Encoding": "gzip", "Authorization": "Bearer", "Connection": "Keep-Alive",
        "Content-Type": "application/x-www-form-urlencoded", "Host": LOGIN_URL.replace('https://', ''),
        "ReleaseVersion": RELEASE_VERSION, "Content-Length": str(len(enc)),
        "User-Agent": "UnityPlayer/2018.4.12f1", "X-GA": "v1 1",
        "X-GA-SV": str(int(time.time())), "X-Unity-Version": "2018.4.12f1",
    }
    try:
        async with httpx.AsyncClient(verify=False, timeout=30.0) as c:
            r = await c.post(f"{LOGIN_URL}/MajorLogin", headers=hdrs, content=enc)
        if r.status_code == 200 and len(r.content) > 10:
            raw = r.content
            body = raw[64:] if len(raw) > 64 else raw
            text = body.decode('utf-8', 'ignore')
            if 'eyJ' not in text:
                text = raw.decode('utf-8', 'ignore')
            jwt_token = ''
            js = text.find('eyJ')
            if js != -1:
                jwt_token = text[js:]
                sd = jwt_token.find('.', jwt_token.find('.') + 1)
                if sd != -1:
                    jwt_token = jwt_token[:sd + 44]
            return {'account_id': decode_jwt(jwt_token) if jwt_token else 'N/A', 'jwt_token': jwt_token}
    except:
        pass
    return {}

async def generate_account(region, account_name="KAIS"):
    guest = await register_guest("KAIS")
    if not guest:
        return None
    uid, pw = guest['uid'], guest['password']
    oauth = await grant_oauth(uid, pw)
    if not oauth:
        return None
    name = gen_name(account_name)
    fields = {
        1: name, 2: oauth['access_token'].encode(), 3: oauth['open_id'].encode(),
        5: 102000007, 6: 4, 7: 1, 13: 1, 14: oauth['field'], 15: REGION_LANG.get(region, 'en'),
        16: 2, 17: 1, 20: REMOTE_VERSION.encode(), 21: 1
    }
    enc = aes_hex(build_proto(fields).hex())
    hdrs = {
        "Accept-Encoding": "gzip", "Authorization": "Bearer", "Connection": "Keep-Alive",
        "Content-Type": "application/x-www-form-urlencoded", "Host": LOGIN_URL.replace('https://', ''),
        "ReleaseVersion": RELEASE_VERSION, "Content-Length": str(len(enc)),
        "User-Agent": "UnityPlayer/2018.4.12f1", "X-GA": "v1 1",
        "X-GA-SV": str(int(time.time())), "X-Unity-Version": "2018.4.12f1",
    }
    try:
        async with httpx.AsyncClient(verify=False, timeout=30.0) as c:
            await c.post(f"{LOGIN_URL}/MajorRegister", headers=hdrs, content=enc)
    except:
        pass
    login = await major_login(uid, pw, oauth['access_token'], oauth['open_id'], oauth['platform'], region)
    return {
        'uid': uid, 'password': pw, 'name': name, 'region': region,
        'account_id': login.get('account_id', 'N/A'),
        'jwt_token': login.get('jwt_token', ''),
    }

# ========== Telegram ==========
user_state = {}

def menu_kb():
    kb = []
    regions = list(REGION_LANG.keys())
    for i in range(0, len(regions), 3):
        kb.append([InlineKeyboardButton(r, callback_data=f"rg:{r}") for r in regions[i:i+3]])
    return InlineKeyboardMarkup(kb)

def count_kb(region):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("10", callback_data=f"ct:{region}:10"),
         InlineKeyboardButton("50", callback_data=f"ct:{region}:50"),
         InlineKeyboardButton("100", callback_data=f"ct:{region}:100")],
        [InlineKeyboardButton("200", callback_data=f"ct:{region}:200"),
         InlineKeyboardButton("500", callback_data=f"ct:{region}:500"),
         InlineKeyboardButton("1000", callback_data=f"ct:{region}:1000")],
        [InlineKeyboardButton("✏️ عدد مخصص", callback_data=f"ct:{region}:custom")],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"🔥 *{BOT_NAME}*\n\n👑 المطور: {OWNER_USERNAME}\n\nاختر السيرفر:",
        reply_markup=menu_kb(),
        parse_mode=ParseMode.MARKDOWN
    )

async def cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    uid_user = q.from_user.id
    if data.startswith("rg:"):
        region = data.split(":")[1]
        user_state[uid_user] = {"region": region}
        await q.edit_message_text(f"✅ اخترت *{region}*\nاختر العدد:", reply_markup=count_kb(region), parse_mode=ParseMode.MARKDOWN)
    elif data.startswith("ct:"):
        parts = data.split(":")
        region, count = parts[1], parts[2]
        if count == "custom":
            user_state[uid_user] = {"region": region, "awaiting": True}
            await q.edit_message_text("✏️ أرسل العدد (مثال: 250):")
            return
        await run_gen(q, region, int(count))

async def run_gen(q, region, count):
    await q.edit_message_text(f"🚀 توليد {count} حساب على *{region}*...", parse_mode=ParseMode.MARKDOWN)
    accounts = []
    tokens = []
    progress = await q.message.reply_text(f"⏳ 0/{count}")
    for i in range(count):
        try:
            acc = await generate_account(region)
            if acc:
                accounts.append(acc)
                if acc.get('jwt_token'):
                    tokens.append((acc['uid'], acc['jwt_token']))
        except:
            pass
        if (i + 1) % 5 == 0:
            try:
                await progress.edit_text(f"⏳ {len(accounts)}/{count}")
            except:
                pass
    if accounts:
        content = "\n".join(f"{a['uid']}:{a['password']}" for a in accounts)
        f = io.BytesIO(content.encode())
        f.name = f"accounts-{region}.txt"
        await q.message.reply_document(document=f, caption=f"✅ {len(accounts)} حساب")
    if tokens:
        tcontent = "\n".join(f"{u}:{t}" for u, t in tokens)
        tf = io.BytesIO(tcontent.encode())
        tf.name = f"tokens-{region}.txt"
        await q.message.reply_document(document=tf, caption=f"🔑 {len(tokens)} توكن")
    await progress.edit_text(f"✅ انتهى: {len(accounts)}/{count}")

async def msg_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid_user = update.effective_user.id
    st = user_state.get(uid_user, {})
    if st.get("awaiting"):
        txt = update.message.text.strip()
        if txt.isdigit() and 1 <= int(txt) <= 1000:
            st["awaiting"] = False
            region = st.get("region", "ME")
            await update.message.reply_text(f"🚀 بدء توليد {int(txt)} على {region}")
            accounts = []
            tokens = []
            for i in range(int(txt)):
                try:
                    acc = await generate_account(region)
                    if acc:
                        accounts.append(acc)
                        if acc.get('jwt_token'):
                            tokens.append((acc['uid'], acc['jwt_token']))
                except:
                    pass
            if accounts:
                content = "\n".join(f"{a['uid']}:{a['password']}" for a in accounts)
                f = io.BytesIO(content.encode())
                f.name = f"accounts-{region}.txt"
                await update.message.reply_document(document=f, caption=f"✅ {len(accounts)} حساب")
            if tokens:
                tcontent = "\n".join(f"{u}:{t}" for u, t in tokens)
                tf = io.BytesIO(tcontent.encode())
                tf.name = f"tokens-{region}.txt"
                await update.message.reply_document(document=tf, caption=f"🔑 {len(tokens)} توكن")
        else:
            await update.message.reply_text("❌ رقم غير صالح")

def main():
    print("[*] تشغيل البوت...")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, msg_handler))
    print("[*] البوت جاهز")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
