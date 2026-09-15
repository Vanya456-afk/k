import os
import random
import json
import logging
import time
import threading
from flask import Flask, request, jsonify
import requests

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise ValueError("Не задана переменная BOT_TOKEN")

API_URL = f"https://api.telegram.org/bot{TOKEN}"
app = Flask(__name__)

# ===== ФАЙЛ ДЛЯ СОХРАНЕНИЯ ДАННЫХ =====
DATA_FILE = "users_data.json"

# ===== ХРАНИЛИЩЕ ПОЛЬЗОВАТЕЛЕЙ =====
users_db = {}  # {user_id: {"first_name": "...", "last_name": "...", "best_score": 12, "total_tests": 5}}

def load_data():
    global users_db
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                users_db = json.load(f)
            logging.info(f"Loaded {len(users_db)} users from file")
    except Exception as e:
        logging.error(f"Error loading data: {e}")
        users_db = {}

def save_data():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(users_db, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.error(f"Error saving data: {e}")

# ===== ВОПРОСЫ ДЛЯ ТЕСТА "МІФИ" =====
QUESTIONS_MYTH = [
    {
        "question": "Що означає слово «міф» у перекладі з грецької?",
        "options": ["А) Казка", "Б) Переказ, оповідь", "В) Легенда", "Г) Пісня"],
        "correct": 1
    },
    {
        "question": "Як відрізняються міфи від казок?",
        "options": [
            "А) Міфи — це вигадка, а казки — реальність",
            "Б) Казки пояснюють природу, а міфи — ні",
            "В) Міфи сприймали як реальність, казки — як вигадку",
            "Г) Немає відмінностей"
        ],
        "correct": 2
    },
    {
        "question": "Яка з груп НЕ належить до основних груп міфів за тематикою?",
        "options": [
            "А) Міфи про творення світу",
            "Б) Міфи про походження рослин і тварин",
            "В) Міфи про сучасні технології",
            "Г) Календарні міфи"
        ],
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
        "options": [
            "А) Для розваги",
            "Б) Щоб пояснити явища природи та встановити порядок",
            "В) Щоб записати історію",
            "Г) Щоб вигадати богів"
        ],
        "correct": 1
    }
]

# ===== ВОПРОСЫ ДЛЯ ТЕСТА "МИСТЕЦТВО" =====
QUESTIONS_ART = [
    {
        "question": "Що дарує людям мистецтво, творчо відображаючи життя?",
        "options": ["А) Практичну користь", "Б) Естетичне задоволення", "В) Наукові знання", "Г) Матеріальні блага"],
        "correct": 1
    },
    {
        "question": "Чим митці відрізняються від науковців чи журналістів?",
        "options": [
            "А) Вони точно фіксують факти",
            "Б) Вони копіюють реальність",
            "В) Вони не мають на меті точно фіксувати факти дійсності",
            "Г) Вони використовують тільки цифри"
        ],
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
        "options": ["А) У XVII столітті", "Б) У XVIII столітті", "В) У XIX столітті", "Г) У XX столітті"],
        "correct": 1
    },
    {
        "question": "Що таке художній образ згідно з теорією літератури?",
        "options": [
            "А) Точна копія реальності",
            "Б) Творче відображення явища, предмета, характеру, події чи ідеї",
            "В) Словесний опис фактів",
            "Г) Геометрична фігура"
        ],
        "correct": 1
    }
]

# ===== ВОПРОСЫ ДЛЯ ТЕСТА "МІФИ ПРО ПРОМЕТЕЯ" =====
QUESTIONS_PROMETHEUS = [
    {
        "question": "Хто такий Прометей у давньогрецькій міфології?",
        "options": ["А) Бог війни", "Б) Титан, захисник людського роду", "В) Бог моря", "Г) Цар богів"],
        "correct": 1
    },
    {
        "question": "Хто був батьком Прометея?",
        "options": ["А) Зевс", "Б) Кронос", "В) Япет", "Г) Гефест"],
        "correct": 2
    },
    {
        "question": "Що зробив Прометей для людей, за що був покараний?",
        "options": ["А) Побудував храм", "Б) Викрав вогонь і подарував людям", "В) Навчив людей воювати", "Г) Створив богів"],
        "correct": 1
    },
    {
        "question": "Хто прикував Прометея до скелі?",
        "options": ["А) Зевс", "Б) Гефест", "В) Гермес", "Г) Арес"],
        "correct": 1
    },
    {
        "question": "Який птах щодня прилітав клювати печінку Прометея?",
        "options": ["А) Орел", "Б) Яструб", "В) Ворон", "Г) Сокіл"],
        "correct": 0
    },
    {
        "question": "Хто звільнив Прометея?",
        "options": ["А) Зевс", "Б) Геракл", "В) Гермес", "Г) Афіна"],
        "correct": 1
    },
    {
        "question": "Як Геракл звільнив Прометея?",
        "options": ["А) Попросив Зевса", "Б) Розбив кайдани і вбив орла", "В) Обманув Гефеста", "Г) Викрав ключі"],
        "correct": 1
    },
    {
        "question": "Що Прометей дав людям, крім вогню?",
        "options": ["А) Зброю", "Б) Знання, ремесла, мистецтва", "В) Гроші", "Г) Землю"],
        "correct": 1
    },
    {
        "question": "Хто був дружиною Прометея?",
        "options": ["А) Гея", "Б) Пандора", "В) Клімена", "Г) Афіна"],
        "correct": 2
    },
    {
        "question": "Як довго Прометей був прикутий до скелі?",
        "options": ["А) 100 років", "Б) 1000 років", "В) Багато віків", "Г) 10 років"],
        "correct": 2
    }
]

# ===== ВОПРОСЫ ДЛЯ ТЕСТА "КАЛЕНДАРНО-ОБРЯДОВІ ПІСНІ" =====
QUESTIONS_RITUAL = [
    {
        "question": "Що таке русальні пісні?",
        "options": ["А) Обрядові пісні, які виконували під час русального тижня", "Б) Пісні про врожай", "В) Колискові пісні", "Г) Веснянки"],
        "correct": 0
    },
    {
        "question": "Що таке анафора?",
        "options": [
            "А) Повторення групи слів чи рядків наприкінці строфи",
            "Б) Єдиноначаток, повторення однакових слів чи речень на початку віршових рядків або строф",
            "В) Протиставлення",
            "Г) Перебільшення"
        ],
        "correct": 1
    },
    {
        "question": "Що таке купальські пісні?",
        "options": ["А) Обрядові пісні, які виконували під час свята Купала", "Б) Пісні про зиму", "В) Колискові пісні", "Г) Веснянки"],
        "correct": 0
    },
    {
        "question": "Що таке рефрен?",
        "options": [
            "А) Повторення групи слів чи віршованих рядків наприкінці кожної строфи",
            "Б) Єдиноначаток",
            "В) Протиставлення",
            "Г) Перебільшення"
        ],
        "correct": 0
    },
    {
        "question": "Що таке жниварські пісні?",
        "options": ["А) Пісні про врожай", "Б) Обрядові пісні, які виконували під час жнив", "В) Колискові пісні", "Г) Веснянки"],
        "correct": 1
    },
    {
        "question": "Що таке колядки?",
        "options": ["А) Пісні про врожай", "Б) Обрядові пісні, які виконували на Різдво", "В) Колискові пісні", "Г) Веснянки"],
        "correct": 1
    },
    {
        "question": "Що таке щедрівки?",
        "options": ["А) Пісні про врожай", "Б) Обрядові пісні, які виконували на Щедрий вечір", "В) Колискові пісні", "Г) Веснянки"],
        "correct": 1
    },
    {
        "question": "Яка пісня була у фільмі «Сам удома»?",
        "options": ["А) «Щедрик»", "Б) «Колядка»", "В) «Веснянка»", "Г) «Купальська»"],
        "correct": 0
    },
    {
        "question": "Що таке веснянки?",
        "options": ["А) Пісні про врожай", "Б) Обрядові пісні, які закликають весну", "В) Колискові пісні", "Г) Купальські пісні"],
        "correct": 1
    },
    {
        "question": "Що таке колискові пісні?",
        "options": [
            "А) Пісні про врожай",
            "Б) Обрядові пісні, які закликають весну",
            "В) Народні пісні, які виконують для того, щоб заколихати (приспати) дитину",
            "Г) Купальські пісні"
        ],
        "correct": 2
    },
    {
        "question": "Коли припадав русальний тиждень?",
        "options": ["А) Травень-червень", "Б) Липень-серпень", "В) Червень-липень", "Г) Серпень-вересень"],
        "correct": 0
    },
    {
        "question": "Чому люди боялися русалок?",
        "options": ["А) Вони могли зачарувати співом", "Б) Вони могли залоскотати", "В) Вони могли заговорити", "Г) Вони могли вкрасти"],
        "correct": 1
    },
    {
        "question": "Які обряди виконували на Зелені свята?",
        "options": ["А) Стрибання через вогонь", "Б) Плетіння вінка", "В) Приготування 12 страв", "Г) Спів колядок"],
        "correct": 1
    },
    {
        "question": "Коли припадав день літнього сонцестояння?",
        "options": ["А) На 23-24 червня", "Б) На 23-24 липня", "В) На 23-24 серпня", "Г) На 23-24 травня"],
        "correct": 0
    },
    {
        "question": "Слова «на щастя, на долю» у пісні «Заплету віночок» — це:",
        "options": ["А) Анафора", "Б) Рефрен", "В) Метафора", "Г) Епітет"],
        "correct": 1
    },
    {
        "question": "До якого циклу належать купальські пісні?",
        "options": ["А) Зимового циклу", "Б) Весняного циклу", "В) Літнього циклу", "Г) Осіннього циклу"],
        "correct": 2
    },
    {
        "question": "Як називався перший сніп на жнива?",
        "options": ["А) Спасова борода", "Б) Дідух", "В) Марена", "Г) Коляда"],
        "correct": 1
    },
    {
        "question": "Колядки — це:",
        "options": ["А) Пісні про врожай", "Б) Величні пісні, які виконують із нагоди Різдва", "В) Колискові пісні", "Г) Веснянки"],
        "correct": 1
    },
    {
        "question": "Щедрівки — це:",
        "options": ["А) Пісні про врожай", "Б) Старовинні обрядові величні пісні, які виконують на Щедрий вечір", "В) Колискові пісні", "Г) Веснянки"],
        "correct": 1
    },
    {
        "question": "Пісні зимового циклу — це:",
        "options": ["А) Колядки і щедрівки", "Б) Веснянки", "В) Купальські пісні", "Г) Жниварські пісні"],
        "correct": 0
    },
    {
        "question": "Веснянки — це:",
        "options": ["А) Пісні про врожай", "Б) Календарно-обрядові пісні весняного циклу", "В) Колискові пісні", "Г) Купальські пісні"],
        "correct": 1
    },
    {
        "question": "Символом весни є:",
        "options": ["А) Ластівка", "Б) Орел", "В) Соловей", "Г) Жайворонок"],
        "correct": 0
    },
    {
        "question": "«Кривий танець» — це:",
        "options": ["А) Пісня про врожай", "Б) Символ пробудження життєвої енергії", "В) Колискова пісня", "Г) Купальська пісня"],
        "correct": 1
    },
    {
        "question": "Колискові пісні — це:",
        "options": [
            "А) Пісні про врожай",
            "Б) Обрядові пісні, які закликають весну",
            "В) Народні пісні, які виконують для того, щоб заколихати дитину",
            "Г) Купальські пісні"
        ],
        "correct": 2
    },
    {
        "question": "У колискових піснях багато:",
        "options": ["А) Ніжних слів і пестливих звертань", "Б) Гучних вигуків", "В) Сумних мотивів", "Г) Жартів"],
        "correct": 0
    },
    {
        "question": "Героями колискових пісень є:",
        "options": ["А) Тварини, рослини, чарівні істоти", "Б) Боги", "В) Царі", "Г) Воїни"],
        "correct": 0
    }
]

# ===== ХРАНИЛИЩЕ ДАННЫХ СЕССИЙ =====
user_data = {}

# ===== ФУНКЦИИ =====
def send_message(chat_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup)
    try:
        response = requests.post(f"{API_URL}/sendMessage", json=payload, timeout=10)
        return response.json()
    except Exception as e:
        logging.error(f"Error sending message: {e}")
        return None

def edit_message(chat_id, message_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup)
    try:
        response = requests.post(f"{API_URL}/editMessageText", json=payload, timeout=10)
        return response.json()
    except Exception as e:
        logging.error(f"Error editing message: {e}")
        return None

def get_max_score(theme):
    """Максимальный балл для каждой темы"""
    if theme == "myth":
        return 10
    elif theme == "art":
        return 10
    elif theme == "prometheus":
        return 10
    elif theme == "ritual":
        return 25
    return 10

def get_top_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "🏆 Показати топ-10", "callback_data": "show_top"}],
            [{"text": "🏠 На головну", "callback_data": "back_to_subjects"}]
        ]
    }

# ===== РЕГИСТРАЦИЯ =====
def ask_name(chat_id):
    user_data[chat_id] = {"state": "reg_name"}
    send_message(
        chat_id,
        "👋 <b>Вітаю в боті-помічнику для 6 класу!</b>\n\n"
        "Перед початком роботи потрібно зареєструватися.\n\n"
        "📝 <b>Введіть ваше ім'я:</b>"
    )

def ask_surname(chat_id, first_name):
    user_data[chat_id]["first_name"] = first_name
    user_data[chat_id]["state"] = "reg_surname"
    send_message(
        chat_id,
        f"✅ Ім'я: <b>{first_name}</b>\n\n"
        f"📝 <b>Тепер введіть ваше прізвище:</b>"
    )

def complete_registration(chat_id, last_name):
    user_id = str(chat_id)
    user = user_data.get(chat_id, {})
    first_name = user.get("first_name", "")
    
    # Сохраняем в базу
    users_db[user_id] = {
        "first_name": first_name,
        "last_name": last_name,
        "best_score": 0,
        "total_tests": 0
    }
    save_data()
    
    user_data[chat_id] = {"state": "subjects"}
    
    send_message(
        chat_id,
        f"🎉 <b>Реєстрація завершена!</b>\n\n"
        f"👤 {first_name} {last_name}\n\n"
        f"Тепер оберіть предмет, з якого хочете пройти тест:",
        get_subject_keyboard()
    )

# ===== ГЛАВНОЕ МЕНЮ =====
def start(chat_id):
    user_id = str(chat_id)
    
    # Проверяем, зарегистрирован ли пользователь
    if user_id in users_db:
        user = users_db[user_id]
        user_data[chat_id] = {"state": "subjects"}
        send_message(
            chat_id,
            f"👋 З поверненням, <b>{user['first_name']} {user['last_name']}</b>!\n\n"
            f"Оберіть предмет, з якого хочете пройти тест:",
            get_subject_keyboard()
        )
    else:
        ask_name(chat_id)

# ===== КЛАВИАТУРЫ =====
def get_subject_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "🇺🇦 Українська мова", "callback_data": "sub_ukr_mova"}],
            [{"text": "📚 Українська література", "callback_data": "sub_ukr_lit"}],
            [{"text": "🌍 Зарубіжна література", "callback_data": "sub_zarlit"}],
            [{"text": "🏆 Топ-10", "callback_data": "show_top"}]
        ]
    }

def get_zarlit_themes_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "🏛️ Міфи", "callback_data": "theme_myth"}],
            [{"text": "🎨 Мистецтво", "callback_data": "theme_art"}],
            [{"text": "🔥 Міфи про Прометея", "callback_data": "theme_prometheus"}],
            [{"text": "🔙 Назад до предметів", "callback_data": "back_to_subjects"}]
        ]
    }

def get_ukr_lit_themes_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "🎵 Календарно-обрядові пісні", "callback_data": "theme_ritual"}],
            [{"text": "🔙 Назад до предметів", "callback_data": "back_to_subjects"}]
        ]
    }

def get_options_keyboard(q_index, theme):
    if theme == "myth":
        q_list = QUESTIONS_MYTH
    elif theme == "art":
        q_list = QUESTIONS_ART
    elif theme == "prometheus":
        q_list = QUESTIONS_PROMETHEUS
    else:
        q_list = QUESTIONS_RITUAL
    
    options = q_list[q_index]["options"]
    keyboard = []
    for i, opt in enumerate(options):
        keyboard.append([{"text": opt, "callback_data": f"ans_{theme}_{q_index}_{i}"}])
    return {"inline_keyboard": keyboard}

def get_back_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "🔙 Назад до предметів", "callback_data": "back_to_subjects"}]
        ]
    }

# ===== ОБРАБОТЧИКИ =====
def handle_subject(chat_id, subject):
    user_data[chat_id]["subject"] = subject
    user_data[chat_id]["state"] = "themes"
    
    if subject == "zarlit":
        send_message(
            chat_id,
            "🌍 <b>Зарубіжна література</b>\n\n"
            "Оберіть тему, з якої хочете пройти тест:",
            get_zarlit_themes_keyboard()
        )
    elif subject == "ukr_lit":
        send_message(
            chat_id,
            "📚 <b>Українська література</b>\n\n"
            "Оберіть тему, з якої хочете пройти тест:",
            get_ukr_lit_themes_keyboard()
        )
    elif subject == "ukr_mova":
        send_message(
            chat_id,
            "🇺🇦 <b>Українська мова</b>\n\n"
            "😊 Ви що сюди прийшли? Я ще працюю над цим розділом.\n"
            "Чекайте новин! 🚀",
            get_back_keyboard()
        )

def start_test(chat_id, theme):
    user_data[chat_id]["theme"] = theme
    user_data[chat_id]["state"] = "testing"
    
    if theme == "myth":
        questions = QUESTIONS_MYTH.copy()
        theme_name = "Міфи"
        emoji = "🏛️"
    elif theme == "art":
        questions = QUESTIONS_ART.copy()
        theme_name = "Мистецтво"
        emoji = "🎨"
    elif theme == "prometheus":
        questions = QUESTIONS_PROMETHEUS.copy()
        theme_name = "Міфи про Прометея"
        emoji = "🔥"
    else:
        questions = QUESTIONS_RITUAL.copy()
        theme_name = "Календарно-обрядові пісні"
        emoji = "🎵"
    
    random.shuffle(questions)

    user_data[chat_id]["questions"] = questions
    user_data[chat_id]["current_q"] = 0
    user_data[chat_id]["score"] = 0
    user_data[chat_id]["wrong"] = []
    user_data[chat_id]["total"] = len(questions)

    send_message(
        chat_id,
        f"{emoji} <b>Розпочинаємо тест {theme_name}!</b>\n"
        f"Всього запитань: {len(questions)}.\n\n"
        "Готові? Відповідайте на кожне питання, обираючи варіант."
    )
    send_question(chat_id)

def send_question(chat_id):
    user = user_data.get(chat_id)
    if not user:
        send_message(chat_id, "Будь ласка, натисніть /start, щоб почати заново.")
        return

    q_index = user["current_q"]
    total = user["total"]
    if q_index >= total:
        show_results(chat_id)
        return

    theme = user["theme"]
    if theme == "myth":
        q = QUESTIONS_MYTH[q_index]
    elif theme == "art":
        q = QUESTIONS_ART[q_index]
    elif theme == "prometheus":
        q = QUESTIONS_PROMETHEUS[q_index]
    else:
        q = QUESTIONS_RITUAL[q_index]
    
    text = (f"📌 <b>Питання {q_index+1} з {total}</b>\n"
            f"{q['question']}\n\n"
            f"Оберіть відповідь:")
    
    send_message(chat_id, text, get_options_keyboard(q_index, theme))

def show_results(chat_id):
    user = user_data.get(chat_id)
    if not user:
        return

    total = user["total"]
    score = user["score"]
    wrong = user["wrong"]
    theme = user["theme"]
    max_score = get_max_score(theme)

    # Нормализуем баллы до 12
    if total > 0:
        normalized_score = round((score / total) * max_score)
    else:
        normalized_score = 0

    # Сохраняем результат в базу
    user_id = str(chat_id)
    if user_id in users_db:
        if normalized_score > users_db[user_id].get("best_score", 0):
            users_db[user_id]["best_score"] = normalized_score
        users_db[user_id]["total_tests"] = users_db[user_id].get("total_tests", 0) + 1
        save_data()

    text = f"🏁 <b>Тест завершено!</b>\n\n"
    text += f"🔹 Правильних відповідей: <b>{score} з {total}</b>\n"
    text += f"🔹 Балів: <b>{normalized_score} з {max_score}</b>\n"

    if wrong:
        text += f"\n🔹 Кількість помилок: <b>{len(wrong)}</b>\n\n📖 <b>Розбір помилок:</b>\n"
        for idx in wrong:
            if theme == "myth":
                q = QUESTIONS_MYTH[idx]
            elif theme == "art":
                q = QUESTIONS_ART[idx]
            elif theme == "prometheus":
                q = QUESTIONS_PROMETHEUS[idx]
            else:
                q = QUESTIONS_RITUAL[idx]
            correct_opt = q['options'][q['correct']]
            text += f"• <b>Питання {idx+1}:</b> {q['question']}\n"
            text += f"  ✅ Правильна відповідь: {correct_opt}\n\n"
    else:
        text += "\n🎉 <b>Вітаю! Жодної помилки! Ви чудово знаєте тему!</b>"

    send_message(chat_id, text)
    send_message(
        chat_id,
        "🏆 Хочете побачити топ-10 гравців?",
        get_top_keyboard()
    )

def show_top(chat_id, message_id=None):
    """Показывает топ-10 игроков"""
    # Сортируем по лучшему баллу
    sorted_users = sorted(
        users_db.items(),
        key=lambda x: x[1].get("best_score", 0),
        reverse=True
    )[:10]
    
    if not sorted_users:
        text = "🏆 <b>Топ-10 гравців</b>\n\nПоки що ніхто не проходив тести. Будьте першим!"
    else:
        text = "🏆 <b>Топ-10 гравців</b>\n\n"
        medals = ["🥇", "🥈", "🥉"]
        for i, (uid, user) in enumerate(sorted_users, 1):
            if i <= 3:
                prefix = medals[i-1]
            else:
                prefix = f"{i}."
            name = f"{user.get('first_name', '?')} {user.get('last_name', '?')}"
            best = user.get("best_score", 0)
            tests = user.get("total_tests", 0)
            text += f"{prefix} <b>{name}</b> — {best} балів ({tests} тестів)\n"
    
    if message_id:
        edit_message(chat_id, message_id, text, get_back_keyboard())
    else:
        send_message(chat_id, text, get_back_keyboard())

def handle_callback(chat_id, message_id, callback_data):
    user = user_data.get(chat_id, {})
    
    if callback_data == "back_to_subjects":
        user_data[chat_id] = {"state": "subjects"}
        edit_message(
            chat_id,
            message_id,
            "👋 Оберіть предмет, з якого хочете пройти тест:",
            get_subject_keyboard()
        )
    
    elif callback_data == "show_top":
        show_top(chat_id, message_id)
    
    elif callback_data.startswith("sub_"):
        subject = callback_data[4:]
        handle_subject(chat_id, subject)
    
    elif callback_data.startswith("theme_"):
        theme = callback_data.split("_")[1]
        start_test(chat_id, theme)
    
    elif callback_data.startswith("ans_"):
        parts = callback_data.split("_")
        theme = parts[1]
        q_index = int(parts[2])
        chosen = int(parts[3])
        user = user_data.get(chat_id)
        if not user:
            send_message(chat_id, "Почніть тест заново через /start")
            return

        if theme == "myth":
            q = QUESTIONS_MYTH[q_index]
        elif theme == "art":
            q = QUESTIONS_ART[q_index]
        elif theme == "prometheus":
            q = QUESTIONS_PROMETHEUS[q_index]
        else:
            q = QUESTIONS_RITUAL[q_index]
        
        correct = q["correct"]

        if chosen == correct:
            user["score"] += 1
            reply = "✅ <b>Правильно!</b>"
        else:
            user["wrong"].append(q_index)
            reply = f"❌ <b>Неправильно.</b>\nПравильна відповідь: <b>{q['options'][correct]}</b>"

        send_message(chat_id, reply)

        user["current_q"] += 1
        send_question(chat_id)

def handle_text(chat_id, text):
    """Обработка текстовых сообщений (регистрация)"""
    user = user_data.get(chat_id, {})
    state = user.get("state", "")
    
    if state == "reg_name":
        # Пользователь ввёл имя
        if len(text) < 2 or len(text) > 50:
            send_message(chat_id, "❌ Ім'я має бути від 2 до 50 символів. Спробуйте ще раз:")
            return
        ask_surname(chat_id, text.strip())
    
    elif state == "reg_surname":
        # Пользователь ввёл фамилию
        if len(text) < 2 or len(text) > 50:
            send_message(chat_id, "❌ Прізвище має бути від 2 до 50 символів. Спробуйте ще раз:")
            return
        complete_registration(chat_id, text.strip())
    
    else:
        send_message(
            chat_id,
            "❓ Будь ласка, використовуйте кнопки для навігації.\n"
            "Натисніть /start, щоб почати заново."
        )

# ===== ПИНГ 24/7 =====
def keep_alive():
    time.sleep(60)
    while True:
        try:
            url = os.environ.get("RENDER_EXTERNAL_URL", "http://localhost:5000")
            response = requests.get(f"{url}/ping", timeout=10)
            logging.info(f"Ping 24/7: {response.status_code}")
        except Exception as e:
            logging.error(f"Ping error: {e}")
        
        time.sleep(300)

# ===== ПОЛЛИНГ =====
last_update_id = 0

def poll_updates():
    global last_update_id
    logging.info("Starting polling...")
    
    while True:
        try:
            params = {"timeout": 30, "allowed_updates": ["message", "callback_query"]}
            if last_update_id:
                params["offset"] = last_update_id + 1
            
            response = requests.get(f"{API_URL}/getUpdates", params=params, timeout=35)
            if response.status_code != 200:
                logging.error(f"Error getting updates: {response.status_code}")
                time.sleep(5)
                continue
            
            data = response.json()
            if not data.get("ok"):
                logging.error(f"API error: {data}")
                time.sleep(5)
                continue
            
            for update in data.get("result", []):
                last_update_id = update["update_id"]
                
                if "message" in update:
                    msg = update["message"]
                    chat_id = msg["chat"]["id"]
                    
                    if "text" in msg:
                        text = msg["text"]
                        if text == "/start":
                            start(chat_id)
                        else:
                            handle_text(chat_id, text)
                
                elif "callback_query" in update:
                    callback = update["callback_query"]
                    chat_id = callback["message"]["chat"]["id"]
                    message_id = callback["message"]["message_id"]
                    callback_data = callback["data"]
                    
                    requests.post(f"{API_URL}/answerCallbackQuery", json={
                        "callback_query_id": callback["id"]
                    })
                    
                    handle_callback(chat_id, message_id, callback_data)
            
        except Exception as e:
            logging.error(f"Error in polling loop: {e}")
            time.sleep(5)

# ===== FLASK =====
@app.route("/", methods=["GET"])
def index():
    return "Bot is running with polling! 24/7"

@app.route("/ping", methods=["GET"])
def ping():
    return "Pong!", 200

@app.route("/health", methods=["GET"])
def health():
    return "OK", 200

# ===== ЗАПУСК =====
if __name__ == "__main__":
    # Загружаем данные пользователей
    load_data()
    
    ping_thread = threading.Thread(target=keep_alive, daemon=True)
    ping_thread.start()
    
    poll_thread = threading.Thread(target=poll_updates, daemon=True)
    poll_thread.start()
    
    port = int(os.environ.get("PORT", 5000))
    logging.info(f"Starting Flask on port {port}")
    app.run(host="0.0.0.0", port=port)
