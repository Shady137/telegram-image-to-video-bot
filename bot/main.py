import os
import time
from pathlib import Path

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters


# ====== Config (.env simple) ======
def load_env():
    env_path = Path(".env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ[k.strip()] = v.strip()

load_env()

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")

INPUT_DIR = Path("storage/inputs")
INPUT_DIR.mkdir(parents=True, exist_ok=True)


# ====== Helpers ======
def norm_path(p: Path) -> str:
    # tu API/worker usan strings; en Windows mejor pasar con /
    return str(p).replace("\\", "/")


# ====== Handlers ======
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Listo.\n\n"
        "Comandos:\n"
        "• /video  → te pido una foto y te regreso un mp4\n"
        "• /help   → ayuda"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Uso:\n"
        "1) escribe /video\n"
        "2) envíame una foto (como imagen)\n"
        "3) espero a que el worker termine y te mando el mp4\n\n"
        "Nota: esto es un prototipo (movimiento tipo zoom)."
    )

async def video_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting_photo"] = True
    await update.message.reply_text("📷 Envíame la foto que quieres convertir a video.")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Solo aceptamos foto si antes se hizo /video
    if not context.user_data.get("waiting_photo"):
        await update.message.reply_text("Primero escribe /video 🙂")
        return

    context.user_data["waiting_photo"] = False

    # 1) descargar la foto
    photo = update.message.photo[-1]
    tg_file = await context.bot.get_file(photo.file_id)

    user_id = update.effective_user.id
    img_path = INPUT_DIR / f"{user_id}_{int(time.time())}.jpg"
    await tg_file.download_to_drive(str(img_path))

    await update.message.reply_text("✅ Imagen recibida. Creando job…")

    # 2) crear job en FastAPI
    try:
        create = requests.post(
            f"{API_BASE_URL}/jobs",
            json={
                "user_id": user_id,
                "image_path": norm_path(img_path),
                "prompt": ""
            },
            timeout=10
        )
        create.raise_for_status()
        data = create.json()
    except Exception as e:
        await update.message.reply_text(f"❌ No pude crear el job en la API.\nError: {e}")
        return

    job_id = data.get("job_id")
    if not job_id:
        await update.message.reply_text(f"❌ Respuesta rara de la API: {data}")
        return

    await update.message.reply_text(f"🎬 Generando video…\nID: `{job_id}`", parse_mode="Markdown")

    # 3) polling: esperar a que el worker termine
    #    120 intentos x 2s = 4 minutos máximo
    for _ in range(120):
        try:
            r = requests.get(f"{API_BASE_URL}/jobs/{job_id}", timeout=10)
            r.raise_for_status()
            job = r.json()
        except Exception:
            time.sleep(2)
            continue

        status = job.get("status")

        if status == "done":
            video_path = job.get("result_video_path")
            if not video_path:
                await update.message.reply_text("❌ Terminó pero no vino la ruta del video.")
                return

            vp = Path(video_path)
            if not vp.exists():
                await update.message.reply_text(f"❌ No encontré el mp4 en disco:\n{video_path}")
                return

            await update.message.reply_text("✅ Listo. Enviando video…")

            # 4) enviar mp4
            with open(vp, "rb") as f:
                await update.message.reply_video(video=f)

            return

        if status == "failed":
            await update.message.reply_text(f"❌ Falló el job:\n{job.get('error')}")
            return

        time.sleep(2)

    await update.message.reply_text(
        "⏳ Tardó demasiado y lo dejé de esperar.\n"
        "Si quieres, te puedo agregar /status para consultar el job."
    )


def main():
    if not TOKEN:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN en tu .env")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("video", video_cmd))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    print("🤖 Bot corriendo...")
    app.run_polling()


if __name__ == "__main__":
    main()
