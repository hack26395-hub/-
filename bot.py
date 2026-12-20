from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from config import SETTINGS
from file_inspector import build_report, parse_accounts_bytes
from storage import StateStore
from worker import SquadOrchestrator


def is_authorized(update: Update) -> bool:
    if SETTINGS.allowed_chat_id == 0:
        return True
    chat = update.effective_chat
    return chat is not None and chat.id == SETTINGS.allowed_chat_id


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    await update.message.reply_text(
        "أهلاً! أرسل ملف الحسابات (JSON / CSV / TXT) لأعرض لك التقرير الكامل وعدد الماتشات.\n"
        "الأوامر: /watch لتشغيل المراقبة، /report للتقرير، /stop للإيقاف."
    )


async def cmd_watch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    context.bot_data["notify_chat_id"] = update.effective_chat.id
    orch: SquadOrchestrator = context.bot_data["orch"]
    await orch.start()
    await update.message.reply_text("تم تشغيل المراقبة مع تأخير عشوائي (Jitter).")


async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    orch: SquadOrchestrator = context.bot_data["orch"]
    await orch.stop()
    await update.message.reply_text("تم إيقاف المراقبة.")


async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return
    store: StateStore = context.bot_data["store"]
    accounts = store.load_accounts()
    state = store.load_state()
    summary, lines = build_report(accounts, state, SETTINGS.target_level)
    await update.message.reply_text(summary)
    if lines:
        chunk = "\n".join(lines[:40])
        await update.message.reply_text(chunk)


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
        await update.message.reply_text(f"تعذّر قراءة الملف: {exc}")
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

    summary, lines = build_report(accounts, state, SETTINGS.target_level)
    await update.message.reply_text(summary)
    if lines:
        for i in range(0, min(len(lines), 120), 40):
            await update.message.reply_text("\n".join(lines[i : i + 40]))


def main() -> None:
    if not SETTINGS.bot_token:
        raise RuntimeError("TG_BOT_TOKEN غير موجود.")

    store = StateStore(SETTINGS.accounts_file, SETTINGS.state_file)
    app = Application.builder().token(SETTINGS.bot_token).build()

    async def notify(text: str) -> None:
        chat_id = context_chat_id = app.bot_data.get("notify_chat_id") or SETTINGS.allowed_chat_id
        if chat_id:
            await app.bot.send_message(chat_id=chat_id, text=text)

    orch = SquadOrchestrator(store=store, notify=notify)
    app.bot_data["store"] = store
    app.bot_data["orch"] = orch

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("watch", cmd_watch))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
    
