import os
import json
import glob
import asyncio
import yt_dlp
from datetime import date
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes, PreCheckoutQueryHandler

TOKEN = os.getenv("BOT_TOKEN")

KASPI_NAME = "МАРИНА П."
ADMIN_ID = 7577402164
ADMIN_NICK = "@KinoKayfa_1"
FREE_LIMIT = 10

PREMIUM_FILE = "premium.json"
USAGE_FILE = "usage.json"

# --- ОЧЕРЕДЬ: качаем только 1 видео за раз, остальные ждут ---
download_queue = asyncio.Queue()
semaphore = asyncio.Semaphore(1)

async def download_worker():
    while True:
        update, context, url, is_premium = await download_queue.get()
        try:
            async with semaphore:
                await do_download(update, context, url, is_premium)
        except Exception as e:
            print(f"Ошибка в worker: {e}")
            try:
                await update.message.reply_text("Не получилось скачать 😔 Попробуй другую ссылку")
            except Exception:
                pass
        finally:
            download_queue.task_done()

async def post_init(app):
    asyncio.create_task(download_worker())

# --- АВТО-ОЧИСТКА: удаляет забытые видео ---
def clean_old_videos():
    try:
        for f in glob.glob("video.*"):
            try:
                os.remove(f)
            except Exception:
                pass
    except Exception:
        pass

clean_old_videos()

def load_json(path):
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return {}

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f)

def get_premium_list():
    data = load_json(PREMIUM_FILE)
    if isinstance(data, list):
        return data
    return data.get("users", [])

def add_premium(user_id):
    lst = get_premium_list()
    if str(user_id) not in lst:
        lst.append(str(user_id))
        save_json(PREMIUM_FILE, lst)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("💎 Купить безлимит", callback_data="buy_premium")],
        [InlineKeyboardButton("🎬 Скачать видео", callback_data="how_download")]
    ]
    await update.message.reply_text(
        "Привет! Я КиноКайфа 🎬\n\nКидай ссылку с TikTok / Instagram / YouTube — я скачаю видео\n\n🎁 Бесплатно — 10 видео в день!\nПотом — безлимит навсегда 💎",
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
        if str(user_id) in get_premium_list():
            await query.message.reply_text("У тебя уже есть безлимит! 💎 Качай сколько хочешь!")
            return
        keyboard = [
            [InlineKeyboardButton("🇰🇿 Казахстан — 300 ₸ (Kaspi)", callback_data="buy_kz")],
            [InlineKeyboardButton("🇷🇺 Россия — 60 ₽ (Звёзды)", callback_data="buy_ru")]
        ]
        await query.message.reply_text("💎 БЕЗЛИМИТ — НАВСЕГДА\n\nВыбери страну:", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    if data == "buy_kz":
        keyboard = [[InlineKeyboardButton("📩 Написать админу", url=f"https://t.me/{ADMIN_NICK.replace('@','')}")]]
        await query.message.reply_text(
            f"🇰🇿 Казахстан — 300 тенге\n\n"
            f"1. Нажми «Написать админу»\n"
            f"2. Напиши «Хочу безлимит»\n"
            f"3. Админ скинет тебе реквизиты Kaspi\n"
            f"4. Оплатишь и скинешь чек туда же\n\n"
            f"Админ: {ADMIN_NICK}",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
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
    add_premium(user_id)
    await update.message.reply_text("Оплата прошла! 🎉\n\nУ тебя теперь БЕЗЛИМИТ навсегда! 💎\nКачай сколько хочешь!")

async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ADMIN_ID:
        return
    if not context.args:
        await update.message.reply_text("Напиши: /approve ID")
        return
    target_id = context.args[0]
    add_premium(target_id)
    await update.message.reply_text(f"Безлимит выдан для {target_id} ✅")
    try:
        await context.bot.send_message(chat_id=int(target_id), text="Готово! 💎 Тебе включён БЕЗЛИМИТ навсегда! Качай сколько хочешь!")
    except Exception:
        pass

# --- ЭТО ТО, ЧТО РЕАЛЬНО КАЧАЕТ, вызывается из очереди ---
async def do_download(update: Update, context: ContextTypes.DEFAULT_TYPE, url: str, is_premium: bool):
    if is_premium:
        await update.message.reply_text("Скачиваю... ⏳ 💎")
    # чистим мусор перед каждой загрузкой
    clean_old_videos()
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

# --- СЮДА ПОПАДАЕТ ССЫЛКА, СТАВИМ В ОЧЕРЕДЬ ---
async def download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.message.from_user.id)
    url = update.message.text.strip()
    if "http" not in url:
        await update.message.reply_text("Это не ссылка, кинь ссылку на видео")
        return
    is_premium = user_id in get_premium_list()
    if not is_premium:
        usage = load_json(USAGE_FILE)
        today = str(date.today())
        user_data = usage.get(user_id, {"date": today, "count": 0})
        if user_data.get("date") != today:
            user_data = {"date": today, "count": 0}
        count = user_data.get("count", 0)
        if count >= FREE_LIMIT:
            keyboard = [[InlineKeyboardButton("💎 Купить безлимит — 300 ₸ / 60 ₽", callback_data="buy_premium")]]
            await update.message.reply_text(
                f"У тебя закончились бесплатные видео на сегодня! 😔\n\nТы уже скачал {FREE_LIMIT} из {FREE_LIMIT} на сегодня.\n\nЗавтра будет опять 10 бесплатных! Или купи безлимит навсегда!",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return
        user_data["count"] = count + 1
        usage[user_id] = user_data
        save_json(USAGE_FILE, usage)
        left = FREE_LIMIT - user_data["count"]
        # Ставим в очередь
        position = download_queue.qsize() + 1
        if position > 1:
            await update.message.reply_text(f"⏳ Ты в очереди №{position}. Жди, качаю видео по порядку...\nОсталось бесплатных сегодня: {left}")
        else:
            await update.message.reply_text(f"Скачиваю... ⏳\nОсталось бесплатных сегодня: {left}")
        await download_queue.put((update, context, url, False))
    else:
        position = download_queue.qsize() + 1
        if position > 1:
            await update.message.reply_text(f"⏳ Ты в очереди №{position}. Жди, качаю видео по порядку... 💎")
        else:
            await update.message.reply_text("Скачиваю... ⏳ 💎")
        await download_queue.put((update, context, url, True))

app = Application.builder().token(TOKEN).post_init(post_init).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("approve", approve))
app.add_handler(CallbackQueryHandler(button_handler))
app.add_handler(PreCheckoutQueryHandler(precheckout))
app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download))
app.run_polling()
