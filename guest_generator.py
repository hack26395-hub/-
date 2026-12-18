# KAIS · Telegram Bot for Guest Account Generation (Anti-Detection Edition)
import os, io, json, logging, asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

from guest_generator import AccountGenerator

# ============ BOT CONFIG ============
BOT_TOKEN = os.getenv("BOT_TOKEN", "9032348126:AAGedKngSVzWKAE4qpHJHy295CYsddeAOBg")
OWNER = "@kais"
# ====================================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
user_state = {}


def kb_regions():
    regions = ["ME", "BD", "IND", "ID", "PK", "SG", "BR", "US"]
    rows = [regions[i:i+3] for i in range(0, len(regions), 3)]
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(r, callback_data=f"rg:{r}") for r in row]
        for row in rows
    ])


def kb_count(region):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("5", callback_data=f"ct:{region}:5"),
         InlineKeyboardButton("10", callback_data=f"ct:{region}:10"),
         InlineKeyboardButton("20", callback_data=f"ct:{region}:20")],
        [InlineKeyboardButton("50", callback_data=f"ct:{region}:50"),
         InlineKeyboardButton("100", callback_data=f"ct:{region}:100")],
        [InlineKeyboardButton("✏️ عدد مخصص", callback_data=f"ct:{region}:custom")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"🔥 *KAIS Guest Generator*\n"
        f"👨‍💻 Developer: {OWNER}\n\n"
        f"🛡️ *Anti-Detection Edition*\n"
        f"- أجهزة متنوعة (28 جهاز)\n"
        f"- IPs متعددة\n"
        f"- تأخير ذكي بين الحسابات\n\n"
        f"اختر السيرفر:",
        reply_markup=kb_regions(),
        parse_mode=ParseMode.MARKDOWN
    )


async def cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    uid = q.from_user.id

    if data.startswith("rg:"):
        region = data.split(":")[1]
        user_state[uid] = {"region": region}
        await q.edit_message_text(
            f"✅ السيرفر: *{region}*\n\n"
            f"⚠️ كل حساب يأخذ 8-25 ثانية (Anti-Detection)\n\n"
            f"اختر العدد:",
            reply_markup=kb_count(region),
            parse_mode=ParseMode.MARKDOWN
        )
    elif data.startswith("ct:"):
        parts = data.split(":")
        region, count = parts[1], parts[2]
        if count == "custom":
            user_state[uid] = {"region": region, "awaiting": True}
            await q.edit_message_text("✏️ أرسل العدد المطلوب (بين 1 و 100):")
            return
        await run_generation(q.message, region, int(count))


async def run_generation(message, region, count):
    if count > 100:
        await message.reply_text("❌ الحد الأقصى 100 حساب في المرة الواحدة.")
        return

    await message.reply_text(
        f"🚀 بدء توليد *{count}* حساب على *{region}*\n"
        f"🛡️ الحماية مفعّلة (28 جهاز + تأخير ذكي)\n"
        f"⏳ الوقت المتوقع: {count * 15 // 60} دقيقة تقريباً",
        parse_mode=ParseMode.MARKDOWN
    )

    progress = await message.reply_text(f"⏳ 0/{count}")
    accounts = []
    last_update = 0

    for i in range(count):
        try:
            acc = AccountGenerator.create_one(
                region=region,
                prefix="KAIS",
                active_mode=False,   # ← Non-Active لتقليل كشف Garena
            )
            if acc:
                accounts.append(acc)
        except Exception as e:
            logger.warning(f"gen error: {e}")

        if (i + 1) - last_update >= 3:
            last_update = i + 1
            try:
                await progress.edit_text(
                    f"⏳ التقدم: {len(accounts)}/{count}\n"
                    f"🛡️ الحماية مفعّلة"
                )
            except Exception:
                pass

        if i < count - 1:
            await asyncio.sleep(10)  # anti-detection delay

    if not accounts:
        await progress.edit_text("❌ فشل التوليد. جرب مرة أخرى.")
        return

    # ملف الحسابات (UID:Password)
    acc_lines = "\n".join(f"{a['uid']}:{a['password']}" for a in accounts)
    f1 = io.BytesIO(acc_lines.encode())
    f1.name = f"account_{region.lower()}.txt"
    await message.reply_document(
        document=f1,
        caption=f"✅ *{len(accounts)}* حساب على *{region}*\n"
                f"📝 الصيغة: `UID:Password`",
        parse_mode=ParseMode.MARKDOWN
    )

    # ملف JWT كامل
    jwt_data = [
        {
            "uid": a["uid"],
            "password": a["password"],
            "account_id": a.get("account_id"),
            "jwt_token": a.get("jwt_token"),
            "server_url": a.get("server_url"),
            "region": a.get("region"),
            "aes_ak": a.get("aes_ak"),
            "iv_i": a.get("iv_i"),
            "server_time": a.get("server_time"),
            "functional_addrs": a.get("functional_addrs"),
            "informational_addrs": a.get("informational_addrs"),
            "client_version": a.get("client_version"),
            "client_version_code": a.get("client_version_code"),
            "release_version": a.get("release_version"),
        }
        for a in accounts
    ]
    f2 = io.BytesIO(json.dumps(jwt_data, indent=2, ensure_ascii=False).encode())
    f2.name = f"tokens_{region.lower()}.json"
    await message.reply_document(
        document=f2,
        caption=f"🔑 *{len(accounts)}* توكن JWT على *{region}*\n"
                f"💡 استخدمه في بوت الإرسال",
        parse_mode=ParseMode.MARKDOWN
    )

    await progress.edit_text(
        f"✅ انتهى! {len(accounts)}/{count} حساب\n"
        f"🛡️ Anti-Detection: مفعّل"
    )


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    st = user_state.get(uid, {})
    if st.get("awaiting"):
        txt = update.message.text.strip()
        if txt.isdigit() and 1 <= int(txt) <= 100:
            st["awaiting"] = False
            await run_generation(update.message, st["region"], int(txt))
        else:
            await update.message.reply_text("❌ أرسل رقماً بين 1 و 100")


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    print("🤖 Bot started...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
