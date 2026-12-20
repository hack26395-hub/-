import io
import json
from typing import List

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from config import SETTINGS
from file_inspector import build_report, build_squads_summary, parse_accounts_bytes
from storage import StateStore
from worker import SquadOrchestrator


def is_authorized(update: Update) -> bool:
    chat = update.effective_chat
    return chat is not None and chat.id in SETTINGS.allowed_chat_ids


async def send_chunked(update: Update, lines: List[str], header: str = "") -> None:
    if not lines:
        return
    buf = f"{header}\n" if header else ""
    for line in lines:
        if len(buf) + len(line) + 1 > SETTINGS.max_message_chars:
            await update.message.reply_text(buf.rstrip())
            buf = ""
        buf += line + "\n"
    if buf.strip():
        await update.message.reply_text(buf.rstrip())


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    await update.message.reply_text(
        "أهلاً! أرسل ملف الحسابات (JSON / CSV / TXT) لعرض التقرير الكامل وعدد الماتشات.\n"
        "الأوامر:\n"
        "• /watch — بدء المراقبة مع Jitter\n"
        "• /stop — إيقاف المراقبة\n"
        "• /report — تقرير الحسابات والماتشات\n"
        "• /squads — توزيع السكوادات (4×4)\n"
        "• /export — تصدير ملف JSON بالتتبع الحالي\n"
        "• /reset — تصفير سجل التتبع"
    )


async def cmd_watch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    context.bot_data["notify_chat_id"] = update.effective_chat.id
    orch: SquadOrchestrator = context.bot_data["orch"]
    await orch.start()
    await update.message.reply_text("✅ تم تشغيل المراقبة مع تأخير عشوائي.")


async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    orch: SquadOrchestrator = context.bot_data["orch"]
    await orch.stop()
    await update.message.reply_text("🛑 تم إيقاف المراقبة.")


async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    store: StateStore = context.bot_data["store"]
    accounts = store.load_accounts()
    state = store.load_state()
    summary, lines = build_report(accounts, state, SETTINGS.target_level, SETTINGS.squad_size)
    await update.message.reply_text(summary)
    await send_chunked(update, lines[:120], header="📋 تفاصيل الحسابات:")


async def cmd_squads(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    store: StateStore = context.bot_data["store"]
    accounts = store.load_accounts()
    state = store.load_state()
    chunks = build_squads_summary(accounts, state, SETTINGS.squad_size)
    if not chunks:
        await update.message.reply_text("لا توجد حسابات محمّلة بعد.")
        return
    await send_chunked(update, chunks, header="👥 السكوادات:")


async def cmd_export(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    store: StateStore = context.bot_data["store"]
    payload = {
        "accounts": store.load_accounts(),
        "state": store.load_state(),
    }
    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    bio_file = io.BytesIO(raw)
    bio_file.name = "squad_export.json"
    await update.message.reply_document(document=bio_file, caption="📦 تصدير الحسابات وحالة التتبع.")


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    store: StateStore = context.bot_data["store"]
    store.reset_tracking()
    await update.message.reply_text("♻️ تم تصفير سجل التتبع والإشعارات.")


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    doc = update.message.document
    if not doc:
        return

    context.bot_data["notify_chat_id"] = update.effective_chat.id
    tg_file = await doc.get_file()
    raw = bytes(await tg_file.download_as_bytearray())

    try:
        accounts = parse_accounts_bytes(doc.file_name or "accounts.json", raw)
    except Exception as exc:
        await update.message.reply_text(f"❌ تعذّر قراءة الملف: {exc}")
        return

    if not accounts:
        await update.message.reply_text("⚠️ الملف فارغ أو لا يحتوي على حسابات صالحة.")
        return

    store: StateStore = context.bot_data["store"]
    store.save_accounts(accounts)

    state = store.load_state()
    for acc in accounts:
        uid = str(acc["uid"])
        state["levels"][uid] = int(acc.get("level", 1))
        state["matches_done"][uid] = int(acc.get("matches", 0))
        state["status_map"][uid] = str(acc.get("status", "ready"))
    store.save_state(state)

    summary, lines = build_report(accounts, state, SETTINGS.target_level, SETTINGS.squad_size)
    await update.message.reply_text(summary)
    await send_chunked(update, lines[:120], header="📋 تفاصيل الحسابات:")


def main() -> None:
    if not SETTINGS.bot_token:
        raise RuntimeError("TG_BOT_TOKEN غير موجود.")

    store = StateStore(SETTINGS.accounts_file, SETTINGS.state_file)
    app = Application.builder().token(SETTINGS.bot_token).build()

    async def notify(text: str) -> None:
        chat_id = app.bot_data.get("notify_chat_id") or SETTINGS.default_notify_chat_id
        if chat_id:
            await app.bot.send_message(chat_id=chat_id, text=text[:4096])

    orch = SquadOrchestrator(store=store, notify=notify)
    app.bot_data["store"] = store
    app.bot_data["orch"] = orch

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("watch", cmd_watch))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(CommandHandler("squads", cmd_squads))
    app.add_handler(CommandHandler("export", cmd_export))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
    
