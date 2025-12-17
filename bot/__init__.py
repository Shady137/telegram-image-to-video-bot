import os
import time
from pathlib import Path
import requests

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ContextTypes, filters
)

# --- Cargar .env simple (sin librerías extra) ---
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

# --- Comandos ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hola!\n"
        "Usa /video para generar un video desde una imagen.\n\n"
        "Flujo:\n"
        "1) /video\n"
        "2) me envías una foto\n"
        "3) te regreso un mp4"
    )

async def video_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting_photo"] = True
    await update.message.reply_text("📷 Envíame la imagen (foto) que quieres convertir a video.")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("waiting_photo"):
        await update.message.reply_text("Primero escribe /video 🙂")
        return

    context.user_data["waiting_photo"] = False

    # 1) Descargar foto de Telegram a storage/inputs
    photo = update.message.photo[-1]  # la más grande
    tg_file = await context.bot.get_file(photo.file_id)

    user_id = update.effective_user.id
    img_path = INPUT_DIR / f"{user_id}_{int(time.time())}.jpg"
    await tg_file.download_to_drive(str(img_path))

    await update.message.reply_text("✅ Imagen recibida. Creando job...")

    # 2) Crear job en tu API
    resp = requests.post(f"{API_BASE_URL}/jobs", json={
        "user_id": user_id,
        "image_path": str(img_path).replace("\\", "/"),
        "prompt": ""
    }).json()

    job_id = resp.get("job_id")
    if not job_id:
        await update.message.reply_text(f"❌ No se pudo crear el job. Respuesta: {resp}")
        return

    await update.message.reply_text(f"🎬 Generando video…\nID: `{job_id}`", parse_mode="Markdown")

    # 3) Esperar a que el worker lo termine (polling simple)
    #    Ajusta el tiempo si quieres más/menos espera.
    for _ in range(120):  # 120 intentos
        job = requests.get(f"{API_BASE_URL}/jobs/{job_id}").json()
        status = job.get("status")

        if status == "done":
            video_path = job.get("result_video_path")
            if not video_path or not Path(video_path).exists():
                await update.message.reply_text("❌ El job terminó pero no encontré el archivo de video.")
                return

            await update.message.reply_text("✅ Listo! Enviando video…")

            # 4) Enviar MP4
            with open(video_path, "rb") as f:
                await update.message.reply_video(video=f)

            return

        if status == "failed":
            await update.message.reply_text(f"❌ Falló: {job.get('error')}")
            return

        time.sleep(2)

    await update.message.reply_text(
        "⏳ Sigue procesando.\n"
        f"Puedes revisar estado con: /status {job_id}"
    )

async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Uso: /status <job_id>")
        return

    job_id = context.args[0]
    job = requests.get(f"{API_BASE_URL}/jobs/{job_id}").json()
    await update.message.reply_text(str(job))

def main():
    if not TOKEN:
        raise RuntimeError("No encontré TELEGRAM_BOT_TOKEN en .env")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("video", video_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    print("🤖 Bot corriendo...")
    app.run_polling()

if __name__ == "__main__":
    main()
