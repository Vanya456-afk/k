import os
import random
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise ValueError("Не задана переменная BOT_TOKEN")

# ===== ВОПРОСЫ =====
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

user_data = {}

def get_theme_keyboard():
    keyboard = [
        [InlineKeyboardButton("🏛️ Міфи", callback_data="theme_myth")],
        [InlineKeyboardButton("🎨 Мистецтво", callback_data="theme_art")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_options_keyboard(q_index, theme):
    q_list = THEMES[theme]["questions"]
    keyboard = []
    for i, opt in enumerate(q_list[q_index]["options"]):
        keyboard.append([InlineKeyboardButton(opt, callback_data=f"ans_{theme}_{q_index}_{i}")])
    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_data[user_id] = {}
    await update.message.reply_text(
        "👋 Привіт! Це тест-бот за підручником 6 класу.\n"
        "Оберіть тему, з якої хочете пройти тест:",
        reply_markup=get_theme_keyboard()
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data.startswith("theme_"):
        theme = data.split("_")[1]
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

        await query.edit_message_text(
            f"{theme_info['emoji']} Розпочинаємо тест **{theme_info['name']}**!\n"
            f"Всього запитань: {len(questions)}.\n\n"
            "Готові? Відповідайте на кожне питання, обираючи варіант.",
            parse_mode="MarkdownV2"
        )
        await send_question(query.message, user_id)

    elif data.startswith("ans_"):
        parts = data.split("_")
        theme = parts[1]
        q_index = int(parts[2])
        chosen = int(parts[3])
        user = user_data.get(user_id)
        if not user:
            await query.message.reply_text("Почніть тест заново через /start")
            return

        q = user["questions"][q_index]
        correct = q["correct"]

        if chosen == correct:
            user["score"] += 1
            reply = "✅ **Правильно!**"
        else:
            user["wrong"].append(q_index)
            reply = f"❌ **Неправильно.**\nПравильна відповідь: **{q['options'][correct]}**"

        await query.message.reply_text(reply, parse_mode="MarkdownV2")

        user["current_q"] += 1
        await send_question(query.message, user_id)

async def send_question(message, user_id):
    user = user_data.get(user_id)
    if not user:
        await message.reply_text("Будь ласка, натисніть /start, щоб почати заново.")
        return

    q_index = user["current_q"]
    total = user["total"]
    if q_index >= total:
        await show_results(message, user_id)
        return

    q = user["questions"][q_index]
    theme = user["theme"]
    text = (f"📌 **Питання {q_index+1} з {total}**\n"
            f"{q['question']}\n\n"
            f"Оберіть відповідь:")
    await message.reply_text(text, parse_mode="MarkdownV2", reply_markup=get_options_keyboard(q_index, theme))

async def show_results(message, user_id):
    user = user_data.get(user_id)
    if not user:
        return

    total = user["total"]
    score = user["score"]
    wrong = user["wrong"]

    text = f"🏁 **Тест завершено\!**\n\n🔹 Набрано балів: **{score} з {total}**\n"

    if wrong:
        text += f"🔹 Кількість помилок: **{len(wrong)}**\n\n📖 **Розбір помилок:**\n"
        for idx in wrong:
            q = user["questions"][idx]
            correct_opt = q['options'][q['correct']]
            # Экранируем спецсимволы для MarkdownV2
            q_text = q['question'].replace('.', '\.').replace('-', '\-').replace(')', '\)').replace('(', '\(')
            text += f"• **Питання {idx+1}:** {q_text}\n  ✅ Правильна відповідь: {correct_opt}\n\n"
    else:
        text += "🎉 **Вітаю\! Жодної помилки\! Ви чудово знаєте тему\!**"

    await message.reply_text(text, parse_mode="MarkdownV2")
    await message.reply_text("Щоб пройти інший тест, натисніть /start")

def main():
    application = Application.builder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_callback))

    application.run_polling()

if __name__ == "__main__":
    main()
