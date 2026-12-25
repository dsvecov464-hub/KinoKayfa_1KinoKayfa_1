import os
import json
import yt_dlp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes, PreCheckoutQueryHandler

TOKEN = os.getenv("BOT_TOKEN")

# --- ТВОИ ДАННЫЕ УЖЕ ВСТАВЛЕНЫ ---
KASPI_NUMBER = "+7705-779-79-25"
KASPI_NAME = "МАРИНА П."
ADMIN_ID = 7577402164
# ----------------------------------

PREMIUM_FILE = "premium.json"

def load_premium():
    if os.path.exists(PREMIUM_FILE):
        with open(PREMIUM_FILE, "r") as f:
            return json.load(f)
    return []

def save_premium(data):
    with open(PREMIUM_FILE, "w") as f:
        json.dump(data, f)

def is_premium(user_id):
    return str(user_id) in load_premium()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("💎 Купить безлимит", callback_data="buy_premium")],
        [InlineKeyboardButton("🎬 Скачать видео", callback_data="how_download")]
    ]
    await update.message.reply_text(
        "Привет! Я КиноКайфа 🎬\n\nКидай ссылку с TikTok / Instagram / YouTube — я скачаю видео\n\nБесплатно — 3 видео в день.\nБезлимит — навсегда!",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "how_download":
        await query.message.reply_text("Просто кинь ссылку на видео сюда 👇")
        return

    if data == "buy_premium":
        if is_premium(user_id):
            await query.message.reply_text("У тебя уже есть безлимит! 💎 Качай сколько хочешь!")
            return
        keyboard = [
            [InlineKeyboardButton("🇰🇿 Казахстан — 300 ₸ (Kaspi)", callback_data="buy_kz")],
            [InlineKeyboardButton("🇷🇺 Россия — 60 ₽ (Звёзды)", callback_data="buy_ru")]
        ]
        await query.message.reply_text(
            "💎 БЕЗЛИМИТ — НАВСЕГДА\n\nВыбери страну:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    if data == "buy_kz":
        keyboard = [[InlineKeyboardButton("✅ Я оплатил", callback_data="paid_kaspi")]]
        await query.message.reply_text(
            f"🇰🇿 Казахстан — 300 тенге\n\n"
            f"1. Переведи 300 ₸ на Kaspi:\n"
            f"📱 Номер: {KASPI_NUMBER}\n"
            f"👤 Имя: {KASPI_NAME}\n\n"
            f"2. Нажми кнопку «Я оплатил»\n"
            f"3. Я проверю перевод и включу тебе безлимит в течение 10 минут!",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    if data == "paid_kaspi":
        await query.message.reply_text("Заявка отправлена! ✅ Проверяю оплату, жди 5-10 минут.")
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"💰 Новая оплата Kaspi!\n\nПользователь: @{query.from_user.username} (ID: {user_id})\nСумма: 300 ₸\n\nЧтобы выдать безлимит, напиши:\n/approve {user_id}"
            )
        except Exception:
            pass
        return

    if data == "buy_ru":
        await context.bot.send_invoice(
            chat_id=user_id,
            title="Безлимит КиноКайфа",
            description="Безлимитное скачивание видео навсегда",
            payload=f"premium_{user_id}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice("Безлимит", 25)],
        )
        return

async def precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.pre_checkout_query.answer(ok=True)

async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    premium = load_premium()
    if str(user_id) not in premium:
        premium.append(str(user_id))
        save_premium(premium)
    await update.message.reply_text("Оплата прошла! 🎉\n\nУ тебя теперь БЕЗЛИМИТ навсегда! 💎\nКачай сколько хочешь!")

async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ADMIN_ID:
        return
    if not context.args:
        await update.message.reply_text("Напиши: /approve ID")
        return
    target_id = context.args[0]
    premium = load_premium()
    if target_id not in premium:
        premium.append(target_id)
        save_premium(premium)
    await update.message.reply_text(f"Безлимит выдан для {target_id} ✅")
    try:
        await context.bot.send_message(chat_id=int(target_id), text="Готово! 💎 Тебе включён БЕЗЛИМИТ навсегда! Качай сколько хочешь!")
    except Exception:
        pass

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
    except Exception:
        pass
    sent = False
    for f in os.listdir('.'):
        if f.startswith('video.'):
            with open(f, 'rb') as video_file:
                await update.message.reply_video(video=video_file)
            os.remove(f)
            sent = True
            break
    if not sent:
        await update.message.reply_text("Не получилось скачать 😔 Попробуй другую ссылку")

app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("approve", approve))
app.add_handler(CallbackQueryHandler(button_handler))
app.add_handler(PreCheckoutQueryHandler(precheckout))
app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download))
app.run_polling()
