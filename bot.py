import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import tempfile
import threading
import time
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

import main_2 as core

BOT_TOKEN = os.getenv(
    "BOT_TOKEN",
    "9032348126:AAGedKngSVzWKAE4qpHJHy295CYsddeAOBg",
)

REGIONS = sorted(r for r in core.settings.REGION_LANG if r != "BR") + ["GHOST"]
JOB_LOCK = asyncio.Lock()


def start_health_server() -> None:
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        def log_message(self, format: str, *args) -> None:
            return

    port = int(os.getenv("PORT", "10000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
    threading.Thread(target=server.serve_forever, daemon=True, name="health-http").start()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    msg = (
        "أهلًا بك في بوت توليد الحسابات.\n\n"
        "الأوامر المتاحة:\n"
        "• /regions — عرض المناطق المتاحة\n"
        "• /gen <REGION> <COUNT> [NAME_PREFIX] [PASS_PREFIX]\n"
        "  مثال: /gen ME 5 RIS RIS\n"
        "• /status — حالة التهيئة الحالية"
    )
    await update.message.reply_text(msg)


async def regions_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text("المناطق المتاحة:\n" + ", ".join(REGIONS))


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    ready = bool(core.REMOTE_VERSION and core.RELEASE_VERSION)
    await update.message.reply_text(
        f"الحالة: {'جاهز' if ready else 'غير مهيأ'}\n"
        f"Version: {core.CLIENT_VERSION}\n"
        f"Release: {core.RELEASE_VERSION}"
    )


async def gen_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    args = context.args or []
    if len(args) < 2:
        await update.message.reply_text("الاستخدام الصحيح:\n/gen ME 5 RIS RIS")
        return

    region_raw = args[0].upper()
    if region_raw not in REGIONS:
        await update.message.reply_text(
            f"منطقة غير صحيحة. المتاح: {', '.join(REGIONS)}"
        )
        return

    try:
        count = int(args[1])
        if not (1 <= count <= 50):
            await update.message.reply_text("العدد يجب أن يكون بين 1 و 50.")
            return
    except ValueError:
        await update.message.reply_text("العدد يجب أن يكون رقمًا صحيحًا.")
        return

    name_prefix = args[2] if len(args) >= 3 else core.DEFAULT_NAME_PREFIX
    pass_prefix = args[3] if len(args) >= 4 else core.DEFAULT_PASS_PREFIX

    is_ghost = region_raw == "GHOST"
    region = "BR" if is_ghost else region_raw

    if JOB_LOCK.locked():
        await update.message.reply_text("يوجد طلب توليد قيد التنفيذ حاليًا، انتظر قليلًا.")
        return

    async with JOB_LOCK:
        status_msg = await update.message.reply_text(
            f"بدأ التوليد...\nالمنطقة: {region_raw} | العدد: {count}"
        )

        core.settings.EXIT_FLAG = False
        core.settings.ACTIVATE_ON_RUN = True
        core.set_proxy_mode(False)

        if not core.ensure_login_config():
            await status_msg.edit_text("فشل جلب إعدادات النسخة (AutoUpdate).")
            return

        core.start_save_writer()
        start_ts = time.time()
        generated: list[dict] = []
        rare_count = 0
        attempts = 0
        max_attempts = count * 6
        sem = asyncio.Semaphore(5)

        async def _one(idx: int) -> None:
            nonlocal rare_count
            async with sem:
                if core.settings.EXIT_FLAG or len(generated) >= count:
                    return
                acc = await core.create_account(
                    region, name_prefix, pass_prefix, is_ghost=is_ghost
                )
                if not acc:
                    return
                acc["thread_id"] = idx
                is_rare, rtype, reason, score = core.check_account_rarity(acc)
                if is_rare:
                    rare_count += 1
                    core.save_rare_account(
                        acc,
                        rtype or "RARE_ACCOUNT",
                        reason or "",
                        score,
                        is_ghost=is_ghost,
                    )
                label = "GHOST" if is_ghost else region
                core.save_normal_account(acc, label, is_ghost=is_ghost)
                if acc.get("jwt_token"):
                    core.save_jwt_token(acc, acc["jwt_token"], label, is_ghost=is_ghost)
                generated.append(
                    {
                        "uid": acc.get("uid"),
                        "account_id": acc.get("account_id"),
                        "name": acc.get("name"),
                        "password": acc.get("password"),
                        "region": acc.get("region"),
                        "activated": acc.get("activated", False),
                        "rare": is_rare,
                    }
                )

        while len(generated) < count and attempts < max_attempts:
            batch_size = min(5, count - len(generated))
            tasks = [
                asyncio.create_task(_one(attempts + i + 1))
                for i in range(batch_size)
            ]
            attempts += batch_size
            await asyncio.gather(*tasks, return_exceptions=True)

        core.flush_saves()
        elapsed = time.time() - start_ts

        summary = (
            "اكتمل التوليد.\n"
            f"• الناجح: {len(generated)}/{count}\n"
            f"• النادرة: {rare_count}\n"
            f"• الوقت: {elapsed:.1f}s"
        )
        await status_msg.edit_text(summary)

        if generated:
            with tempfile.NamedTemporaryFile(
                mode="w",
                suffix=".json",
                prefix=f"accounts_{region_raw}_",
                delete=False,
                encoding="utf-8",
            ) as tmp:
                json.dump(generated, tmp, ensure_ascii=False, indent=2)
                tmp_path = tmp.name

            try:
                with open(tmp_path, "rb") as f:
                    await update.message.reply_document(
                        document=f,
                        filename=os.path.basename(tmp_path),
                        caption=f"حسابات {region_raw} ({len(generated)})",
                    )
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)


def main() -> None:
    start_health_server()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("regions", regions_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CommandHandler("gen", gen_cmd))
    app.run_polling()


if __name__ == "__main__":
    main()
    
