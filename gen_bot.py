#!/usr/bin/env python3
# KAIS · Termux/Render Guest Account Generator Bot
from __future__ import annotations
import base64, hashlib, hmac, json, os, random, re, uuid, string, sys, threading, secrets, time, types, traceback, asyncio, socket, gzip, io
from datetime import datetime
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import httpx
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from rich.console import Console
from rich.panel import Panel
from rich import box
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# ========== الثوابت ==========
BOT_TOKEN = os.getenv("BOT_TOKEN", "9286521693:AAHMJDf16OOmWjKFHZUDCZjAKr5JcUlYg4A")
OWNER_USERNAME = "@kais"
BOT_NAME = "KAIS · FF Guest Gen"

CLIENT_VERSION_CODE = "2019118525"
OAUTH_TOKEN_URL = "https://ffmconnect.live.gop.garenanow.com/api/v2/oauth/guest/token:grant"
OAUTH_REGISTER_URL = "https://ffmconnect.live.gop.garenanow.com/api/v2/oauth/guest:register"
CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
LOGIN_URL = "https://loginbp.ggpolarbear.com"

# افتراضي إذا فشل AutoUpdate
DEFAULT_REMOTE_VERSION = "1.104.1"
DEFAULT_RELEASE_VERSION = "OB56"
CLIENT_VERSION = "2.132.1"
REMOTE_VERSION = DEFAULT_REMOTE_VERSION
RELEASE_VERSION = DEFAULT_RELEASE_VERSION

console = Console()
_AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
_AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

REGION_LANG = {
    "ME": "ar", "IND": "hi", "ID": "id", "VN": "vi", "TH": "th",
    "BD": "bn", "PK": "ur", "TW": "zh", "CIS": "ru", "SG": "en", "SAC": "es",
}
RANGES = {
    "IND": ("IN", "117.192.0.0/14"), "ID": ("ID", "36.64.0.0/10"), "TH": ("TH", "171.96.0.0/13"),
    "VN": ("VN", "14.160.0.0/11"), "SG": ("SG", "118.189.0.0/16"), "BR": ("BR", "177.0.0.0/8"),
    "BD": ("BD", "114.130.0.0/16"), "PK": ("PK", "39.32.0.0/11"), "TW": ("TW", "1.160.0.0/12"),
    "ME": ("SA", "37.224.0.0/12"), "US": ("US", "8.0.0.0/8"), "SAC": ("AR", "181.0.0.0/12"),
    "CIS": ("RU", "5.0.0.0/11"),
}

# ========== دوال التشفير والبروتوبف ==========
def encode_varint(value: int) -> bytes:
    if value < 0: return b''
    chunks = []
    while True:
        chunk = value & 127
        value >>= 7
        if value: chunk |= 128
        chunks.append(chunk)
        if not value: break
    return bytes(chunks)

def create_varint_field(field_number: int, value: int) -> bytes:
    return encode_varint(field_number << 3 | 0) + encode_varint(value)

def create_length_delimited_field(field_number: int, value) -> bytes:
    payload = value.encode() if isinstance(value, str) else value
    return encode_varint(field_number << 3 | 2) + encode_varint(len(payload)) + payload

def build_proto_packet(fields: dict) -> bytes:
    packet = bytearray()
    for field, value in fields.items():
        if isinstance(value, dict):
            packet.extend(create_length_delimited_field(field, build_proto_packet(value)))
        elif isinstance(value, int):
            packet.extend(create_varint_field(field, value))
        elif isinstance(value, (str, bytes)):
            packet.extend(create_length_delimited_field(field, value))
    return bytes(packet)

def aes_encrypt_hex(hex_payload: str) -> bytes:
    plaintext = bytes.fromhex(hex_payload)
    return AES.new(_AES_KEY, AES.MODE_CBC, _AES_IV).encrypt(pad(plaintext, AES.block_size))

def aes_encrypt_to_hex(hex_payload: str) -> str:
    plaintext = bytes.fromhex(hex_payload)
    return AES.new(_AES_KEY, AES.MODE_CBC, _AES_IV).encrypt(pad(plaintext, AES.block_size)).hex()

def normalize_login_response(raw: bytes) -> bytes:
    if not raw: return raw
    if len(raw) > 64:
        stripped = raw[64:]
        if len(stripped) > 8: return stripped
    return raw

def _sign_body(body):
    return hmac.new(CLIENT_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()

def generate_device_id(prefix="02"):
    return f"{prefix}-{uuid.uuid4()}"

def generate_custom_password(prefix, suffix_digits):
    chars = string.ascii_uppercase + string.digits
    return f"{prefix}_{''.join(random.choices(chars, k=10))}_{''.join(random.choices(chars, k=5))}"

def generate_random_name(base_name, suffix_digits=None):
    prefix = (base_name or 'KAIS')[:12]
    remaining = 12 - len(prefix)
    digits = suffix_digits[:remaining] if suffix_digits else f'{random.randint(0, 10**remaining-1):0{remaining}d}'
    subs = {str(d): c for d, c in zip('0123456789', '₀₁₂₃₄₅₆₇₈₉')}
    return prefix + ''.join(subs[d] for d in digits)

def _encode_open_id(original):
    keystream = [48,48,48,50,48,49,55,48,48,48,48,48,50,48,49,55,48,48,48,48,48,50,48,49,55,48,48,48,48,48,50,48]
    encoded = ''.join(chr(ord(c) ^ keystream[i % len(keystream)]) for i, c in enumerate(original))
    return {'open_id': original, 'field_14': encoded}

def decode_jwt_token(jwt_token):
    try:
        parts = jwt_token.split('.')
        if len(parts) >= 2:
            payload = parts[1]
            padding = 4 - len(payload) % 4
            if padding != 4: payload += '=' * padding
            data = json.loads(base64.urlsafe_b64decode(payload))
            return str(data.get('account_id') or data.get('external_id') or 'N/A')
    except: pass
    return 'N/A'

def parse_protobuf_fields(data: bytes) -> dict:
    fields = {}
    i, n = 0, len(data)
    def _rv(buf, idx):
        r = s = 0
        while idx < len(buf):
            b = buf[idx]; idx += 1
            r |= (b & 0x7F) << s
            if not (b & 0x80): break
            s += 7
            if s > 70: break
        return r, idx
    while i < n:
        try: key, i = _rv(data, i)
        except: break
        fno, wire = key >> 3, key & 7
        if wire == 0: v, i = _rv(data, i); fields[fno] = v
        elif wire == 2:
            ln, i = _rv(data, i)
            if i + ln > n: break
            fields[fno] = data[i:i+ln]; i += ln
        elif wire == 5: i += 4
        elif wire == 1: i += 8
        else: break
    return fields

def extract_session_secrets(raw: bytes):
    fields = parse_protobuf_fields(raw)
    if all(k in fields for k in (21,22,23)) and isinstance(fields[22], bytes) and isinstance(fields[23], bytes):
        return fields[22], fields[23], int(fields[21]) if not isinstance(fields[21], int) else fields[21]
    for v in fields.values():
        if isinstance(v, bytes) and len(v) >= 8:
            nf = parse_protobuf_fields(v)
            if all(k in nf for k in (21,22,23)) and isinstance(nf[22], bytes) and isinstance(nf[23], bytes):
                return nf[22], nf[23], int(nf[21]) if not isinstance(nf[21], int) else nf[21]
    return None, None, None

def extract_client_base_url(raw: bytes):
    fields = parse_protobuf_fields(raw)
    def _u(v):
        if isinstance(v, bytes):
            try: v = v.decode('utf-8','ignore')
            except: return None
        if isinstance(v, str):
            v = v.strip().rstrip('/')
            if v.startswith('http'): return v
        return None
    u = _u(fields.get(10))
    if u: return u
    for v in fields.values():
        if isinstance(v, bytes):
            nf = parse_protobuf_fields(v)
            u = _u(nf.get(10))
            if u: return u
    return None

def get_ip_and_country(region):
    import ipaddress
    data = RANGES.get(region.upper())
    if not data: return ("1.1.1.1", "US")
    country, cidr = data
    net = ipaddress.ip_network(cidr)
    return (str(net[random.randint(1, net.num_addresses-2)]), country)

# ========== AutoUpdate (fail-safe) ==========
def try_update():
    global CLIENT_VERSION, REMOTE_VERSION, RELEASE_VERSION
    try:
        from google_play_scraper import app as gp_app
        r = gp_app('com.dts.freefiremax', lang='en', country='sg')
        cv = r['version']
        with httpx.Client(verify=False, timeout=10.0) as s:
            resp = s.get('https://version.ffmax.purplevioleto.com/live/ver.php', params={
                'version': cv, 'lang': 'en', 'device': 'android',
                'channel': 'android_max', 'appstore': 'googleplay_max', 'region': 'SG',
                'device_name': 'google G011A', 'device_CPU': 'ARMv7 VFPv3 NEON VMH',
                'device_GPU': 'Adreno (TM) 640', 'device_mem': '1993',
            })
            resp.raise_for_status()
            d = resp.json()
            CLIENT_VERSION = cv
            REMOTE_VERSION = d['remote_version'].rstrip('/')
            RELEASE_VERSION = d['latest_release_version']
            print(f"[+] AutoUpdate OK: {RELEASE_VERSION}")
    except Exception as e:
        print(f"[!] AutoUpdate failed ({e}) — using defaults")
        CLIENT_VERSION = "2.132.1"
        REMOTE_VERSION = DEFAULT_REMOTE_VERSION
        RELEASE_VERSION = DEFAULT_RELEASE_VERSION

# ========== دوال التوليد ==========
async def register_guest(password_prefix, suffix_digits):
    try:
        password = generate_custom_password(password_prefix, suffix_digits)
        body = json.dumps({"app_id":100067,"client_type":2,"password":password,"source":2}, separators=(',',':'))
        hdrs = {
            "User-Agent": f"GarenaMSDK/4.0.44(ASUS_AI2501_B ;Android 12;en;US;app {CLIENT_VERSION} {CLIENT_VERSION_CODE};)",
            "Authorization": "Signature " + _sign_body(body),
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
            "Content-Length": str(len(body)),
        }
        async with httpx.AsyncClient(verify=False, timeout=20.0) as c:
            r = await c.post(OAUTH_REGISTER_URL, content=body.encode(), headers=hdrs)
        if r.status_code == 200:
            j = r.json()
            data = j.get('data', j)
            if j.get('code',0)==0 and ('uid' in data or 'uid' in j):
                return {'uid': str(data.get('uid') or j.get('uid')), 'password': password}
        return None
    except Exception as e:
        print(f"[-] register_guest: {e}")
        return None

async def grant_oauth(uid, password):
    try:
        body = json.dumps({
            "client_id":100067, "client_secret":CLIENT_SECRET, "client_type":2,
            "device_id":generate_device_id(), "password":password,
            "response_type":"token", "uid":int(uid)
        }, separators=(',',':'))
        hdrs = {
            "Host":"ffmconnect.live.gop.garenanow.com",
            "User-Agent":f"GarenaMSDK/4.0.44(ASUS_AI2501_B ;Android 12;en;US;app {CLIENT_VERSION} {CLIENT_VERSION_CODE};)",
            "Content-Type":"application/json; charset=utf-8",
            "Accept":"application/json", "Content-Length":str(len(body)),
        }
        for _ in range(3):
            try:
                async with httpx.AsyncClient(verify=False, timeout=15.0) as c:
                    r = await c.post(OAUTH_TOKEN_URL, content=body.encode(), headers=hdrs)
                if r.status_code == 200:
                    j = r.json(); d = j.get("data") or j
                    oid, at = d.get("open_id"), d.get("access_token")
                    if oid and at:
                        fd = _encode_open_id(str(oid))
                        return {'open_id':str(oid),'access_token':at,'platform':d.get('platform',4),'field':fd['field_14'].encode()}
            except: pass
            await asyncio.sleep(0.5)
        return None
    except: return None

async def major_login(uid, password, access_token, open_id, platform, region):
    try:
        ip, country = get_ip_and_country(region)
        avail = random.randint(26000, 30000)
        fields = {
            3:str(datetime.now())[:-7],4:"free fire",5:1,7:REMOTE_VERSION,
            8:"Android OS 13 / API-33",9:"Handheld",10:"Singtel",11:"WIFI",
            12:1280,13:720,14:"240",15:"x86-64",16:7597,17:"Adreno (TM) 730",
            18:"OpenGL ES 3.2",19:"Google|"+str(uuid.uuid4()),20:str(ip),
            21:"en",22:str(open_id),23:str(platform),24:"Handheld",25:"OnePlus CPH2411",
            26:str(country),29:str(access_token),30:1,41:"Singtel",42:"WIFI",
            57:"1ac4b80ecf0478a44203bf8fac6120f5",60:30000,
            61:random.randint(10000,20000),62:random.randint(4000,6000),
            64:avail,65:34308,66:avail,67:34308,73:3,76:2,78:2,79:1,81:"32",
            83:CLIENT_VERSION_CODE,86:"OpenGLES2",87:4095,88:platform,92:random.randint(10000,13000),
            93:"android_max",97:"1",98:"1",99:str(platform),100:str(platform),
            102:{},104:77149,105:1,
        }
        enc = aes_encrypt_hex(build_proto_packet(fields).hex())
        url = f"{LOGIN_URL}/MajorLogin"
        hdrs = {
            "Accept-Encoding":"gzip","Authorization":"Bearer",
            "Connection":"Keep-Alive","Content-Type":"application/x-www-form-urlencoded",
            "Host":LOGIN_URL.replace('https://',''),"ReleaseVersion":RELEASE_VERSION,
            "Content-Length":str(len(enc)),"User-Agent":"UnityPlayer/2018.4.12f1",
            "X-GA":"v1 1","X-GA-SV":str(int(time.time())),"X-Unity-Version":"2018.4.12f1",
        }
        async with httpx.AsyncClient(verify=False, timeout=30.0) as c:
            r = await c.post(url, headers=hdrs, content=enc)
        if r.status_code == 200 and len(r.content) > 10:
            raw = r.content
            body = normalize_login_response(raw)
            text = body.decode('utf-8','ignore')
            if 'eyJ' not in text: text = raw.decode('utf-8','ignore')
            jwt_token = ''
            js = text.find('eyJ')
            if js != -1:
                jwt_token = text[js:]
                sd = jwt_token.find('.', jwt_token.find('.')+1)
                if sd != -1: jwt_token = jwt_token[:sd+44]
            sk, si, st = extract_session_secrets(body)
            return {'account_id':decode_jwt_token(jwt_token) if jwt_token else 'N/A',
                    'jwt_token':jwt_token,'session_key':sk,'session_iv':si,'session_ts':st,
                    'login_payload':enc,'client_base_url':extract_client_base_url(body)}
        return {}
    except Exception as e:
        print(f"[-] major_login: {e}")
        return {}

async def create_full_account(region, account_name, password_prefix):
    suffix = f'{random.randint(0,999999):06d}'
    guest = await register_guest(password_prefix, suffix)
    if not guest: return None
    uid, pw = guest['uid'], guest['password']
    oauth = await grant_oauth(uid, pw)
    if not oauth: return None
    name = generate_random_name(account_name, suffix)
    fields = {1:name,2:oauth['access_token'].encode(),3:oauth['open_id'].encode(),
              5:102000007,6:4,7:1,13:1,14:oauth['field'],15:REGION_LANG.get(region,'en'),
              16:2,17:1,20:REMOTE_VERSION.encode(),21:1}
    enc = aes_encrypt_hex(build_proto_packet(fields).hex())
    hdrs = {
        "Accept-Encoding":"gzip","Authorization":"Bearer","Connection":"Keep-Alive",
        "Content-Type":"application/x-www-form-urlencoded",
        "Host":LOGIN_URL.replace('https://',''),"ReleaseVersion":RELEASE_VERSION,
        "Content-Length":str(len(enc)),"User-Agent":"UnityPlayer/2018.4.12f1",
        "X-GA":"v1 1","X-GA-SV":str(int(time.time())),"X-Unity-Version":"2018.4.12f1",
    }
    async with httpx.AsyncClient(verify=False, timeout=30.0) as c:
        await c.post(f"{LOGIN_URL}/MajorRegister", headers=hdrs, content=enc)
    login = await major_login(uid, pw, oauth['access_token'], oauth['open_id'], oauth['platform'], region)
    return {
        'uid': uid, 'password': pw, 'name': name, 'region': region,
        'account_id': login.get('account_id','N/A'),
        'jwt_token': login.get('jwt_token',''),
    }

# ========== Telegram Handlers ==========
user_state: dict[int, dict] = {}

def get_menu_keyboard():
    kb = []
    regions = list(REGION_LANG.keys())
    for i in range(0, len(regions), 3):
        row = [InlineKeyboardButton(r, callback_data=f"rg:{r}") for r in regions[i:i+3]]
        kb.append(row)
    return InlineKeyboardMarkup(kb)

def get_count_keyboard(region):
    kb = [
        [InlineKeyboardButton("10", callback_data=f"ct:{region}:10"),
         InlineKeyboardButton("50", callback_data=f"ct:{region}:50"),
         InlineKeyboardButton("100", callback_data=f"ct:{region}:100")],
        [InlineKeyboardButton("200", callback_data=f"ct:{region}:200"),
         InlineKeyboardButton("500", callback_data=f"ct:{region}:500"),
         InlineKeyboardButton("1000", callback_data=f"ct:{region}:1000")],
        [InlineKeyboardButton("✏️ عدد مخصص", callback_data=f"ct:{region}:custom")],
    ]
    return InlineKeyboardMarkup(kb)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"🔥 *{BOT_NAME}*\n\n"
        f"👑 المطور: {OWNER_USERNAME}\n\n"
        f"اختر السيرفر لتوليد حسابات الضيف:",
        reply_markup=get_menu_keyboard(),
        parse_mode=ParseMode.MARKDOWN
    )

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id
    if data.startswith("rg:"):
        region = data.split(":")[1]
        user_state[user_id] = {"region": region}
        await query.edit_message_text(
            f"✅ اخترت سيرفر: *{region}*\n\nاختر عدد الحسابات:",
            reply_markup=get_count_keyboard(region),
            parse_mode=ParseMode.MARKDOWN
        )
    elif data.startswith("ct:"):
        parts = data.split(":")
        region, count = parts[1], parts[2]
        if count == "custom":
            user_state[user_id] = {"region": region, "awaiting_count": True}
            await query.edit_message_text("✏️ أرسل العدد المطلوب كرسالة نصية (مثلاً 250):")
            return
        count = int(count)
        await run_generation(query, region, count)
    elif data.startswith("view:"):
        region = data.split(":")[1]
        await show_saved_accounts(query, region)

async def run_generation(query, region, count):
    chat_id = query.message.chat_id
    await query.edit_message_text(
        f"🚀 بدء توليد *{count}* حساب على سيرفر *{region}*...\n"
        f"⏳ قد يستغرق هذا دقيقة أو أكثر",
        parse_mode=ParseMode.MARKDOWN
    )
    
    accounts = []
    tokens = []
    progress_msg = await query.message.reply_text(f"⏳ التقدم: 0/{count}")
    
    async def worker(idx):
        try:
            acc = await create_full_account(region, "KAIS", "KAIS")
            if acc:
                accounts.append(acc)
                if acc.get('jwt_token'):
                    tokens.append((acc['uid'], acc['jwt_token']))
                return True
        except: pass
        return False
    
    for i in range(count):
        try:
            await worker(i)
        except: pass
        if (i+1) % 5 == 0:
            try:
                await progress_msg.edit_text(f"⏳ التقدم: {len(accounts)}/{count}")
            except: pass
    
    # احفظ الملفات
    try:
        acc_txt = io.BytesIO()
        acc_txt.write("\n".join(f"{a['uid']}:{a['password']}" for a in accounts).encode())
        acc_txt.seek(0)
        await query.message.reply_document(
            document=acc_txt,
            filename=f"accounts-{region}.txt",
            caption=f"✅ *{len(accounts)}* حساب لسيرفر *{region}*\n📝 UID:Password",
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception as e:
        await progress_msg.edit_text(f"❌ خطأ في حفظ الملف: {e}")
        return
    
    if tokens:
        try:
            tok_txt = io.BytesIO()
            tok_txt.write("\n".join(f"{u}:{t}" for u, t in tokens).encode())
            tok_txt.seek(0)
            await query.message.reply_document(
                document=tok_txt,
                filename=f"tokens-{region}.txt",
                caption=f"🔑 *{len(tokens)}* توكن JWT لسيرفر *{region}*\n📝 UID:JWT",
                parse_mode=ParseMode.MARKDOWN
         
