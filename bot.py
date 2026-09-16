import os
import random
import json
import logging
import time
import threading
from datetime import datetime
from flask import Flask, request, jsonify
import requests

logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise ValueError("Не задана переменная BOT_TOKEN")

API_URL = f"https://api.telegram.org/bot{TOKEN}"
app = Flask(__name__)

# ===== SUPABASE ЧЕРЕЗ REST API =====
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    logging.warning("⚠️ SUPABASE_URL or SUPABASE_KEY not set!")
else:
    logging.info("✅ Supabase configured")

def supabase_headers():
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation"
    }

def get_user(user_id: str):
    try:
        url = f"{SUPABASE_URL}/rest/v1/users?user_id=eq.{user_id}&select=*"
        response = requests.get(url, headers=supabase_headers(), timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data and len(data) > 0:
                return data[0]
        return None
    except Exception as e:
        logging.error(f"Error get_user: {e}")
        return None

def create_user(user_id: str, first_name: str, last_name: str):
    try:
        url = f"{SUPABASE_URL}/rest/v1/users"
        data = {
            "user_id": user_id,
            "first_name": first_name,
            "last_name": last_name,
            "points": 0, "best_score": 0, "total_tests": 0, "perfect_tests": 0
        }
        response = requests.post(url, headers=supabase_headers(), json=data, timeout=10)
        if response.status_code in [200, 201]:
            result = response.json()
            return result[0] if result else None
        return None
    except Exception as e:
        logging.error(f"Error create_user: {e}")
        return None

def update_user(user_id: str, updates: dict):
    try:
        url = f"{SUPABASE_URL}/rest/v1/users?user_id=eq.{user_id}"
        updates["updated_at"] = datetime.now().isoformat()
        response = requests.patch(url, headers=supabase_headers(), json=updates, timeout=10)
        if response.status_code in [200, 204]:
            result = response.json() if response.text else []
            return result[0] if result else None
        return None
    except Exception as e:
        logging.error(f"Error update_user: {e}")
        return None

def get_top_users(limit: int = 10):
    try:
        url = f"{SUPABASE_URL}/rest/v1/users?select=*&order=points.desc&limit={limit}"
        response = requests.get(url, headers=supabase_headers(), timeout=10)
        if response.status_code == 200:
            return response.json()
        return []
    except Exception as e:
        logging.error(f"Error get_top_users: {e}")
        return []

# ===== СЛОВА ДЛЯ ТЕСТА ПО СУФФИКСАМ =====
SUFFIX_WORDS = [
    # ===== -ов- =====
    {"word": "казк___ий", "correct": "ов", "hint": "казковий"},
    {"word": "верб___ий", "correct": "ов", "hint": "вербовий"},
    {"word": "дощ___ий", "correct": "ов", "hint": "дощовий"},
    {"word": "нуль___ий", "correct": "ов", "hint": "нульовий"},
    {"word": "поль___ий", "correct": "ов", "hint": "польовий"},
    {"word": "куль___ий", "correct": "ов", "hint": "кульовий"},
    {"word": "бой___ий", "correct": "ов", "hint": "бойовий"},
    {"word": "гай___ий", "correct": "ов", "hint": "гайовий"},
    {"word": "край___ий", "correct": "ов", "hint": "крайовий"},
    {"word": "палац___ий", "correct": "ов", "hint": "палацовий"},
    {"word": "святк___ий", "correct": "ов", "hint": "святковий"},
    {"word": "служб___ий", "correct": "ов", "hint": "службовий"},
    {"word": "грош___ий", "correct": "ов", "hint": "грошовий"},
    {"word": "бірж___ий", "correct": "ов", "hint": "біржовий"},
    {"word": "реч___ий", "correct": "ов", "hint": "речовий"},
    {"word": "варт___ий", "correct": "ов", "hint": "вартовий"},
    {"word": "борт___ий", "correct": "ов", "hint": "бортовий"},
    {"word": "тип___ий", "correct": "ов", "hint": "типовий"},
    {"word": "клен___ий", "correct": "ов", "hint": "кленовий"},
    {"word": "дуб___ий", "correct": "ов", "hint": "дубовий"},
    {"word": "ліс___ий", "correct": "ов", "hint": "лісовий"},
    {"word": "сад___ий", "correct": "ов", "hint": "садовий"},
    {"word": "мед___ий", "correct": "ов", "hint": "медовий"},
    {"word": "льод___ий", "correct": "ов", "hint": "льодовий"},
    {"word": "папер___ий", "correct": "ов", "hint": "паперовий"},
    {"word": "шовк___ий", "correct": "ов", "hint": "шовковий"},

    # ===== -ев- =====
    {"word": "липн___ий", "correct": "ев", "hint": "липневий"},
    {"word": "груш___ий", "correct": "ев", "hint": "грушевий"},
    {"word": "овоч___ий", "correct": "ев", "hint": "овочевий"},
    {"word": "криц___ий", "correct": "ев", "hint": "крицевий"},
    {"word": "вересн___ий", "correct": "ев", "hint": "вересневий"},
    {"word": "січн___ий", "correct": "ев", "hint": "січневий"},
    {"word": "борщ___ий", "correct": "ев", "hint": "борщевий"},
    {"word": "плющ___ий", "correct": "ев", "hint": "плющевий"},
    {"word": "ситц___ий", "correct": "ев", "hint": "ситцевий"},
    {"word": "помаранч___ий", "correct": "ев", "hint": "помаранчевий"},
    {"word": "кварц___ий", "correct": "ев", "hint": "кварцевий"},
    {"word": "грош___ий", "correct": "ев", "hint": "грошевий"},
    {"word": "дощ___ий", "correct": "ев", "hint": "дощевий"},

    # ===== -єв- (после н, т, й, апострофа, голосних) =====
    {"word": "насін___ий", "correct": "єв", "hint": "насіннєвий"},
    {"word": "понят___ий", "correct": "єв", "hint": "поняттєвий"},
    {"word": "калі___ий", "correct": "єв", "hint": "калієвий"},
    {"word": "алюміні___ий", "correct": "єв", "hint": "алюмінієвий"},
    {"word": "жит___ий", "correct": "єв", "hint": "життєвий"},
    {"word": "ді___ий", "correct": "єв", "hint": "дієвий"},
    {"word": "сут___ий", "correct": "єв", "hint": "суттєвий"},
    {"word": "знанн___ий", "correct": "єв", "hint": "знаннєвий"},
    {"word": "вмінн___ий", "correct": "єв", "hint": "вміннєвий"},

    # ===== -ичн- (после д, т, з, с, ц, ч, ш, ж, р) =====
    {"word": "математ___ий", "correct": "ичн", "hint": "математичний"},
    {"word": "муз___ий", "correct": "ичн", "hint": "музичний"},
    {"word": "клас___ий", "correct": "ичн", "hint": "класичний"},
    {"word": "романт___ий", "correct": "ичн", "hint": "романтичний"},
    {"word": "категор___ий", "correct": "ичн", "hint": "категоричний"},
    {"word": "гімназ___ий", "correct": "ичн", "hint": "гімназичний"},
    {"word": "терапевт___ий", "correct": "ичн", "hint": "терапевтичний"},
    {"word": "практ___ий", "correct": "ичн", "hint": "практичний"},
    {"word": "геометр___ий", "correct": "ичн", "hint": "геометричний"},
    {"word": "фіз___ий", "correct": "ичн", "hint": "фізичний"},
    {"word": "хрон___ий", "correct": "ичн", "hint": "хронічний"},
    {"word": "симпат___ий", "correct": "ичн", "hint": "симпатичний"},
    {"word": "артист___ий", "correct": "ичн", "hint": "артистичний"},
    {"word": "енергет___ий", "correct": "ичн", "hint": "енергетичний"},
    {"word": "драмат___ий", "correct": "ичн", "hint": "драматичний"},
    {"word": "істор___ий", "correct": "ичн", "hint": "історичний"},

    # ===== -ічн- (после б, в, г, ґ, к, л, м, н, п, ф, х) =====
    {"word": "академ___ий", "correct": "ічн", "hint": "академічний"},
    {"word": "еп___ий", "correct": "ічн", "hint": "епічний"},
    {"word": "ідил___ий", "correct": "ічн", "hint": "ідилічний"},
    {"word": "хім___ий", "correct": "ічн", "hint": "хімічний"},
    {"word": "фізіолог___ий", "correct": "ічн", "hint": "фізіологічний"},
    {"word": "цикл___ий", "correct": "ічн", "hint": "циклічний"},
    {"word": "біолог___ий", "correct": "ічн", "hint": "біологічний"},
    {"word": "лог___ий", "correct": "ічн", "hint": "логічний"},
    {"word": "орфограф___ий", "correct": "ічн", "hint": "орфографічний"},
    {"word": "алгебра___ий", "correct": "ічн", "hint": "алгебраїчний"},
    {"word": "граф___ий", "correct": "ічн", "hint": "графічний"},
    {"word": "географ___ий", "correct": "ічн", "hint": "географічний"},
    {"word": "біограф___ий", "correct": "ічн", "hint": "біографічний"},
    {"word": "косм___ий", "correct": "ічн", "hint": "космічний"},
    {"word": "техн___ий", "correct": "ічн", "hint": "технічний"},

    # ===== -ин- (присвійні, після приголосних) =====
    {"word": "мам___", "correct": "ин", "hint": "мамин"},
    {"word": "сестр___", "correct": "ин", "hint": "сестрин"},
    {"word": "баб___", "correct": "ин", "hint": "бабин"},
    {"word": "свекруш___", "correct": "ин", "hint": "свекрушин"},
    {"word": "Катр___", "correct": "ин", "hint": "Катрин"},
    {"word": "Марус___", "correct": "ин", "hint": "Марусин"},
    {"word": "тет___", "correct": "ин", "hint": "тетин"},
    {"word": "тіт___", "correct": "ин", "hint": "тітин"},
    {"word": "дяд___", "correct": "ин", "hint": "дядин"},
    {"word": "брат___", "correct": "ин", "hint": "братин"},
    {"word": "доч___", "correct": "ин", "hint": "дочин"},
    {"word": "Наст___", "correct": "ин", "hint": "Настин"},
    {"word": "Оксан___", "correct": "ин", "hint": "Оксанин"},
    {"word": "Ганн___", "correct": "ин", "hint": "Ганнин"},
    {"word": "Вал___", "correct": "ин", "hint": "Валин"},
    {"word": "Ол___", "correct": "ин", "hint": "Олин"},

    # Притяжательные от названий животных (тоже -ин-, но с -ий)
    {"word": "орл___ий", "correct": "ин", "hint": "орлиний"},
    {"word": "сов___ий", "correct": "ин", "hint": "совиний"},
    {"word": "бджол___ий", "correct": "ин", "hint": "бджолиний"},
    {"word": "голуб___ий", "correct": "ин", "hint": "голубиний"},
    {"word": "лебед___ий", "correct": "ин", "hint": "лебединий"},
    {"word": "гус___ий", "correct": "ин", "hint": "гусиний"},
    {"word": "кач___ий", "correct": "ин", "hint": "качиний"},
    {"word": "тетер___ий", "correct": "ин", "hint": "тетериний"},
    {"word": "жаб___ий", "correct": "ин", "hint": "жабиний"},

    # ===== -їн- (после голосних и апострофа) =====
    {"word": "Марі__н", "correct": "їн", "hint": "Маріїн"},
    {"word": "Софі__н", "correct": "їн", "hint": "Софіїн"},
    {"word": "Наталі__н", "correct": "їн", "hint": "Наталіїн"},
    {"word": "Ліді__н", "correct": "їн", "hint": "Лідіїн"},
    {"word": "Марі__", "correct": "їн", "hint": "Маріїн"},
    {"word": "Софі__", "correct": "їн", "hint": "Софіїн"},
    {"word": "Марі__ий", "correct": "їн", "hint": "Маріїний"},
    {"word": "змі__ий", "correct": "їн", "hint": "зміїний"},
    {"word": "солов'__ий", "correct": "їн", "hint": "солов'їний"},
]

# ===== ХРАНИЛИЩЕ СЕССИЙ =====
user_data = {}

# ===== ФУНКЦИИ =====
def send_message(chat_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup)
    try:
        return requests.post(f"{API_URL}/sendMessage", json=payload, timeout=10).json()
    except Exception as e:
        logging.error(f"Error sending message: {e}")
        return None

def edit_message(chat_id, message_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup)
    try:
        return requests.post(f"{API_URL}/editMessageText", json=payload, timeout=10).json()
    except Exception as e:
        logging.error(f"Error editing message: {e}")
        return None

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

def get_ukr_mova_themes_keyboard():
    return {
        "inline_keyboard": [
            [{"text": "✍️ Суфікси -ов-, -ев-, -єв-", "callback_data": "theme_suffixes"}],
            [{"text": "🔙 Назад до предметів", "callback_data": "back_to_subjects"}]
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

def get_back_keyboard():
    return {"inline_keyboard": [[{"text": "🔙 Назад до предметів", "callback_data": "back_to_subjects"}]]}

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
    send_message(chat_id, "👋 <b>Вітаю в боті-помічнику для 6 класу!</b>\n\n"
                          "Перед початком роботи потрібно зареєструватися.\n\n"
                          "📝 <b>Введіть ваше ім'я:</b>")

def ask_surname(chat_id, first_name):
    user_data[chat_id]["first_name"] = first_name
    user_data[chat_id]["state"] = "reg_surname"
    send_message(chat_id, f"✅ Ім'я: <b>{first_name}</b>\n\n📝 <b>Тепер введіть ваше прізвище:</b>")

def complete_registration(chat_id, last_name):
    user_id = str(chat_id)
    user = user_data.get(chat_id, {})
    first_name = user.get("first_name", "")
    create_user(user_id, first_name, last_name)
    user_data[chat_id] = {"state": "subjects"}
    send_message(chat_id, f"🎉 <b>Реєстрація завершена!</b>\n\n"
                          f"👤 {first_name} {last_name}\n\n"
                          f"Тепер оберіть предмет:",
                 get_subject_keyboard())

# ===== ГЛАВНОЕ МЕНЮ =====
def start(chat_id):
    user_id = str(chat_id)
    user = get_user(user_id)
    if user:
        user_data[chat_id] = {"state": "subjects"}
        send_message(chat_id,
                     f"👋 З поверненням, <b>{user['first_name']} {user['last_name']}</b>!\n\n"
                     f"⭐ Ваші очки: <b>{user.get('points', 0)}</b>\n\n"
                     f"Оберіть предмет:",
                     get_subject_keyboard())
    else:
        ask_name(chat_id)

# ===== ОБРАБОТЧИКИ =====
def handle_subject(chat_id, subject):
    user_data[chat_id]["subject"] = subject
    user_data[chat_id]["state"] = "themes"
    
    if subject == "ukr_mova":
        send_message(chat_id, "🇺🇦 <b>Українська мова</b>\n\nОберіть тему:",
                     get_ukr_mova_themes_keyboard())
    elif subject == "zarlit":
        send_message(chat_id, "🌍 <b>Зарубіжна література</b>\n\nОберіть тему:",
                     get_zarlit_themes_keyboard())
    elif subject == "ukr_lit":
        send_message(chat_id, "📚 <b>Українська література</b>\n\nОберіть тему:",
                     get_ukr_lit_themes_keyboard())

# ===== ТЕСТ ПО СУФФИКСАМ =====
def start_suffix_test(chat_id):
    user_data[chat_id]["state"] = "suffix_testing"
    
    questions = random.sample(SUFFIX_WORDS, min(10, len(SUFFIX_WORDS)))
    
    user_data[chat_id]["suffix_questions"] = questions
    user_data[chat_id]["suffix_current_q"] = 0
    user_data[chat_id]["suffix_score"] = 0
    user_data[chat_id]["suffix_wrong"] = []
    user_data[chat_id]["suffix_total"] = len(questions)
    
    send_message(chat_id, f"✍️ <b>Тест: Правопис суфіксів</b>\n\n"
                          f"Всього запитань: {len(questions)}.\n\n"
                          "Я пишу слово з пропуском, а ви пишете правильний суфікс.\n\n"
                          "Наприклад: <code>Насінн__ий</code> → <code>єв</code>")
    send_suffix_question(chat_id)

def send_suffix_question(chat_id):
    user = user_data.get(chat_id)
    if not user:
        return
    
    q_index = user["suffix_current_q"]
    total = user["suffix_total"]
    
    if q_index >= total:
        show_suffix_results(chat_id)
        return
    
    q = user["suffix_questions"][q_index]
    text = (f"📌 <b>Питання {q_index+1} з {total}</b>\n\n"
            f"Твоє слово: <b>{q['word']}</b>\n\n"
            f"Який суфікс потрібно написати?")
    send_message(chat_id, text)

def show_suffix_results(chat_id):
    user = user_data.get(chat_id)
    if not user:
        return
    
    total = user["suffix_total"]
    score = user["suffix_score"]
    wrong = user["suffix_wrong"]
    
    points_earned = 0
    if score == total:
        points_earned = 1
        points_msg = "\n⭐ <b>+1 очко за ідеальний тест!</b>"
    else:
        points_msg = ""
    
    user_id = str(chat_id)
    db_user = get_user(user_id)
    if db_user:
        updates = {}
        if score > db_user.get("best_score", 0):
            updates["best_score"] = score
        updates["total_tests"] = db_user.get("total_tests", 0) + 1
        if score == total:
            updates["points"] = db_user.get("points", 0) + points_earned
            updates["perfect_tests"] = db_user.get("perfect_tests", 0) + 1
        if updates:
            update_user(user_id, updates)
    
    text = f"🏁 <b>Тест завершено!</b>\n\n"
    text += f"🔹 Правильних відповідей: <b>{score} з {total}</b>\n"
    text += points_msg
    
    if wrong:
        text += f"\n🔹 Помилок: <b>{len(wrong)}</b>\n\n📖 <b>Розбір помилок:</b>\n"
        for item in wrong:
            text += f"• <b>{item['word']}</b> → правильно: <code>{item['correct']}</code> ({item['hint']})\n"
    
    send_message(chat_id, text)
    send_message(chat_id, "🏆 Хочете побачити топ-10?", get_top_keyboard())

def handle_suffix_answer(chat_id, text):
    user = user_data.get(chat_id)
    if not user:
        return
    
    q_index = user["suffix_current_q"]
    q = user["suffix_questions"][q_index]
    
    answer = text.strip().lower()
    correct = q["correct"].lower()
    
    if answer == correct:
        user["suffix_score"] += 1
        reply = "✅ <b>Правильно!</b>"
    else:
        user["suffix_wrong"].append({
            "word": q["word"],
            "correct": q["correct"],
            "hint": q["hint"]
        })
        reply = f"❌ <b>Неправильно.</b>\nПравильна відповідь: <b>{q['correct']}</b> ({q['hint']})"
    
    send_message(chat_id, reply)
    
    user["suffix_current_q"] += 1
    send_suffix_question(chat_id)

# ===== СТАРЫЕ ТЕСТЫ =====
QUESTIONS_MYTH = [
    {"question": "Що означає слово «міф» у перекладі з грецької?",
     "options": ["А) Казка", "Б) Переказ, оповідь", "В) Легенда", "Г) Пісня"], "correct": 1},
    {"question": "Як відрізняються міфи від казок?",
     "options": ["А) Міфи — це вигадка, а казки — реальність",
                 "Б) Казки пояснюють природу, а міфи — ні",
                 "В) Міфи сприймали як реальність, казки — як вигадку",
                 "Г) Немає відмінностей"], "correct": 2},
    {"question": "Яка з груп НЕ належить до основних груп міфів за тематикою?",
     "options": ["А) Міфи про творення світу", "Б) Міфи про походження рослин і тварин",
                 "В) Міфи про сучасні технології", "Г) Календарні міфи"], "correct": 2},
    {"question": "На кого перетворилася Арахна в грецькому міфі?",
     "options": ["А) На квітку", "Б) На дерево", "В) На павука", "Г) На птаха"], "correct": 2},
    {"question": "У міфах якого народу тварини походять від людей?",
     "options": ["А) Єгиптян", "Б) Греків", "В) Австралійців", "Г) Римлян"], "correct": 2},
    {"question": "З чого, згідно з міфами, могли створити перших людей? (Обери зайве)",
     "options": ["А) З плодів рослин", "Б) З глини", "В) З дерева", "Г) З металу"], "correct": 3},
    {"question": "Який бог у єгиптян пов'язаний зі зміною пір року?",
     "options": ["А) Арес", "Б) Озіріс", "В) Марс", "Г) Одін"], "correct": 1},
    {"question": "Хто така Дянь-му?",
     "options": ["А) Богиня світанку", "Б) Богиня блискавки", "В) Богиня війни", "Г) Богиня кохання"], "correct": 1},
    {"question": "Який бог війни в германо-скандинавській міфології?",
     "options": ["А) Ту", "Б) Марс", "В) Одін", "Г) Арес"], "correct": 2},
    {"question": "Чому міфи виникали в первісному суспільстві?",
     "options": ["А) Для розваги", "Б) Щоб пояснити явища природи",
                 "В) Щоб записати історію", "Г) Щоб вигадати богів"], "correct": 1}
]

QUESTIONS_ART = [
    {"question": "Що дарує людям мистецтво?", "options": ["А) Практичну користь", "Б) Естетичне задоволення", "В) Наукові знання", "Г) Матеріальні блага"], "correct": 1},
    {"question": "Чим митці відрізняються від науковців?", "options": ["А) Вони точно фіксують факти", "Б) Вони копіюють реальність", "В) Вони не мають на меті точно фіксувати факти", "Г) Вони використовують тільки цифри"], "correct": 2},
    {"question": "Що є основою будь-якого виду мистецтва?", "options": ["А) Фарби", "Б) Художні образи", "В) Мармур", "Г) Слова"], "correct": 1},
    {"question": "Які засоби творення образів у літературі?", "options": ["А) Мелодія і ритм", "Б) Фарби", "В) Слово", "Г) Рухи тіла"], "correct": 2},
    {"question": "За допомогою чого письменники зображують життя?", "options": ["А) Фарб", "Б) Глини", "В) Слів", "Г) Звуків"], "correct": 2},
    {"question": "Що постійно змінюється в літературних творах?", "options": ["А) Розмір твору", "Б) Картини життя", "В) Матеріал", "Г) Колір"], "correct": 1},
    {"question": "З чим порівнюється література за здатністю показувати змінні картини?", "options": ["А) З живописом", "Б) З музикою", "В) З кінематографом", "Г) З архітектурою"], "correct": 2},
    {"question": "Що виникає в нашій свідомості під час читання?", "options": ["А) Готові образи", "Б) Образи лише в уяві", "В) Звуки", "Г) Запахи"], "correct": 1},
    {"question": "Коли термін «література» почали широко використовувати?", "options": ["А) У XVII столітті", "Б) У XVIII столітті", "В) У XIX столітті", "Г) У XX столітті"], "correct": 1},
    {"question": "Що таке художній образ?", "options": ["А) Точна копія реальності", "Б) Творче відображення явища", "В) Словесний опис фактів", "Г) Геометрична фігура"], "correct": 1}
]

QUESTIONS_PROMETHEUS = [
    {"question": "Хто такий Прометей?", "options": ["А) Бог війни", "Б) Титан, захисник людського роду", "В) Бог моря", "Г) Цар богів"], "correct": 1},
    {"question": "Хто був батьком Прометея?", "options": ["А) Зевс", "Б) Кронос", "В) Япет", "Г) Гефест"], "correct": 2},
    {"question": "Що зробив Прометей для людей?", "options": ["А) Побудував храм", "Б) Викрав вогонь", "В) Навчив воювати", "Г) Створив богів"], "correct": 1},
    {"question": "Хто прикував Прометея до скелі?", "options": ["А) Зевс", "Б) Гефест", "В) Гермес", "Г) Арес"], "correct": 1},
    {"question": "Який птах клював печінку Прометея?", "options": ["А) Орел", "Б) Яструб", "В) Ворон", "Г) Сокіл"], "correct": 0},
    {"question": "Хто звільнив Прометея?", "options": ["А) Зевс", "Б) Геракл", "В) Гермес", "Г) Афіна"], "correct": 1},
    {"question": "Як Геракл звільнив Прометея?", "options": ["А) Попросив Зевса", "Б) Розбив кайдани і вбив орла", "В) Обманув Гефеста", "Г) Викрав ключі"], "correct": 1},
    {"question": "Що Прометей дав людям, крім вогню?", "options": ["А) Зброю", "Б) Знання, ремесла", "В) Гроші", "Г) Землю"], "correct": 1},
    {"question": "Хто був дружиною Прометея?", "options": ["А) Гея", "Б) Пандора", "В) Клімена", "Г) Афіна"], "correct": 2},
    {"question": "Як довго Прометей був прикутий?", "options": ["А) 100 років", "Б) 1000 років", "В) Багато віків", "Г) 10 років"], "correct": 2}
]

QUESTIONS_RITUAL = [
    {"question": "Що таке русальні пісні?", "options": ["А) Обрядові пісні русального тижня", "Б) Пісні про врожай", "В) Колискові", "Г) Веснянки"], "correct": 0},
    {"question": "Що таке анафора?", "options": ["А) Повторення в кінці строфи", "Б) Єдиноначаток", "В) Протиставлення", "Г) Перебільшення"], "correct": 1},
    {"question": "Що таке купальські пісні?", "options": ["А) Пісні свята Купала", "Б) Пісні про зиму", "В) Колискові", "Г) Веснянки"], "correct": 0},
    {"question": "Що таке рефрен?", "options": ["А) Повторення в кінці строфи", "Б) Єдиноначаток", "В) Протиставлення", "Г) Перебільшення"], "correct": 0},
    {"question": "Що таке жниварські пісні?", "options": ["А) Пісні про врожай", "Б) Пісні під час жнив", "В) Колискові", "Г) Веснянки"], "correct": 1},
    {"question": "Що таке колядки?", "options": ["А) Пісні про врожай", "Б) Пісні на Різдво", "В) Колискові", "Г) Веснянки"], "correct": 1},
    {"question": "Що таке щедрівки?", "options": ["А) Пісні про врожай", "Б) Пісні на Щедрий вечір", "В) Колискові", "Г) Веснянки"], "correct": 1},
    {"question": "Яка пісня у фільмі «Сам удома»?", "options": ["А) «Щедрик»", "Б) «Колядка»", "В) «Веснянка»", "Г) «Купальська»"], "correct": 0},
    {"question": "Що таке веснянки?", "options": ["А) Пісні про врожай", "Б) Пісні, що закликають весну", "В) Колискові", "Г) Купальські"], "correct": 1},
    {"question": "Що таке колискові пісні?", "options": ["А) Пісні про врожай", "Б) Пісні, що закликають весну", "В) Пісні для присипляння дитини", "Г) Купальські"], "correct": 2}
]

# ===== ЗАПУСК ТЕСТОВ =====
def start_test(chat_id, theme):
    user_data[chat_id]["theme"] = theme
    user_data[chat_id]["state"] = "testing"
    
    if theme == "myth":
        questions = QUESTIONS_MYTH.copy(); theme_name = "Міфи"; emoji = "🏛️"
    elif theme == "art":
        questions = QUESTIONS_ART.copy(); theme_name = "Мистецтво"; emoji = "🎨"
    elif theme == "prometheus":
        questions = QUESTIONS_PROMETHEUS.copy(); theme_name = "Міфи про Прометея"; emoji = "🔥"
    else:
        questions = QUESTIONS_RITUAL.copy(); theme_name = "Календарно-обрядові пісні"; emoji = "🎵"
    
    random.shuffle(questions)
    user_data[chat_id]["questions"] = questions
    user_data[chat_id]["current_q"] = 0
    user_data[chat_id]["score"] = 0
    user_data[chat_id]["wrong"] = []
    user_data[chat_id]["total"] = len(questions)
    user_data[chat_id]["had_mistakes"] = False
    
    send_message(chat_id, f"{emoji} <b>Розпочинаємо тест {theme_name}!</b>\n"
                          f"Всього запитань: {len(questions)}.\n\n"
                          "Готові?")
    send_question(chat_id)

def send_question(chat_id):
    user = user_data.get(chat_id)
    if not user:
        return
    q_index = user["current_q"]
    total = user["total"]
    if q_index >= total:
        show_results(chat_id)
        return
    theme = user["theme"]
    if theme == "myth":
        q_list = QUESTIONS_MYTH
    elif theme == "art":
        q_list = QUESTIONS_ART
    elif theme == "prometheus":
        q_list = QUESTIONS_PROMETHEUS
    else:
        q_list = QUESTIONS_RITUAL
    
    q = q_list[q_index]
    text = f"📌 <b>Питання {q_index+1} з {total}</b>\n{q['question']}\n\nОберіть відповідь:"
    options = q["options"]
    keyboard = [[{"text": opt, "callback_data": f"ans_{theme}_{q_index}_{i}"}] for i, opt in enumerate(options)]
    send_message(chat_id, text, {"inline_keyboard": keyboard})

def show_results(chat_id):
    user = user_data.get(chat_id)
    if not user: return
    total = user["total"]; score = user["score"]; wrong = user["wrong"]
    theme = user["theme"]
    
    points_earned = 0
    points_msg = ""
    if score == total and not user.get("had_mistakes", False):
        points_earned = 1
        points_msg = "\n⭐ <b>+1 очко за ідеальний тест!</b>"
    elif score == total:
        points_msg = "\n😔 Очки не нараховано (були помилки)."
    
    user_id = str(chat_id)
    db_user = get_user(user_id)
    if db_user:
        updates = {}
        if score > db_user.get("best_score", 0):
            updates["best_score"] = score
        updates["total_tests"] = db_user.get("total_tests", 0) + 1
        if score == total and not user.get("had_mistakes", False):
            updates["points"] = db_user.get("points", 0) + points_earned
            updates["perfect_tests"] = db_user.get("perfect_tests", 0) + 1
        if updates:
            update_user(user_id, updates)
    
    text = f"🏁 <b>Тест завершено!</b>\n\n"
    text += f"🔹 Правильних: <b>{score} з {total}</b>\n"
    text += points_msg
    
    if wrong:
        text += f"\n🔹 Помилок: <b>{len(wrong)}</b>\n\n📖 <b>Розбір:</b>\n"
        for idx in wrong:
            if theme == "myth": q = QUESTIONS_MYTH[idx]
            elif theme == "art": q = QUESTIONS_ART[idx]
            elif theme == "prometheus": q = QUESTIONS_PROMETHEUS[idx]
            else: q = QUESTIONS_RITUAL[idx]
            text += f"• {q['question']}\n  ✅ {q['options'][q['correct']]}\n"
    
    send_message(chat_id, text)
    send_message(chat_id, "🏆 Показати топ-10?", get_top_keyboard())

def show_top(chat_id, message_id=None):
    top_users = get_top_users(10)
    if not top_users:
        text = "🏆 <b>Топ-10 гравців</b>\n\nПоки що ніхто не проходив тести."
    else:
        text = "🏆 <b>Топ-10 гравців</b>\n\n"
        medals = ["🥇", "🥈", "🥉"]
        for i, user in enumerate(top_users, 1):
            prefix = medals[i-1] if i <= 3 else f"{i}."
            name = f"{user.get('first_name', '?')} {user.get('last_name', '?')}"
            points = user.get("points", 0)
            text += f"{prefix} <b>{name}</b> — ⭐ {points} очок\n"
    if message_id:
        edit_message(chat_id, message_id, text, get_back_keyboard())
    else:
        send_message(chat_id, text, get_back_keyboard())

# ===== ОБРАБОТКА CALLBACK =====
def handle_callback(chat_id, message_id, callback_data):
    if callback_data == "back_to_subjects":
        user_data[chat_id] = {"state": "subjects"}
        edit_message(chat_id, message_id, "👋 Оберіть предмет:", get_subject_keyboard())
    elif callback_data == "show_top":
        show_top(chat_id, message_id)
    elif callback_data.startswith("sub_"):
        handle_subject(chat_id, callback_data[4:])
    elif callback_data == "theme_suffixes":
        start_suffix_test(chat_id)
    elif callback_data.startswith("theme_"):
        start_test(chat_id, callback_data.split("_")[1])
    elif callback_data.startswith("ans_"):
        parts = callback_data.split("_")
        theme = parts[1]; q_index = int(parts[2]); chosen = int(parts[3])
        user = user_data.get(chat_id)
        if not user: return
        if theme == "myth": q = QUESTIONS_MYTH[q_index]
        elif theme == "art": q = QUESTIONS_ART[q_index]
        elif theme == "prometheus": q = QUESTIONS_PROMETHEUS[q_index]
        else: q = QUESTIONS_RITUAL[q_index]
        correct = q["correct"]
        if chosen == correct:
            user["score"] += 1
            reply = "✅ <b>Правильно!</b>"
        else:
            user["wrong"].append(q_index)
            user["had_mistakes"] = True
            reply = f"❌ <b>Неправильно.</b>\nПравильна відповідь: <b>{q['options'][correct]}</b>"
        send_message(chat_id, reply)
        user["current_q"] += 1
        send_question(chat_id)

# ===== ОБРАБОТКА ТЕКСТА =====
def handle_text(chat_id, text):
    user = user_data.get(chat_id, {})
    state = user.get("state", "")
    
    if state == "reg_name":
        if len(text) < 2 or len(text) > 50:
            send_message(chat_id, "❌ Ім'я має бути від 2 до 50 символів:")
            return
        ask_surname(chat_id, text.strip())
    elif state == "reg_surname":
        if len(text) < 2 or len(text) > 50:
            send_message(chat_id, "❌ Прізвище має бути від 2 до 50 символів:")
            return
        complete_registration(chat_id, text.strip())
    elif state == "suffix_testing":
        handle_suffix_answer(chat_id, text)
    else:
        send_message(chat_id, "❓ Використовуйте кнопки. /start — почати заново.")

# ===== ПИНГ 24/7 =====
def keep_alive():
    time.sleep(60)
    while True:
        try:
            url = os.environ.get("RENDER_EXTERNAL_URL", "http://localhost:5000")
            requests.get(f"{url}/ping", timeout=10)
        except Exception:
            pass
        time.sleep(300)

# ===== ПОЛЛИНГ =====
last_update_id = 0

def poll_updates():
    global last_update_id
    while True:
        try:
            params = {"timeout": 30, "allowed_updates": ["message", "callback_query"]}
            if last_update_id:
                params["offset"] = last_update_id + 1
            response = requests.get(f"{API_URL}/getUpdates", params=params, timeout=35)
            if response.status_code != 200:
                time.sleep(5); continue
            data = response.json()
            if not data.get("ok"):
                time.sleep(5); continue
            for update in data.get("result", []):
                last_update_id = update["update_id"]
                if "message" in update:
                    msg = update["message"]; chat_id = msg["chat"]["id"]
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
                    requests.post(f"{API_URL}/answerCallbackQuery",
                                  json={"callback_query_id": callback["id"]})
                    handle_callback(chat_id, message_id, callback_data)
        except Exception as e:
            logging.error(f"Error in polling loop: {e}")
            time.sleep(5)

# ===== FLASK =====
@app.route("/", methods=["GET"])
def index(): return "Bot is running!"
@app.route("/ping", methods=["GET"])
def ping(): return "Pong!", 200
@app.route("/health", methods=["GET"])
def health(): return "OK", 200

# ===== ЗАПУСК =====
if __name__ == "__main__":
    threading.Thread(target=keep_alive, daemon=True).start()
    threading.Thread(target=poll_updates, daemon=True).start()
    port = int(os.environ.get("PORT", 5000))
    logging.info(f"Starting Flask on port {port}")
    app.run(host="0.0.0.0", port=port)
