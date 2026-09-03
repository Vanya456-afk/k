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
        "options": [
            "А) Практичну користь",
            "Б) Естетичне задоволення",
            "В) Наукові знання",
            "Г) Матеріальні блага"
        ],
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
        "options": [
            "А) Фарби",
            "Б) Художні образи",
            "В) Мармур",
            "Г) Слова"
        ],
        "correct": 1
    },
    {
        "question": "Які засоби творення образів у літературі?",
        "options": [
            "А) Мелодія і ритм",
            "Б) Фарби",
            "В) Слово",
            "Г) Рухи тіла"
        ],
        "correct": 2
    },
    {
        "question": "За допомогою чого письменники зображують багатогранність життя?",
        "options": [
            "А) Фарб",
            "Б) Глини",
            "В) Слів",
            "Г) Звуків"
        ],
        "correct": 2
    },
    {
        "question": "Що, на відміну від живопису чи скульптури, постійно змінюється в літературних творах?",
        "options": [
            "А) Розмір твору",
            "Б) Картини життя",
            "В) Матеріал",
            "Г) Колір"
        ],
        "correct": 1
    },
    {
        "question": "З чим порівнюється література за здатністю показувати змінні картини?",
        "options": [
            "А) З живописом",
            "Б) З музикою",
            "В) З кінематографом",
            "Г) З архітектурою"
        ],
        "correct": 2
    },
    {
        "question": "Що виникає в нашій свідомості під час читання літературного твору?",
        "options": [
            "А) Готові образи",
            "Б) Образи лише в уяві",
            "В) Звуки",
            "Г) Запахи"
        ],
        "correct": 1
    },
    {
        "question": "Коли термін «література» почали широко використовувати?",
        "options": [
            "А) У XVII столітті",
            "Б) У XVIII столітті",
            "В) У XIX столітті",
            "Г) У XX столітті"
        ],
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

# ===== ХРАНИЛИЩЕ ДАННЫХ =====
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

def get_theme_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "🏛️ Міфи", "callback_data": "theme_myth"}],
            [{"text": "🎨 Мистецтво", "callback_data": "theme_art"}]
        ]
    }

def get_options_keyboard(q_index, theme):
    """Создает клавиатуру с вариантами ответов для конкретного вопроса"""
    # Выбираем правильный список вопросов в зависимости от темы
    if theme == "myth":
        q_list = QUESTIONS_MYTH
    else:
        q_list = QUESTIONS_ART
    
    # Получаем варианты ответов для конкретного вопроса
    options = q_list[q_index]["options"]
    
    keyboard = []
    for i, opt in enumerate(options):
        keyboard.append([{"text": opt, "callback_data": f"ans_{theme}_{q_index}_{i}"}])
    return {"inline_keyboard": keyboard}

# ===== ОБРАБОТЧИКИ =====
def start(chat_id):
    user_id = chat_id
    user_data[user_id] = {}
    send_message(
        chat_id,
        "👋 Привіт! Це тест-бот за підручником 6 класу.\nОберіть тему, з якої хочете пройти тест:",
        get_theme_keyboard()
    )

def send_question(chat_id, user_id):
    user = user_data.get(user_id)
    if not user:
        send_message(chat_id, "Будь ласка, натисніть /start, щоб почати заново.")
        return

    q_index = user["current_q"]
    total = user["total"]
    if q_index >= total:
        show_results(chat_id, user_id)
        return

    # Получаем вопрос из правильного списка
    theme = user["theme"]
    if theme == "myth":
        q = QUESTIONS_MYTH[q_index]
    else:
        q = QUESTIONS_ART[q_index]
    
    text = (f"📌 <b>Питання {q_index+1} з {total}</b>\n"
            f"{q['question']}\n\n"
            f"Оберіть відповідь:")
    
    send_message(chat_id, text, get_options_keyboard(q_index, theme))

def show_results(chat_id, user_id):
    user = user_data.get(user_id)
    if not user:
        return

    total = user["total"]
    score = user["score"]
    wrong = user["wrong"]
    theme = user["theme"]

    text = f"🏁 <b>Тест завершено!</b>\n\n🔹 Набрано балів: <b>{score} з {total}</b>\n"

    if wrong:
        text += f"🔹 Кількість помилок: <b>{len(wrong)}</b>\n\n📖 <b>Розбір помилок:</b>\n"
        for idx in wrong:
            if theme == "myth":
                q = QUESTIONS_MYTH[idx]
            else:
                q = QUESTIONS_ART[idx]
            correct_opt = q['options'][q['correct']]
            text += f"• <b>Питання {idx+1}:</b> {q['question']}\n"
            text += f"  ✅ Правильна відповідь: {correct_opt}\n\n"
    else:
        text += "🎉 <b>Вітаю! Жодної помилки! Ви чудово знаєте тему!</b>"

    send_message(chat_id, text)
    send_message(chat_id, "Щоб пройти інший тест, натисніть /start")

def handle_callback(chat_id, message_id, callback_data):
    user_id = chat_id
    
    if callback_data.startswith("theme_"):
        theme = callback_data.split("_")[1]
        
        # Выбираем правильный список вопросов
        if theme == "myth":
            questions = QUESTIONS_MYTH.copy()
            theme_name = "Міфи"
            emoji = "🏛️"
        else:
            questions = QUESTIONS_ART.copy()
            theme_name = "Мистецтво"
            emoji = "🎨"
        
        random.shuffle(questions)

        user_data[user_id] = {
            "theme": theme,
            "questions": questions,
            "current_q": 0,
            "score": 0,
            "wrong": [],
            "total": len(questions)
        }

        edit_message(
            chat_id,
            message_id,
            f"{emoji} <b>Розпочинаємо тест {theme_name}!</b>\n"
            f"Всього запитань: {len(questions)}.\n\n"
            "Готові? Відповідайте на кожне питання, обираючи варіант."
        )
        send_question(chat_id, user_id)

    elif callback_data.startswith("ans_"):
        parts = callback_data.split("_")
        theme = parts[1]
        q_index = int(parts[2])
        chosen = int(parts[3])
        user = user_data.get(user_id)
        if not user:
            send_message(chat_id, "Почніть тест заново через /start")
            return

        # Получаем правильный ответ из правильного списка
        if theme == "myth":
            q = QUESTIONS_MYTH[q_index]
        else:
            q = QUESTIONS_ART[q_index]
        
        correct = q["correct"]

        if chosen == correct:
            user["score"] += 1
            reply = "✅ <b>Правильно!</b>"
        else:
            user["wrong"].append(q_index)
            reply = f"❌ <b>Неправильно.</b>\nПравильна відповідь: <b>{q['options'][correct]}</b>"

        send_message(chat_id, reply)

        user["current_q"] += 1
        send_question(chat_id, user_id)

def handle_text(chat_id, text):
    text_lower = text.lower()
    
    # Запуск теста "Мистецтво" по тексту
    if text_lower in ["мистецтво", "мустецтво", "искусство", "art"]:
        user_id = chat_id
        theme = "art"
        questions = QUESTIONS_ART.copy()
        random.shuffle(questions)
        theme_name = "Мистецтво"
        emoji = "🎨"

        user_data[user_id] = {
            "theme": theme,
            "questions": questions,
            "current_q": 0,
            "score": 0,
            "wrong": [],
            "total": len(questions)
        }

        send_message(
            chat_id,
            f"{emoji} <b>Розпочинаємо тест {theme_name}!</b>\n"
            f"Всього запитань: {len(questions)}.\n\n"
            "Готові? Відповідайте на кожне питання, обираючи варіант."
        )
        send_question(chat_id, user_id)
    
    # Запуск теста "Міфи" по тексту
    elif text_lower in ["міфи", "мифы", "myth"]:
        user_id = chat_id
        theme = "myth"
        questions = QUESTIONS_MYTH.copy()
        random.shuffle(questions)
        theme_name = "Міфи"
        emoji = "🏛️"

        user_data[user_id] = {
            "theme": theme,
            "questions": questions,
            "current_q": 0,
            "score": 0,
            "wrong": [],
            "total": len(questions)
        }

        send_message(
            chat_id,
            f"{emoji} <b>Розпочинаємо тест {theme_name}!</b>\n"
            f"Всього запитань: {len(questions)}.\n\n"
            "Готові? Відповідайте на кожне питання, обираючи варіант."
        )
        send_question(chat_id, user_id)
    
    else:
        send_message(
            chat_id,
            "❓ Я не розумію цю команду.\n"
            "Натисніть /start, щоб вибрати тему тесту.\n"
            "Або просто напишіть: <b>Міфи</b> або <b>Мистецтво</b>"
        )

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
    return "Bot is running with polling!"

@app.route("/health", methods=["GET"])
def health():
    return "OK"

# ===== ЗАПУСК =====
if __name__ == "__main__":
    poll_thread = threading.Thread(target=poll_updates, daemon=True)
    poll_thread.start()
    
    port = int(os.environ.get("PORT", 5000))
    logging.info(f"Starting Flask on port {port}")
    app.run(host="0.0.0.0", port=port)
