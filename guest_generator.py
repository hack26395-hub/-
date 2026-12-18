# -*- coding: utf-8 -*-
"""
JXE BR RANK GLORY — Anti-Detection Guest Account Generator v2
- 24 real devices rotation
- Multi-IP pools per region
- Sequential generation with smart delays
- Unique device fingerprint per account
- Varied User-Agents
"""

import hmac
import hashlib
import re
import httpx
import requests
import string
import random
import json
import time
import os
import sys
import uuid
import threading
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Optional, List, Any, Tuple
from urllib.parse import quote

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import urllib3
import socket

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
try:
    import urllib3.util.connection as _u3_conn
    _u3_conn.allowed_gai_family = lambda: socket.AF_INET
except Exception:
    pass

# ==================== CONFIG ====================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")


class Config:
    ACCOUNTS_FILE = ACCOUNTS_FILE
    API_HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    API_SECRET_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"

    AES_KEY = b"4>!?DMF*4U+:T$.4"
    AES_IV = b"tru1*eN!tIC.b}j~"

    CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    APP_ID = 100067
    RELEASE_VER = "OB56"
    GAME_VERSION = "1.135.3"
    GAME_VERSION_CODE = "2019121489"
    GA_SV = "1794926872"
    UNITY_VERSION = "2018.4.12f1"

    URL_GUEST_REGISTER = "https://100067.connect.garena.com/api/v2/oauth/guest:register"
    URL_TOKEN_GRANT = "https://100067.connect.garena.com/api/v2/oauth/guest/token:grant"
    URL_MAJOR_LOGIN = "https://loginbp.ppmainecoonghj.com/MajorLogin"
    URL_MAJOR_REGISTER = "https://loginbp.ppmainecoonghj.com/MajorRegister"
    URL_NEWBIE_CHOICE = "https://loginbp.ppmainecoonghj.com/ChooseNewbieChoice"
    URL_GETLOGIN_IND = "https://clientbp.freefireind.in/GetLoginData"

    REGION_LANG = {
        "BD": "bn", "IND": "hi", "PK": "ur", "SG": "en", "ID": "id",
        "ME": "ar", "CIS": "ru", "TH": "th", "EU": "en", "US": "en",
        "SAC": "es", "LK": "en", "VN": "vi", "BR": "pt", "NA": "en"
    }

    BRAND = "JXE"
    PASSWORD_PREFIX = "JXE"
    NICK_PREFIX = "JXE"


# ==================== ANTI-DETECTION POOLS ====================

REGIONAL_IPS = {
    "ME": [
        "37.224.120.15", "37.224.88.33", "37.224.202.14", "37.224.55.77",
        "82.167.12.33", "82.167.44.18", "178.130.120.15", "178.130.88.90",
        "212.100.220.14", "212.100.180.44", "5.42.184.20", "5.42.200.55",
        "185.177.120.45", "185.177.80.12", "94.230.55.12", "94.230.77.88",
        "196.210.70.88", "196.210.150.22", "41.35.120.15", "41.35.180.66",
    ],
    "BD": [
        "103.145.210.140", "103.191.178.178", "103.191.179.228",
        "103.205.180.12", "103.108.144.50", "119.30.67.12",
        "103.88.140.15", "103.112.60.88", "103.95.220.14",
    ],
    "IND": [
        "103.212.144.10", "49.36.128.45", "106.51.72.18",
        "117.211.89.20", "182.64.55.12", "106.72.88.15",
        "49.36.200.77", "117.211.120.33",
    ],
    "PK": [
        "110.37.224.15", "182.185.120.25", "119.73.126.99",
        "119.73.180.45", "110.37.180.88",
    ],
    "ID": [
        "103.10.66.12", "180.252.88.19", "114.124.200.55",
        "180.252.180.77", "103.10.88.45",
    ],
    "SG": [
        "103.252.112.5", "118.189.15.22", "165.225.112.44",
        "118.189.88.18", "103.252.180.99",
    ],
}

REGIONAL_AREAS = {
    "ME": [("Riyadh", "A"), ("Dubai", "B"), ("Jeddah", "C"), ("Cairo", "D"), ("Kuwait City", "E")],
    "BD": [("Dhaka", "A"), ("Chittagong", "B"), ("Rajshahi", "C"), ("Sylhet", "E"), ("Khulna", "D")],
    "IND": [("Mumbai", "A"), ("Delhi", "B"), ("Bangalore", "C"), ("Kolkata", "D")],
    "PK": [("Karachi", "A"), ("Lahore", "B"), ("Islamabad", "C")],
    "ID": [("Jakarta", "A"), ("Surabaya", "B"), ("Bandung", "C")],
    "SG": [("Singapore", "A")],
}

# 28 real devices rotation — anti-detection
DEVICES = [
    ("samsung SM-E135F", "Android OS 14 / API-34 (UP1A.231005.007/E135FXXSEEZE2)", "Mali-G52", "OpenGL ES 3.2 v1.r38p1-01bet0-mbs2v41_0.6d20ec041e51b2f2d25dfc265586ebe8"),
    ("samsung SM-A055F", "Android OS 13 / API-33 (TP1A.220624.014/A055FXXU3BWH1)", "Mali-G57", "OpenGL ES 3.2 v1.r29p0-01eac0"),
    ("samsung SM-A155F", "Android OS 14 / API-34 (UP1A.231005.007/A155FXXU2AXA1)", "Mali-G57", "OpenGL ES 3.2 v1.r38p1-01bet0"),
    ("samsung SM-M135F", "Android OS 13 / API-33 (TP1A.220624.014/M135FXXU3AWA2)", "Mali-G68", "OpenGL ES 3.2 v1.r29p0-01eac0"),
    ("samsung SM-G990B", "Android OS 14 / API-34 (UP1A.231005.007/G990BXXU9GXB1)", "Adreno (TM) 730", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("Xiaomi Redmi Note 12", "Android OS 13 / API-33 (TKQ1.221114.001/OS1.0.4.0.TMQMIXM)", "Adreno (TM) 610", "OpenGL ES 3.2 v1.r29p0-01eac0"),
    ("Xiaomi 2201117TY", "Android OS 14 / API-34 (UKQ1.231003.002/OS1.0.8.0.ULGMIXM)", "Adreno (TM) 642L", "OpenGL ES 3.2 v1.r45p1-01bet0"),
    ("Xiaomi 22101316G", "Android OS 14 / API-34 (UKQ1.231003.002/OS1.0.6.0.UMTMIXM)", "Adreno (TM) 642L", "OpenGL ES 3.2 v1.r45p1-01bet0"),
    ("Xiaomi 23049PCD8G", "Android OS 14 / API-34 (UKQ1.231003.002/OS1.0.9.0.UMGMIXM)", "Adreno (TM) 730", "OpenGL ES 3.2 v1.r45p1-01bet0"),
    ("OnePlus CPH2411", "Android OS 14 / API-34 (RKQ1.211119.001/CPH2411_11_A.32)", "Adreno (TM) 730", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("OnePlus LE2101", "Android OS 13 / API-33 (TP1A.220905.001/LE2101_11_A.28)", "Adreno (TM) 660", "OpenGL ES 3.2 v1.r32p1-01bet0"),
    ("OnePlus CPH2449", "Android OS 14 / API-34 (RKQ1.211119.001/CPH2449_11_A.45)", "Adreno (TM) 740", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("OPPO CPH2307", "Android OS 14 / API-34 (TP1A.220624.014/CPH2307_11_A.42)", "Adreno (TM) 730", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("OPPO CPH2487", "Android OS 13 / API-33 (TP1A.220624.014/CPH2487_11_A.22)", "Adreno (TM) 642L", "OpenGL ES 3.2 v1.r32p1-01bet0"),
    ("vivo V2250", "Android OS 14 / API-34 (TP1A.220624.014/V2250_14.0.15.2)", "Adreno (TM) 642L", "OpenGL ES 3.2 v1.r45p1-01bet0"),
    ("vivo V2225", "Android OS 13 / API-33 (TP1A.220624.014/V2225_13.0.12.1)", "Mali-G77 MC9", "OpenGL ES 3.2 v1.r29p0-01eac0"),
    ("realme RMX3630", "Android OS 13 / API-33 (TP1A.220624.014/RMX3630_11_A.22)", "Adreno (TM) 610", "OpenGL ES 3.2 v1.r29p0-01eac0"),
    ("realme RMX3771", "Android OS 14 / API-34 (UKQ1.231003.002/RMX3771_14.0.0.501)", "Adreno (TM) 642L", "OpenGL ES 3.2 v1.r45p1-01bet0"),
    ("Google Pixel 7", "Android OS 14 / API-34 (AP2A.240605.024/240605.009)", "Mali-G710", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("Google Pixel 6a", "Android OS 14 / API-34 (AP2A.240605.024/240605.009)", "Mali-G78 MP20", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("motorola moto g84 5G", "Android OS 13 / API-33 (T1TZS33.29-65-4/65-4)", "Adreno (TM) 619", "OpenGL ES 3.2 v1.r32p1-01bet0"),
    ("TECNO CK7n", "Android OS 13 / API-33 (TP1A.220624.014/CK7n-13-0-06)", "Mali-G57", "OpenGL ES 3.2 v1.r29p0-01eac0"),
    ("Infinix X6833B", "Android OS 14 / API-34 (UP1A.231005.007/X6833B-14-0-4)", "Mali-G57", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("HONOR RKY-LX1", "Android OS 13 / API-33 (TP1A.220624.014/7.1.0.191)", "Adreno (TM) 642L", "OpenGL ES 3.2 v1.r32p1-01bet0"),
    ("HUAWEI NAM-LX9", "Android OS 12 / API-31 (SP1A.210812.016/12.0.0.150)", "Mali-G57", "OpenGL ES 3.2 v1.r26p0-01eac0"),
    ("ASUS_AI2205", "Android OS 14 / API-34 (TKQ1.221114.001/34.0210.0210.225)", "Adreno (TM) 730", "OpenGL ES 3.2 v1.r44p1-01bet0"),
    ("nubia NX729J", "Android OS 14 / API-34 (UKQ1.231003.002/NX729J_V2.3.1)", "Adreno (TM) 730", "OpenGL ES 3.2 v1.r45p1-01bet0"),
    ("Nothing A065", "Android OS 14 / API-34 (UKQ1.231003.002/2406111345)", "Adreno (TM) 642L", "OpenGL ES 3.2 v1.r45p1-01bet0"),
]


def _build_ua(device_model: str, lang: str, region: str) -> str:
    return f"GarenaMSDK/4.0.44({device_model};Android 14;{lang};{region};app 1.135.3 2019121489;)"


USER_AGENTS = [
    _build_ua("samsung SM-E135F", "en", "BD"),
    _build_ua("samsung SM-A055F", "en", "BD"),
    _build_ua("Xiaomi Redmi Note 12", "en", "ME"),
    _build_ua("OnePlus CPH2411", "en", "ME"),
    _build_ua("OPPO CPH2307", "en", "ME"),
    _build_ua("vivo V2250", "en", "ME"),
    _build_ua("realme RMX3630", "en", "ME"),
    _build_ua("Google Pixel 7", "en", "ME"),
    _build_ua("motorola moto g84 5G", "en", "ME"),
    _build_ua("Infinix X6833B", "en", "ME"),
    _build_ua("HONOR RKY-LX1", "en", "ME"),
    _build_ua("ASUS_AI2205", "en", "ME"),
    _build_ua("Nothing A065", "en", "ME"),
    _build_ua("nubia NX729J", "en", "ME"),
    _build_ua("TECNO CK7n", "en", "ME"),
]


def pick_device_for_region(region: str) -> Tuple[Tuple[str, str, str, str], str]:
    dev = random.choice(DEVICES)
    lang = Config.REGION_LANG.get(region.upper(), "en")
    ua = _build_ua(dev[0], lang, region.upper())
    return dev, ua


def smart_delay(min_s: float = 8.0, max_s: float = 25.0) -> None:
    delay = random.uniform(min_s, max_s)
    print(f"[⏳] Anti-detection delay {delay:.1f}s before next account...")
    time.sleep(delay)


FIELD_22 = bytes.fromhex(
    "474752450101010074020000a1c032da9739fca9d42675b36ae2d8bb1eb62363db9e9aacf5e31b69bba429f196af2a8d"
    "07fc613241718f7b614109fa3ad737f74ed07d8102719606abe4a08b9535b4edebc820f32a71b5ec6c13691b95ff26dc"
    "3fc04c7b56961743ba398580cc82fe653005f417a05814f4d9a724a4b0c88954c141c765de7ee4833cf72db56cb65b04"
    "1440fbc85cb901eb6a8c391989645e18233d40eb488411d71cda9af027b9746d05a8d4eafa737db9dd4a876eee8ccb5a"
    "7d76ae9ac3c786a2e601bc0ebd50696a34b3b0e0e6ba74b4608cd73b3a513acda9eddc05d23dad74b4840d99e1c7abb7"
    "d880c1519806124ba63aeda42a5658e45b7311d5a7d0e1d1e17c95bb83c9f23c6d5ffa32ef2aa1314084727fff95704f"
    "5194e2f79cd02c5dd5407a31fade65f53246d7f1f2672ebad8ecbd5cef2f55358f20307b80642f2b694bb34bb51a3eeb"
    "f615f9e0dc8157f15adea4fb1187daeaf11141c5f4299bdfebf5da802ffcaa2d2c1dcda0ecba2af2fb95a03a93a60189"
    "508f1d55a3e8759fc12f1589a40be776f941250127a3a4c50cfb3c5272201181c615a479ff73b269f4d0ad427ec9579fe"
    "c714ce46821db1285f3aa6c4ac08c18d209dd1db665c497f24926fb63ffc299236bc12b8b0a8eec7b02fa1bd2a0d163b"
    "52520706a96aeda5b715144ad6f43760ac1b8e64d5513c4eb0a7beb8f1fc45acc92a8f7cee77fee3e3411a94fb81921a"
    "b347a61284d2031899677a0efe11a4fa40a46e53ff3d9e1e333de215eeaab16d8f16885c45f1a11cf28d4fe3d08f58d3"
    "4a0a326bb9bc4374fc5ebf3f8df781630b04d106791397c26a37f891aeb1722b72c3c21789f0753d63d508b2705d62a4b"
    "5671aefae8e902c041dea04bdbf71523a85bbbb3798e162133017d4751665cd1f6f3959dd5d48d7873541b8c0ade5731"
    "e94b8177f6b089"
)
KEYSTREAM = bytes([0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30])

_VERSION_CONFIG_CACHE: Dict[str, Tuple[str, str, str, str, str]] = {}
_VERCFG_SIGN_CACHE: Dict[str, str] = {"IND": "1.763c4ba554933976", "BD": "1.d730388340c30660", "SG": "1.f03abb0051baf3c6"}
DEFAULT_VERCFG_SIGN = "1.d730388340c30660"
_HTTP_REL_OVERRIDE: Dict[str, str] = {}

def _rel_candidates(release_v: str, host: str = "default") -> List[str]:
    rv = str(release_v or "OB56").strip() or "OB56"
    if rv == "OB55":
        rv = "OB56"
    return [rv]

_REG_LOCK = threading.Lock()
_LAST_REG_AT = 0.0
_REG_MIN_GAP = 3.5
_REG_COOLDOWN_UNTIL = 0.0


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def encode_varint(n: int) -> bytes:
    if n < 0:
        return b""
    res = bytearray()
    while True:
        towrite = n & 0x7F
        n >>= 7
        if n:
            res.append(towrite | 0x80)
        else:
            res.append(towrite)
            break
    return bytes(res)


def decode_varint(data: bytes, offset: int) -> Tuple[Optional[int], int]:
    result = 0
    shift = 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, offset
        shift += 7
        if shift > 64:
            return None, offset
    return None, offset


def decode_protobuf_dict(data: bytes) -> dict:
    result: Dict[str, Any] = {}
    offset = 0
    while offset < len(data):
        tag, offset = decode_varint(data, offset)
        if tag is None:
            break
        wire_type = tag & 0x07
        field_num = str(tag >> 3)
        if wire_type == 0:
            val, offset = decode_varint(data, offset)
            result[field_num] = {"type": "int", "data": val}
        elif wire_type == 2:
            length, offset = decode_varint(data, offset)
            if length is None or offset + length > len(data):
                break
            val_bytes = data[offset:offset + length]
            offset += length
            try:
                result[field_num] = {"type": "str", "data": val_bytes.decode("utf-8")}
            except Exception:
                result[field_num] = {"type": "bytes", "data": val_bytes}
        elif wire_type == 1:
            if offset + 8 > len(data):
                break
            offset += 8
        elif wire_type == 5:
            if offset + 4 > len(data):
                break
            offset += 4
        else:
            break
    return result


def create_proto(fields: Dict[Any, Any]) -> bytes:
    buf = bytearray()
    for fn in sorted(int(k) for k in fields.keys()):
        value = fields[fn] if fn in fields else fields.get(str(fn))
        if value is None:
            continue
        if isinstance(value, bool):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(int(value)))
        elif isinstance(value, int):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(value))
        elif isinstance(value, str):
            enc = value.encode("utf-8")
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(enc)))
            buf.extend(enc)
        elif isinstance(value, (bytes, bytearray)):
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(value)))
            buf.extend(value)
        elif isinstance(value, dict):
            sub = create_proto(value)
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(sub)))
            buf.extend(sub)
    return bytes(buf)

_FIELD_102_BYTES = bytes.fromhex("4a521717585a5f0848530e170e58110d173a5d0508545c730914076a1507525b436b5a0162")
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")
_FILE_LOCK = threading.Lock()


def _save_device_entry(uid_key: str, device_id: str, client_ip: str, dev_tuple: Optional[Tuple[str, str, str, str]] = None) -> None:
    model, sys_sw, gpu_r, gpu_v = dev_tuple or random.choice(DEVICES)
    brand = model.split()[0] if model else "Xiaomi"
    with _FILE_LOCK:
        try:
            devs = {}
            if os.path.exists(DEVICES_FILE):
                with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    if isinstance(d, dict):
                        devs = d
            devs[str(uid_key)] = {
                "unique_device_id": device_id,
                "client_ip": client_ip,
                "brand": brand,
                "model": model,
                "gpu_renderer": gpu_r,
                "gpu_version": gpu_v,
                "system_software": sys_sw,
            }
            tmp = DEVICES_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(devs, f, indent=2)
            os.replace(tmp, DEVICES_FILE)
        except Exception:
            pass


def generate_random_name(prefix: str = "JXE") -> str:
    clean_pfx = (prefix or "JXE").strip().rstrip("_")
    chars = string.ascii_uppercase + string.digits
    suffix = "".join(random.choices(chars, k=5))
    return f"{clean_pfx}_{suffix}"


def generate_password() -> str:
    return hashlib.sha256((str(uuid.uuid4()) + str(time.time())).encode()).hexdigest().upper()


def fetch_version_config(region: str = "BD", session: Optional[requests.Session] = None) -> Tuple[str, str, str, str, str]:
    reg = region.upper()
    if reg in _VERSION_CONFIG_CACHE:
        return _VERSION_CONFIG_CACHE[reg]

    app_version = "1.135.1"
    s = session or requests.Session()
    _ps_pkg = "com.garena.game.ffi" if reg == "IND" else "com.dts.freefireth"
    try:
        ps = s.get(f"https://play.google.com/store/apps/details?id={_ps_pkg}&hl=en&gl=US",
                   headers={"User-Agent": "Mozilla/5.0"}, timeout=3, verify=False)
        if ps.status_code == 200:
            matches = re.findall(r'\[\[\["(\d+\.\d+\.\d+)"\]\]', ps.text)
            if matches:
                best = max(matches, key=lambda v: tuple(int(x) for x in v.split(".")))
                if tuple(int(x) for x in best.split(".")) >= (1, 135, 1):
                    app_version = best
    except Exception:
        pass
    lang = Config.REGION_LANG.get(reg, "en")
    url = (
        f"https://version.ggwhitehawk.com/live/ver.php?version={app_version}"
        f"&lang={lang}&device=android&channel=android&appstore=googleplay"
        f"&region={reg}&whitelist_version=1.3.0&whitelist_sp_version=1.0.0"
    )
    res = ("OB56", "1.135.3", "https://loginbp.ppmainecoonghj.com/", "https://ffmconnect.ppmainecoonghj.com", app_version)
    try:
        r = s.get(url, timeout=5, verify=False)
        if r.status_code == 200:
            j = r.json()
            server_url = j.get("server_url") or "https://loginbp.ppmainecoonghj.com/"
            remote_version = j.get("remote_version") or "1.135.3"
            latest_release = j.get("latest_release_version") or "OB56"
            gops = [u.strip() for u in j.get("gop_url", "").split(";") if u.strip()]
            gop_1 = gops[0] if gops else "https://ffmconnect.ppmainecoonghj.com"
            if j.get("vercfg_sign") and reg not in _VERCFG_SIGN_CACHE:
                _VERCFG_SIGN_CACHE[reg] = str(j["vercfg_sign"])
            res = (latest_release, remote_version, server_url, gop_1, app_version)
    except Exception:
        pass

    _VERSION_CONFIG_CACHE[reg] = res
    return res


_REAL_CLIENT_PROFILE = {
    8:  "Android OS 14 / API-34 (UP1A.231005.007/E135FXXSEEZE2)",
    9:  "Handheld",
    10: "airtel",
    12: 1672,
    13: 750,
    14: "338",
    15: "ARMv7 VFPv3 NEON | 2002 | 8",
    16: 3702,
    17: "Mali-G52",
    18: "OpenGL ES 3.2 v1.r38p1-01bet0-mbs2v41_0.6d20ec041e51b2f2d25dfc265586ebe8",
    24: "Handheld",
    25: "samsung SM-E135F",
    41: "airtel",
    57: "7428b253defc164018c604a1ebbfebdf",
    60: 52037,
    61: 5355,
    62: 3723,
    63: 3,
    64: 5483,
    65: 52037,
    66: 5483,
    67: 52037,
    74: "/data/app/com.dts.freefireth-luEmAzOfnaLrcevaINXDzw==/lib/arm64",
    77: "2005116b63d621a3d42d55a46afff998|/data/app/com.dts.freefireth-luEmAzOfnaLrcevaINXDzw==/base.apk",
    94: "KqsHT3Yeqo3RLRl8efNiL3aL/1SHwlSrtK0DwNAqdkNBQz70TeVy+icaIwuR3UK4b65Uf3IG5xBFEv0uu+jQZI+rOYCmNCsXjJT4QcZaYgoaaUGG",
    96: '{"cur_rate":null,"support_etc2":false}',
    104: 53792,
    105: 1,
    106: "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685",
    107: DEFAULT_VERCFG_SIGN,
    108: FIELD_22,
}


def build_login_and_data_payloads(
    access_token: str, open_id: str, platform: Any, game_version: str,
    lang_code: str = "en", region: str = "BD", client_ip: Optional[str] = None,
    device_id: Optional[str] = None, device_profile: Optional[Dict[str, Any]] = None,
    client_version_code: Optional[str] = None,
) -> Tuple[bytes, bytes]:
    device_id = device_id or f"Google|{uuid.uuid4()}"
    plat_str = str(platform)
    plat_int = int(platform) if str(platform).isdigit() else 4
    now_str_val = datetime.now(timezone.utc).strftime
