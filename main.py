import os
import yt_dlp
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Кидай ссылку с TikTok / Instagram / YouTube — я скачаю видео 🎬")

async def download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if "http" not in url:
        await update.message.reply_text("Это не ссылка, кинь ссылку на видео")
        return
    await update.message.reply_text("Скачиваю... ⏳")
    ydl_opts = {'format': 'mp4', 'outtmpl': 'video.%(ext)s', 'quiet': True, 'extractor_args': {'youtube': {'player_client': ['android', 'ios']}}, 'noplaylist': True}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        for f in os.listdir('.'):
            if f.startswith('video.'):
                await update.message.reply_video(video=open(f, 'rb'))
                os.remove(f)
                break
    except Exception as e:
        await update.message.reply_text("Не получилось скачать 😔 Попробуй другую ссылку")

app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download))
app.run_polling()
