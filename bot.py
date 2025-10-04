# bot.py
import os
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ConversationHandler,
    ContextTypes,
)
from flask import Flask

# Состояния диалога
MODEL, CONDITION, CITY, CONTACT = range(4)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")  # можно не задавать сразу

if not TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is not set. Set it on Render later.")

app = Flask(__name__)
application = Application.builder().token(TOKEN).build()

# --- Хендлеры ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! 💬\nВведите модель техники, которую хотите заказать:")
    return MODEL

async def model(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['model'] = update.message.text
    reply_keyboard = [["Новая", "Б/У"]]
    await update.message.reply_text(
        "Выберите состояние техники:",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True)
    )
    return CONDITION

async def condition(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['condition'] = update.message.text
    await update.message.reply_text("Введите ваш город:")
    return CITY

async def city(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['city'] = update.message.text
    await update.message.reply_text("Введите ваш контакт (телефон или Telegram username):")
    return CONTACT

async def contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['contact'] = update.message.text
    data = context.user_data

    order_text = (
        f"📦 Модель: {data.get('model')}\n"
        f"⚙️ Состояние: {data.get('condition')}\n"
        f"🏙 Город: {data.get('city')}\n"
        f"☎ Контакт: {data.get('contact')}\n"
        "-------------------------"
    )

    # Сохраняем в локальный файл
    with open("orders.txt", "a", encoding="utf-8") as f:
        f.write(order_text + "\n")

    # Уведомляем админа (если задан)
    if ADMIN_ID:
        try:
            await context.bot.send_message(chat_id=int(ADMIN_ID), text=f"🔔 Новая заявка!\n\n{order_text}")
        except Exception as e:
            print("Не удалось отправить уведомление админу:", e)

    await update.message.reply_text("✅ Заявка принята! Наш менеджер скоро свяжется с вами.")
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Заявка отменена.")
    return ConversationHandler.END

conv = ConversationHandler(
    entry_points=[CommandHandler("start", start)],
    states={
        MODEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, model)],
        CONDITION: [MessageHandler(filters.TEXT & ~filters.COMMAND, condition)],
        CITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, city)],
        CONTACT: [MessageHandler(filters.TEXT & ~filters.COMMAND, contact)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)

application.add_handler(conv)

# Простой HTTP эндпоинт для health-check Render
@app.route("/")
def index():
    return "✅ Telegram Order Bot — OK"

if __name__ == "__main__":
    from threading import Thread

    # Запускаем Flask в отдельном потоке (чтобы процесс занимал $PORT для Render)
    def run_flask():
        port = int(os.getenv("PORT", 5000))
        app.run(host="0.0.0.0", port=port)

    flask_thread = Thread(target=run_flask)
    flask_thread.start()

    # Запускаем бота в режиме polling (удобно и проще на Render)
    application.run_polling()
