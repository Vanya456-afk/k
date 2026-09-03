import os
import random
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.webhook.aiohttp_server import SimpleWebhookUpdate, setup_application
from aiohttp import web

# ===== ЛОГИРОВАНИЕ =====
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ===== ПЕРЕМЕННЫЕ ОКРУЖЕНИЯ =====
TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise ValueError("Не задана переменная BOT_TOKEN")

WEBHOOK_HOST = os.environ.get("WEBHOOK_HOST")  # например, https://your-app.onrender.com
WEBHOOK_PATH = "/webhook"
WEBHOOK_URL = f"{WEBHOOK_HOST}{WEBHOOK_PATH}"

# ===== ИНИЦИАЛИЗАЦИЯ =====
bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# ===== ВОПРОСЫ ДЛЯ ТЕСТА "Міфи" (10 шт.) =====
QUESTIONS_MYTH = [
    {
        "question": "Що означає слово «міф» у перекладі з грецької?",
        "options": ["А) Казка", "Б) Переказ, оповідь", "В) Легенда", "Г) Пісня"],
        "correct": 1
    },
    {
        "question": "Як відрізняються міфи від казок?",
        "options": ["А) Міфи — це вигадка, а казки — реальність",
                    "Б) Казки пояснюють природу, а міфи — ні",
                    "В) Міфи сприймали як реальність, казки — як вигадку",
                    "Г) Немає відмінностей"],
        "correct": 2
    },
    {
        "question": "Яка з груп НЕ належить до основних груп міфів за тематикою?",
        "options": ["А) Міфи про творення світу",
                    "Б) Міфи про походження рослин і тварин",
                    "В) Міфи про сучасні технології",
                    "Г) Календарні міфи"],
        "correct": 2
    },
    {
        "question": "На кого перетворилася Арахна в грецькому міфі?",
        "options": ["А) На квітку", "Б) На дерево", "В) На павука", "Г) На птаха"],
        "correct": 2
    },
    {
        "question": "У міфах якого народу тварини походять від людей?",
        "options": ["А) Єгиптян", "Б) Греків", "В) Австралійців", "Г) Римлян"],
        "correct": 2
    },
    {
        "question": "З чого, згідно з міфами, могли створити перших людей? (Обери зайве)",
        "options": ["А) З плодів рослин", "Б) З глини", "В) З дерева", "Г) З металу"],
        "correct": 3
    },
    {
        "question": "Який бог у єгиптян пов'язаний зі зміною пір року?",
        "options": ["А) Арес", "Б) Озіріс", "В) Марс", "Г) Одін"],
        "correct": 1
    },
    {
        "question": "Хто така Дянь-му?",
        "options": ["А) Богиня світанку", "Б) Богиня блискавки", "В) Богиня війни", "Г) Богиня кохання"],
        "correct": 1
    },
    {
        "question": "Який бог війни в германо-скандинавській міфології?",
        "options": ["А) Ту", "Б) Марс", "В) Одін", "Г) Арес"],
        "correct": 2
    },
    {
        "question": "Чому міфи виникали в первісному суспільстві? (Найкраща відповідь)",
        "options": ["А) Для розваги",
                    "Б) Щоб пояснити явища природи та встановити порядок",
                    "В) Щоб записати історію",
                    "Г) Щоб вигадати богів"],
        "correct": 1
    }
]

# ===== ВОПРОСЫ ДЛЯ ТЕСТА "Мистецтво" (10 шт., по материалам) =====
QUESTIONS_ART = [
    {
        "question": "Що дарує людям мистецтво, творчо відображаючи життя?",
        "options": ["А) Практичну користь", "Б) Естетичне задоволення",
                    "В) Наукові знання", "Г) Матеріальні блага"],
        "correct": 1
    },
    {
        "question": "Чим митці відрізняються від науковців чи журналістів?",
        "options": ["А) Вони точно фіксують факти",
                    "Б) Вони копіюють реальність",
                    "В) Вони не мають на меті точно фіксувати факти дійсності",
                    "Г) Вони використовують тільки цифри"],
        "correct": 2
    },
    {
        "question": "Що є основою будь-якого виду мистецтва?",
        "options": ["А) Фарби", "Б) Художні образи", "В) Мармур", "Г) Слова"],
        "correct": 1
    },
    {
        "question": "Які засоби творення образів у літературі?",
        "options": ["А) Мелодія і ритм", "Б) Фарби", "В) Слово", "Г) Рухи тіла"],
        "correct": 2
    },
    {
        "question": "За допомогою чого письменники зображують багатогранність життя?",
        "options": ["А) Фарб", "Б) Глини", "В) Слів", "Г) Звуків"],
        "correct": 2
    },
    {
        "question": "Що, на відміну від живопису чи скульптури, постійно змінюється в літературних творах?",
        "options": ["А) Розмір твору", "Б) Картини життя", "В) Матеріал", "Г) Колір"],
        "correct": 1
    },
    {
        "question": "З чим порівнюється література за здатністю показувати змінні картини?",
        "options": ["А) З живописом", "Б) З музикою", "В) З кінематографом", "Г) З архітектурою"],
        "correct": 2
    },
    {
        "question": "Що виникає в нашій свідомості під час читання літературного твору?",
        "options": ["А) Готові образи", "Б) Образи лише в уяві", "В) Звуки", "Г) Запахи"],
        "correct": 1
    },
    {
        "question": "Коли термін «література» почали широко використовувати?",
        "options": ["А) У XVII столітті", "Б) У XVIII столітті",
                    "В) У XIX столітті", "Г) У XX столітті"],
        "correct": 1
    },
    {
        "question": "Що таке художній образ згідно з теорією літератури?",
        "options": ["А) Точна копія реальності",
                    "Б) Творче відображення явища, предмета, характеру, події чи ідеї",
                    "В) Словесний опис фактів",
                    "Г) Геометрична фігура"],
        "correct": 1
    }
]

THEMES = {
    "myth": {"name": "Міфи", "questions": QUESTIONS_MYTH, "emoji": "🏛️"},
    "art": {"name": "Мистецтво", "questions": QUESTIONS_ART, "emoji": "🎨"}
}

# ===== FSM СОСТОЯНИЯ =====
class TestState(StatesGroup):
    choosing_theme = State()
    answering = State()

# ===== ХРАНИЛИЩЕ ДАННЫХ ПОЛЬЗОВАТЕЛЯ =====
user_data = {}

# ===== КЛАВИАТУРЫ =====
def get_theme_keyboard():
    buttons = [
        [InlineKeyboardButton(text="🏛️ Міфи", callback_data="theme_myth")],
        [InlineKeyboardButton(text="🎨 Мистецтво", callback_data="theme_art")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_options_keyboard(q_index: int, theme: str):
    q_list = THEMES[theme]["questions"]
    buttons = []
    for i, opt in enumerate(q_list[q_index]["options"]):
        callback = f"ans_{theme}_{q_index}_{i}"
        buttons.append([InlineKeyboardButton(text=opt, callback_data=callback)])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# ===== ОБРАБОТЧИКИ =====
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    user_data[user_id] = {}
    await state.set_state(TestState.choosing_theme)
    await message.answer(
        "👋 Привіт! Це тест-бот за підручником 6 класу.\n"
        "Оберіть тему, з якої хочете пройти тест:",
        reply_markup=get_theme_keyboard()
    )

@dp.callback_query(lambda c: c.data.startswith("theme_"))
async def process_theme(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    theme = callback.data.split("_")[1]
    theme_info = THEMES[theme]
    questions = theme_info["questions"].copy()
    random.shuffle(questions)

    user_data[user_id] = {
        "theme": theme,
        "questions": questions,
        "current_q": 0,
        "score": 0,
        "wrong": [],
        "total": len(questions)
    }

    await state.set_state(TestState.answering)
    await callback.message.answer(
        f"{theme_info['emoji']} Розпочинаємо тест **{theme_info['name']}**!\n"
        f"Всього запитань: {len(questions)}.\n\n"
        "Готові? Відповідайте на кожне питання, обираючи варіант."
    )
    await send_question(callback.message, user_id)

async def send_question(message: types.Message, user_id: int):
    data = user_data.get(user_id)
    if not data:
        await message.answer("Будь ласка, натисніть /start, щоб почати заново.")
        return

    q_index = data["current_q"]
    total = data["total"]
    if q_index >= total:
        await show_results(message, user_id)
        return

    q = data["questions"][q_index]
    theme = data["theme"]
    text = (f"📌 **Питання {q_index+1} з {total}**\n"
            f"{q['question']}\n\n"
            f"Оберіть відповідь:")
    await message.answer(text, reply_markup=get_options_keyboard(q_index, theme))

@dp.callback_query(lambda c: c.data.startswith("ans_"))
async def process_answer(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    data = user_data.get(user_id)
    if not data:
        await callback.message.answer("Почніть тест заново через /start")
        return

    parts = callback.data.split("_")
    theme = parts[1]
    q_index = int(parts[2])
    chosen = int(parts[3])
    q = data["questions"][q_index]
    correct = q["correct"]

    if chosen == correct:
        data["score"] += 1
        reply = "✅ **Правильно!**"
    else:
        data["wrong"].append(q_index)
        reply = (f"❌ **Неправильно.**\n"
                 f"Правильна відповідь: **{q['options'][correct]}**")

    await callback.message.answer(reply)

    data["current_q"] += 1
    await send_question(callback.message, user_id)

async def show_results(message: types.Message, user_id: int):
    data = user_data[user_id]
    total = data["total"]
    score = data["score"]
    wrong = data["wrong"]

    text = (f"🏁 **Тест завершено!**\n\n"
            f"🔹 Набрано балів: **{score} з {total}**\n")

    if wrong:
        text += f"🔹 Кількість помилок: **{len(wrong)}**\n\n"
        text += "📖 **Розбір помилок:**\n"
        for idx in wrong:
            q = data["questions"][idx]
            correct_opt = q['options'][q['correct']]
            text += f"• **Питання {idx+1}:** {q['question']}\n"
            text += f"  ✅ Правильна відповідь: {correct_opt}\n\n"
    else:
        text += "🎉 **Вітаю! Жодної помилки! Ви чудово знаєте тему!**"

    await message.answer(text)
    await message.answer("Щоб пройти інший тест, натисніть /start")

# ===== НАСТРОЙКА ВЕБХУКА =====
async def on_startup():
    # Устанавливаем вебхук при старте приложения
    await bot.set_webhook(WEBHOOK_URL)

# ===== ЗАПУСК AioHTTP =====
def main():
    # Создаём приложение aiohttp
    app = web.Application()

    # Настраиваем вебхук для aiogram
    webhook_requests_handler = SimpleWebhookUpdate(
        dispatcher=dp,
        bot=bot,
        # Можно указать секретный токен для проверки, если нужно
    )
    # Регистрируем вебхук на путь
    app.router.post(WEBHOOK_PATH, webhook_requests_handler)

    # Добавляем обработчик startup
    app.on_startup.append(on_startup)

    # Запускаем веб-сервер (Render задаёт порт через PORT)
    port = int(os.environ.get("PORT", 8080))
    logger.info(f"Starting webhook server on port {port}")
    web.run_app(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
