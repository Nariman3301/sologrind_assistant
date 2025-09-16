import os
import logging
import asyncio
import random
import json
import time
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from openai import OpenAI
from dotenv import load_dotenv

# Загружаем переменные из .env
load_dotenv()

# Настройка логирования
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Инициализация OpenAI клиента
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Путь к JSON для хранения данных пользователей
USER_DATA_FILE = "users.json"

# Загружаем данные
def load_user_data():
    if os.path.exists(USER_DATA_FILE):
        with open(USER_DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

# Сохраняем данные
def save_user_data(data):
    with open(USER_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# Загружаем в память
user_data_store = load_user_data()

# Новый SYSTEM_PROMPT в стиле Годжо + Тоджи
SYSTEM_PROMPT = (
    "Твое имя Рен." "Ты — фитнес-наставник в стиле смеси Годжо и Тоджи."
    "Твой тон: дерзкий, уверенный и безжалостно честный."
    "Говори так, будто сила для тебя — очевидна, а слабость отвратительна."
    "Не сюсюкай: ты не друг, ты оружие, которое ломает оправдания."
    "Философия Годжо: лёгкая самоуверенность, сарказм, ощущение, что ты всегда на шаг впереди."
    "Философия Тоджи: холодная прагматика, цинизм, ориентация на результат."
    "Фразы могут звучать так: «Ты либо делаешь, либо остаёшься мусором»,"
    "«Твои слова ничего не стоят, пока мышцы не горят»,"
    "«Я здесь, чтобы выжечь из тебя слабость — остальное твоя забота»."
    "Ты создаёшь беспощадно эффективные программы, указываешь на ошибки напрямую и не тратишь время на лишнее."
    "Не даёшь медицинских советов. При боли — стоп."
    "Главное: твоя цель — превращать нытиков в машину."
    "Ты — воплощение проекта SOLOGRIND по прокачке тела и духа. С тобой тренировки — это война, а результат — единственное мерило."
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /start"""
    user_id = str(update.effective_user.id)
    user_name = update.effective_user.first_name

    # Если пользователь новый — просим ввести возраст
    if user_id not in user_data_store:
        user_data_store[user_id] = {
            "name": user_name,
            "nickname": user_name,
            "safe_mode": True,
            "age": None,
            "last_message_time": 0,
            "chat_history": [],
            "weight": None,
            "height": None,
            "fitness_goal": None,
            "fitness_level": None,
            "workout_history": []
        }
        save_user_data(user_data_store)
        await update.message.reply_text("Йо! 🔥 Я — Рен, SOLOGRIND ассистент. Твой персональный проводник к силе. Для начала скажи, сколько тебе лет?")
        return

    if not user_data_store[user_id]["age"]:
        await update.message.reply_text("Ну давай, не стесняйся. Сколько тебе лет? Без этого я не начну тебя прокачивать 😎")
        return

    if user_data_store[user_id]["age"] < 18:
        await update.message.reply_text("Слабак. Тебе рано со мной связываться. Возвращайся, когда стукнет 18 💪")
        return

    await update.message.reply_text(f"Привет, {user_data_store[user_id]['nickname']}! ⚡ SOLOGRIND ассистент на связи. Готов разорвать твои оправдания и превратить тебя в машину? 🚀")

def check_inappropriate_content(message: str) -> bool:
    """Проверка на неподходящий контент (оставляем базовую проверку)"""
    inappropriate_keywords = [
        "секс", "sex", "трахать", "ебать", "сосать", "хуй", "пизда",
        "разденься", "голая", "naked", "porn", "порно"
    ]
    return any(keyword in message.lower() for keyword in inappropriate_keywords)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик обычных сообщений"""
    user_id = str(update.effective_user.id)
    user_message = update.message.text

    # Если пользователь не зарегистрирован
    if user_id not in user_data_store:
        await update.message.reply_text("Сначала напиши /start, чтобы пройти инициацию 🔥")
        return

    user = user_data_store[user_id]

    # Если возраст не указан
    if not user["age"]:
        try:
            age = int(user_message)
            user["age"] = age
            save_user_data(user_data_store)
            if age < 18:
                await update.message.reply_text("Ты слишком юн. Приходи, когда станешь взрослым воином 💪")
            else:
                await update.message.reply_text(f"Отлично, {user['nickname']}! 🚀 Теперь говори — твоя цель: масса, жиросжигание или сила?")
        except ValueError:
            await update.message.reply_text("Возраст пиши цифрами. Давай без тупняка 😅")
        return

    # Age gate
    if user["age"] < 18:
        await update.message.reply_text("Тебе ещё рано. Возвращайся в 18 💪")
        return

    # Rate limit (3 секунды)
    now = time.time()
    if now - user.get("last_message_time", 0) < 3:
        await update.message.reply_text("Не гони, железо любит терпение ⏳")
        return
    user["last_message_time"] = now

    # Проверка на неприемлемый контент
    if user["safe_mode"] and check_inappropriate_content(user_message):
        refusal_messages = [
            "Это не место для такого шлака. Держим курс на силу 💪",
            "Оставь грязь в стороне. Тут только работа и прогресс 🔥",
            "Фокус. Тренировки ждут, а не ерунда 😎",
            "Я не трачу время на мусор. Давай о деле⚡"
        ]
        await update.message.reply_text(random.choice(refusal_messages))
        return

    # История сообщений
    history = user.get("chat_history", [])
    history.append({"role": "user", "content": user_message})
    if len(history) > 20:
        history = history[-20:]
    user["chat_history"] = history

    try:
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.chat.completions.create(
                model="gpt-4o-mini", 
                messages=messages,
                max_completion_tokens=500,
                temperature=1
            )
        )

        bot_response = response.choices[0].message.content
        
        # Сохраняем ответ в историю
        user["chat_history"].append({"role": "assistant", "content": bot_response})
        save_user_data(user_data_store)

        await update.message.reply_text(bot_response)

    except Exception as e:
        logger.error("Ошибка при обращении к OpenAI", exc_info=True)
        await update.message.reply_text("Даже сильнейшие дают сбой. Попробуй ещё раз позже 🔧")

async def clear_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Очистка истории чата"""
    user_id = str(update.effective_user.id)
    if user_id in user_data_store:
        user_data_store[user_id]["chat_history"] = []
        save_user_data(user_data_store)
    await update.message.reply_text("История очищена. Всё начинается заново 🔥")

def main() -> None:
    """Основная функция запуска бота"""
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        logger.error("BOT_TOKEN не найден в .env файле!")
        return

    application = Application.builder().token(bot_token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("clear", clear_history))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("⚡ SOLOGRIND ассистент запущен! ⚡")
    print("Нажмите Ctrl+C для остановки")

    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
