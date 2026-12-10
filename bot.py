
import os
import random
import logging
import hmac
import html
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Update, Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
)

# ================= CONFIG =================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
BASE_URL = os.getenv("RENDER_EXTERNAL_URL")

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN!")

if not WEBHOOK_SECRET:
    raise RuntimeError("Не задан WEBHOOK_SECRET!")

if not BASE_URL:
    raise RuntimeError("Не задан RENDER_EXTERNAL_URL!")

if not all(c.isalnum() or c in "_-" for c in WEBHOOK_SECRET):
    raise RuntimeError("WEBHOOK_SECRET содержит недопустимые символы!")

PHOTO_PATH = Path(__file__).parent / "menu.png"

if not PHOTO_PATH.exists():
    raise RuntimeError("Не найдена фотография menu.png!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
app = FastAPI()

# ================= BRAWLERS =================

BRAWLERS = {
    "shelly": {
        "name": "Шелли",
        "rarity": "Стартовый",
        "health": 1000,
        "damage": 150,
        "price": 0,
        "description": "Универсальный боец с мощным дробовиком."
    },
    "nita": {
        "name": "Нита",
        "rarity": "Редкий",
        "health": 1200,
        "damage": 130,
        "price": 250,
        "description": "Сильная и выносливая."
    },
    "colt": {
        "name": "Кольт",
        "rarity": "Редкий",
        "health": 850,
        "damage": 190,
        "price": 350,
        "description": "Быстрый стрелок с высоким уроном."
    },
    "bull": {
        "name": "Булл",
        "rarity": "Редкий",
        "health": 1600,
        "damage": 170,
        "price": 450,
        "description": "Настоящий танк ближнего боя."
    },
    "brock": {
        "name": "Брок",
        "rarity": "Сверхредкий",
        "health": 900,
        "damage": 220,
        "price": 600,
        "description": "Наносит большой урон на расстоянии."
    },
    "dynamike": {
        "name": "Динамайк",
        "rarity": "Сверхредкий",
        "health": 950,
        "damage": 200,
        "price": 700,
        "description": "Взрывной специалист."
    },
    "bo": {
        "name": "Бо",
        "rarity": "Эпический",
        "health": 1300,
        "damage": 180,
        "price": 900,
        "description": "Меткий боец с мощными атаками."
    },
    "mortis": {
        "name": "Мортис",
        "rarity": "Мифический",
        "health": 1150,
        "damage": 210,
        "price": 1300,
        "description": "Быстрый охотник ближнего боя."
    },
    "spike": {
        "name": "Спайк",
        "rarity": "Легендарный",
        "health": 1050,
        "damage": 250,
        "price": 1800,
        "description": "Легендарный кактус с огромным уроном."
    }
}

# ================= MODES =================

MODES = {
    "showdown": {
        "name": "Столкновение",
        "enemy_hp": 700,
        "enemy_damage": (55, 100),
        "reward": 8,
        "coins": 20
    },
    "duo": {
        "name": "Дуо",
        "enemy_hp": 1000,
        "enemy_damage": (60, 110),
        "reward": 10,
        "coins": 25
    },
    "3v3": {
        "name": "3 на 3",
        "enemy_hp": 1300,
        "enemy_damage": (70, 120),
        "reward": 12,
        "coins": 30
    },
    "knockout": {
        "name": "Нокаут",
        "enemy_hp": 1500,
        "enemy_damage": (80, 130),
        "reward": 15,
        "coins": 35
    },
    "training": {
        "name": "Тренировка",
        "enemy_hp": 500,
        "enemy_damage": (20, 45),
        "reward": 0,
        "coins": 0
    }
}

# ================= DATA =================

players = {}
battles = {}


def get_player(user):
    if user.id not in players:
        players[user.id] = {
            "name": user.first_name or "Игрок",
            "coins": 500,
            "trophies": 0,
            "wins": 0,
            "losses": 0,
            "battles": 0,
            "owned": ["shelly"],
            "fighter": "shelly",
            "boxes_opened": 0
        }

    players[user.id]["name"] = user.first_name or "Игрок"
    return players[user.id]


def get_brawler(user_id):
    p = players[user_id]
    return BRAWLERS[p["fighter"]]


# ================= KEYBOARDS =================

def main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🎮 Играть", callback_data="play"),
            InlineKeyboardButton(text="🥊 Бойцы", callback_data="fighters")
        ],
        [
            InlineKeyboardButton(text="👤 Профиль", callback_data="profile"),
            InlineKeyboardButton(text="🛒 Магазин", callback_data="shop")
        ],
        [
            InlineKeyboardButton(text="🎁 Ящики", callback_data="boxes"),
            InlineKeyboardButton(text="🏆 Рейтинг", callback_data="rating")
        ]
    ])


def back_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")]
    ])


def mode_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="☠️ Столкновение", callback_data="mode:showdown")],
        [InlineKeyboardButton(text="👥 Дуо", callback_data="mode:duo")],
        [InlineKeyboardButton(text="⚔️ 3 на 3", callback_data="mode:3v3")],
        [InlineKeyboardButton(text="💀 Нокаут", callback_data="mode:knockout")],
        [InlineKeyboardButton(text="🎯 Тренировка", callback_data="mode:training")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")]
    ])


def battle_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚔️ Атаковать", callback_data="battle:attack")],
        [
            InlineKeyboardButton(text="💥 Супер", callback_data="battle:super"),
            InlineKeyboardButton(text="💚 Лечение", callback_data="battle:heal")
        ],
        [InlineKeyboardButton(text="🏳️ Сдаться", callback_data="battle:giveup")]
    ])


def fighters_keyboard(user_id):
    p = players[user_id]
    rows = []

    for key in p["owned"]:
        b = BRAWLERS[key]
        marker = "✅ " if p["fighter"] == key else ""
        rows.append([
            InlineKeyboardButton(
                text=f"{marker}{b['name']}",
                callback_data=f"select:{key}"
            )
        ])

    rows.append([
        InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def shop_keyboard(user_id):
    p = players[user_id]
    rows = []

    for key, b in BRAWLERS.items():
        if key not in p["owned"]:
            rows.append([
                InlineKeyboardButton(
                    text=f"{b['name']} — {b['price']} 🪙",
                    callback_data=f"buy:{key}"
                )
            ])

    rows.append([
        InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def boxes_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Малый ящик — 50 🪙", callback_data="box:small")],
        [InlineKeyboardButton(text="🎁 Большой ящик — 150 🪙", callback_data="box:big")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")]
    ])


# ================= SCREEN SYSTEM =================

async def delete_old_message(message):
    try:
        await message.delete()
    except Exception:
        pass


async def show_photo_screen(message, text, keyboard):
    await delete_old_message(message)
    await bot.send_photo(
        chat_id=message.chat.id,
        photo=FSInputFile(PHOTO_PATH),
        caption=text,
        reply_markup=keyboard
    )


async def show_text_screen(message, text, keyboard):
    await delete_old_message(message)
    await bot.send_message(
        chat_id=message.chat.id,
        text=text,
        reply_markup=keyboard
    )


async def show_main_menu(chat_id, user):
    p = get_player(user)
    await bot.send_photo(
        chat_id=chat_id,
        photo=FSInputFile(PHOTO_PATH),
        caption=(
            f"⭐ VANILLA BRAWL\n\n"
            f"Привет, {html.escape(p['name'])}!\n"
            "Добро пожаловать на арену.\n\n"
            "Выбирай раздел:"
        ),
        reply_markup=main_keyboard()
    )


# ================= START =================

@dp.message(F.text == "/start")
async def start(message: Message):
    get_player(message.from_user)
    await show_main_menu(message.chat.id, message.from_user)


@dp.message()
async def other_messages(message: Message):
    await message.answer("Используй кнопки меню. Для начала напиши /start.")


# ================= MENU =================

@dp.callback_query(F.data == "menu")
async def menu(callback: CallbackQuery):
    await show_main_menu(callback.message.chat.id, callback.from_user)
    await callback.answer()


# ================= PLAY =================

@dp.callback_query(F.data == "play")
async def play(callback: CallbackQuery):
    await show_photo_screen(
        callback.message,
        "🎮 ВЫБОР РЕЖИМА\n\nВыбери режим, в котором хочешь сразиться!",
        mode_keyboard()
    )
    await callback.answer()


# ================= PROFILE =================

@dp.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery):
    p = get_player(callback.from_user)
    b = get_brawler(callback.from_user.id)

    total = p["wins"] + p["losses"]
    winrate = round(p["wins"] / total * 100) if total else 0

    text = (
        "👤 ПРОФИЛЬ ИГРОКА\n\n"
        f"🎮 Игрок: {html.escape(p['name'])}\n"
        f"🆔 ID: {callback.from_user.id}\n\n"
        "📊 СТАТИСТИКА\n"
        f"🏆 Кубки: {p['trophies']}\n"
        f"🪙 Монеты: {p['coins']}\n"
        f"⚔️ Сыграно боёв: {p['battles']}\n"
        f"🥇 Победы: {p['wins']}\n"
        f"💀 Поражения: {p['losses']}\n"
        f"📈 Процент побед: {winrate}%\n\n"
        "🥊 ТВОЙ БРАВЛЕР\n"
        f"{b['name']} — {b['rarity']}\n"
        f"❤️ Здоровье: {b['health']}\n"
        f"⚔️ Урон: {b['damage']}\n\n"
        f"📦 Открыто ящиков: {p['boxes_opened']}\n"
        f"🧩 Бойцов в коллекции: {len(p['owned'])}/{len(BRAWLERS)}"
    )

    await show_photo_screen(
        callback.message, text, back_keyboard()
    )
    await callback.answer()


# ================= FIGHTERS =================

@dp.callback_query(F.data == "fighters")
async def fighters(callback: CallbackQuery):
    p = get_player(callback.from_user)

    text = "🥊 МОИ БРАВЛЕРЫ\n\n"
    text += f"В коллекции: {len(p['owned'])}/{len(BRAWLERS)}\n\n"

    for key in p["owned"]:
        b = BRAWLERS[key]
        marker = "⭐ " if p["fighter"] == key else ""
        text += (
            f"{marker}{b['name']} — {b['rarity']}\n"
            f"❤️ {b['health']} | ⚔️ {b['damage']}\n\n"
        )

    await show_text_screen(
        callback.message,
        text,
        fighters_keyboard(callback.from_user.id)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("select:"))
async def select_fighter(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]

    if key not in BRAWLERS or key not in p["owned"]:
        await callback.answer("Этот боец ещё не открыт!", show_alert=True)
        return

    p["fighter"] = key
    b = BRAWLERS[key]

    await show_text_screen(
        callback.message,
        f"✅ Выбран бравлер: {b['name']}\n\n"
        f"⭐ Редкость: {b['rarity']}\n"
        f"❤️ Здоровье: {b['health']}\n"
        f"⚔️ Урон: {b['damage']}\n\n"
        f"{b['description']}",
        fighters_keyboard(callback.from_user.id)
    )
    await callback.answer("Бравлер выбран!")


# ================= SHOP =================

@dp.callback_query(F.data == "shop")
async def shop(callback: CallbackQuery):
    p = get_player(callback.from_user)

    text = (
        "🛒 МАГАЗИН VANILLA BRAWL\n\n"
        f"Твой баланс: {p['coins']} 🪙\n\n"
        "Здесь можно открыть новых бойцов за монеты.\n"
        "Выбирай понравившегося!"
    )

    await show_text_screen(
        callback.message,
        text,
        shop_keyboard(callback.from_user.id)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("buy:"))
async def buy_brawler(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]

    if key not in BRAWLERS:
        await callback.answer("Такого бойца нет!", show_alert=True)
        return

    b = BRAWLERS[key]

    if key in p["owned"]:
        await callback.answer("Этот бравлер уже у тебя!", show_alert=True)
        return

    if p["coins"] < b["price"]:
        await callback.answer("Недостаточно монет!", show_alert=True)
        return

    p["coins"] -= b["price"]
    p["owned"].append(key)

    await show_text_screen(
        callback.message,
        f"🎉 БРАВЛЕР ОТКРЫТ!\n\n"
        f"🥊 {b['name']}\n"
        f"⭐ Редкость: {b['rarity']}\n"
        f"❤️ Здоровье: {b['health']}\n"
        f"⚔️ Урон: {b['damage']}\n\n"
        f"Осталось монет: {p['coins']} 🪙\n\n"
        "Теперь выбери его в разделе «Бойцы».",
        shop_keyboard(callback.from_user.id)
    )
    await callback.answer("Бравлер куплен!")


# ================= BOXES =================

@dp.callback_query(F.data == "boxes")
async def boxes(callback: CallbackQuery):
    p = get_player(callback.from_user)

    await show_text_screen(
        callback.message,
        "🎁 ЯЩИКИ VANILLA BRAWL\n\n"
        f"Твои монеты: {p['coins']} 🪙\n\n"
        "В ящиках можно найти монеты или новых бойцов!\n\n"
        "🎁 Малый ящик — 50 монет\n"
        "🎁 Большой ящик — 150 монет",
        boxes_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("box:"))
async def open_box(callback: CallbackQuery):
    p = get_player(callback.from_user)
    box_type = callback.data.split(":", 1)[1]

    if box_type == "small":
        price = 50
        coin_min, coin_max = 20, 90
        chance = 20
    elif box_type == "big":
        price = 150
        coin_min, coin_max = 80, 220
        chance = 45
    else:
        await callback.answer("Неизвестный ящик!", show_alert=True)
        return

    if p["coins"] < price:
        await callback.answer("Не хватает монет!", show_alert=True)
        return

    p["coins"] -= price
    p["boxes_opened"] += 1

    locked = [
        key for key in BRAWLERS
        if key not in p["owned"] and key != "shelly"
    ]

    if locked and random.randint(1, 100) <= chance:
        key = random.choice(locked)
        p["owned"].append(key)
        b = BRAWLERS[key]

        reward = (
            "🌟 ТЕБЕ ВЫПАЛ НОВЫЙ БРАВЛЕР!\n\n"
            f"🥊 {b['name']}\n"
            f"⭐ {b['rarity']}\n"
            f"❤️ {b['health']} | ⚔️ {b['damage']}"
        )
    else:
        coins = random.randint(coin_min, coin_max)
        p["coins"] += coins
        reward = f"🪙 Тебе выпало {coins} монет!"

    await show_text_screen(
        callback.message,
        "🎁 ЯЩИК ОТКРЫТ!\n\n"
        f"{reward}\n\n"
        f"Твой баланс: {p['coins']} 🪙",
        boxes_keyboard()
    )
    await callback.answer("Ящик открыт!")


# ================= RATING =================

@dp.callback_query(F.data == "rating")
async def rating(callback: CallbackQuery):
    if not players:
        text = "🏆 Пока нет игроков."
    else:
        ordered = sorted(
            players.values(),
            key=lambda p: p["trophies"],
            reverse=True
        )

        text = "🏆 РЕЙТИНГ VANILLA BRAWL\n\n"

        for i, p in enumerate(ordered[:10], 1):
            text += (
                f"{i}. {html.escape(p['name'])} — "
                f"{p['trophies']} 🏆\n"
            )

    await show_photo_screen(
        callback.message, text, back_keyboard()
    )
    await callback.answer()


# ================= BATTLES =================

def battle_text(battle):
    p = battle["brawler"]
    mode = MODES[battle["mode"]]

    return (
        f"⚔️ {mode['name'].upper()}\n\n"
        f"🥊 Твой боец: {p['name']}\n"
        f"❤️ Твоё здоровье: {battle['hp']}/{p['health']}\n\n"
        "👾 Противник\n"
        f"❤️ Здоровье врага: {battle['enemy_hp']}\n\n"
        f"💥 Супер: {'использован' if battle['super_used'] else 'готов'}\n"
        "Выбирай действие:"
    )


@dp.callback_query(F.data.startswith("mode:"))
async def start_battle(callback: CallbackQuery):
    p = get_player(callback.from_user)
    user_id = callback.from_user.id
    mode = callback.data.split(":", 1)[1]

    if mode not in MODES:
        await callback.answer("Режим не найден!", show_alert=True)
        return

    if user_id in battles:
        await callback.answer("Ты уже в бою!", show_alert=True)
        return

    b = get_brawler(user_id)

    battles[user_id] = {
        "hp": b["health"],
        "enemy_hp": MODES[mode]["enemy_hp"],
        "super_used": False,
        "mode": mode,
        "brawler": b
    }

    p["battles"] += 1

    await show_text_screen(
        callback.message,
        "🚀 БОЙ НАЧАЛСЯ!\n\n" + battle_text(battles[user_id]),
        battle_keyboard()
    )
    await callback.answer("Вперёд!")


@dp.callback_query(F.data.startswith("battle:"))
async def battle_action(callback: CallbackQuery):
    user_id = callback.from_user.id
    p = get_player(callback.from_user)

    if user_id not in battles:
        await callback.answer("Ты сейчас не в бою!", show_alert=True)
        return

    battle = battles[user_id]
    action = callback.data.split(":", 1)[1]
    b = battle["brawler"]
    mode = MODES[battle["mode"]]

    if action == "giveup":
        del battles[user_id]
        p["losses"] += 1

        await show_text_screen(
            callback.message,
            "🏳️ Ты покинул бой.\n\nПоражение засчитано.",
            back_keyboard()
        )
        await callback.answer()
        return

    if action == "attack":
        damage = random.randint(
            int(b["damage"] * 0.75),
            int(b["damage"] * 1.25)
        )
        result = f"⚔️ Ты нанёс {damage} урона!"

    elif action == "super":
        if battle["super_used"]:
            await callback.answer("Супер уже использован!", show_alert=True)
            return

        damage = int(b["damage"] * 2.2)
        battle["super_used"] = True
        result = f"💥 СУПЕР! Нанесено {damage} урона!"

    elif action == "heal":
        healing = random.randint(100, 200)
        old_hp = battle["hp"]
        battle["hp"] = min(b["health"], battle["hp"] + healing)
        result = f"💚 Восстановлено {battle['hp'] - old_hp} здоровья!"

    else:
        await callback.answer()
        return

    battle["enemy_hp"] -= damage if action != "heal" else 0

    # Победа
    if battle["enemy_hp"] <= 0:
        del battles[user_id]
        p["wins"] += 1
        p["trophies"] += mode["reward"]
        p["coins"] += mode["coins"]

        reward_text = (
            "🏆 ПОБЕДА!\n\n"
            f"{result}\n\n"
            f"🏆 +{mode['reward']} кубков\n"
            f"🪙 +{mode['coins']} монет"
        )

        await show_text_screen(
            callback.message,
            reward_text,
            back_keyboard()
        )
        await callback.answer("Победа!")
        return

    # Ответ врага
    enemy_damage = random.randint(*mode["enemy_damage"])
    battle["hp"] -= enemy_damage

    # Поражение
    if battle["hp"] <= 0:
        del battles[user_id]
        p["losses"] += 1

        await show_text_screen(
            callback.message,
            "💀 ПОРАЖЕНИЕ!\n\n"
            f"{result}\n"
            f"Противник нанёс {enemy_damage} урона.\n\n"
            "Попробуй ещё раз!",
            back_keyboard()
        )
        await callback.answer("Поражение!")
        return

    await show_text_screen(
        callback.message,
        battle_text(battle)
        + f"\n\n{result}\n"
        + f"👾 Враг нанёс {enemy_damage} урона.",
        battle_keyboard()
    )
    await callback.answer()


# ================= WEBHOOK =================

@app.get("/")
async def health():
    return {"status": "Vanilla Brawl is running"}


@app.post("/telegram")
async def telegram_webhook(request: Request):
    secret = request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token", ""
    )

    if not hmac.compare_digest(secret, WEBHOOK_SECRET):
        raise HTTPException(status_code=403, detail="Invalid secret")

    data = await request.json()
    update = Update.model_validate(data, context={"bot": bot})
    await dp.feed_update(bot, update)

    return {"ok": True}


@app.on_event("startup")
async def startup():
    await bot.set_webhook(
        url=f"{BASE_URL.rstrip('/')}/telegram",
        secret_token=WEBHOOK_SECRET
    )
    logger.info("Vanilla Brawl webhook установлен!")


@app.on_event("shutdown")
async def shutdown():
    await bot.session.close()
    logger.info("Vanilla Brawl остановлен.")
