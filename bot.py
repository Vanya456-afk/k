import os
import random
import logging
import hmac
import html
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from aiogram import Bot, Dispatcher, F, BaseMiddleware
from aiogram.types import (
    Update, Message, CallbackQuery, PreCheckoutQuery, LabeledPrice,
    InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
)
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.exceptions import TelegramBadRequest

# =========================================================
# VANILLA BRAWL — beta version (in-memory storage, no DB)
# =========================================================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vanilla_brawl")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
BASE_URL = os.getenv("RENDER_EXTERNAL_URL", "").strip()

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в Environment на Render.")
if not WEBHOOK_SECRET:
    raise RuntimeError("Не задан WEBHOOK_SECRET в Environment на Render.")
if not BASE_URL:
    raise RuntimeError("Render не передал RENDER_EXTERNAL_URL.")
if not all(c.isalnum() or c in "_-" for c in WEBHOOK_SECRET):
    raise RuntimeError(
        "WEBHOOK_SECRET: используй только латинские буквы, цифры, _ и -."
    )

ROOT = Path(__file__).resolve().parent

# Название menu.png НЕ МЕНЯЕМ.
IMAGES = {
    "menu": ROOT / "menu.png",
    "shop": ROOT / "shop.png",
    "fighters": ROOT / "brawlers.png",
    "profile": ROOT / "profile.png",
    "rating": ROOT / "leaderboard.png",
}

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
app = FastAPI()

class CallbackDebugMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        logger.info(
            "BUTTON CLICK: user=%s callback_data=%r",
            event.from_user.id if event.from_user else "unknown",
            event.data
        )
        try:
            return await handler(event, data)
        except Exception as error:
            # Не даём исключению оборвать webhook и оставить кнопку в вечной загрузке.
            logger.exception(
                "BUTTON HANDLER FAILED: callback_data=%r",
                event.data
            )
            try:
                await event.answer(
                    "Не удалось выполнить действие. Попробуй ещё раз.",
                    show_alert=True
                )
            except Exception:
                logger.warning(
                    "Не удалось отправить ответ на callback: %s",
                    error
                )
            # Ошибка обработана: не пробрасываем её дальше в FastAPI.
            return None


dp.callback_query.middleware(CallbackDebugMiddleware())

# ------------------------- БРАВЛЕРЫ -------------------------

BRAWLERS = {
    "shelly": {
        "name": "Шелли", "rarity": "Стартовый",
        "health": 1000, "damage": 150, "price": 0,
        "description": "Универсальный боец с мощным дробовиком."
    },
    "nita": {
        "name": "Нита", "rarity": "Редкий",
        "health": 1200, "damage": 130, "price": 250,
        "description": "Сильная и выносливая."
    },
    "colt": {
        "name": "Кольт", "rarity": "Редкий",
        "health": 850, "damage": 190, "price": 350,
        "description": "Быстрый стрелок с высоким уроном."
    },
    "bull": {
        "name": "Булл", "rarity": "Редкий",
        "health": 1600, "damage": 170, "price": 450,
        "description": "Настоящий танк ближнего боя."
    },
    "brock": {
        "name": "Брок", "rarity": "Сверхредкий",
        "health": 900, "damage": 220, "price": 600,
        "description": "Наносит большой урон на расстоянии."
    },
    "dynamike": {
        "name": "Динамайк", "rarity": "Сверхредкий",
        "health": 950, "damage": 200, "price": 700,
        "description": "Взрывной специалист."
    },
    "bo": {
        "name": "Бо", "rarity": "Эпический",
        "health": 1300, "damage": 180, "price": 900,
        "description": "Меткий боец с мощными атаками."
    },
    "mortis": {
        "name": "Мортис", "rarity": "Мифический",
        "health": 1150, "damage": 210, "price": 1300,
        "description": "Быстрый охотник ближнего боя."
    },
    "spike": {
        "name": "Спайк", "rarity": "Легендарный",
        "health": 1050, "damage": 250, "price": 1800,
        "description": "Легендарный кактус с огромным уроном."
    },
    "fang": {
        "name": "Фэнг", "rarity": "Мифический",
        "health": 1250, "damage": 235, "price": 0,
        "description": "Боец ближнего боя. Награда пути к славе за 1000 кубков."
    },
    "crow": {
        "name": "Ворон", "rarity": "Легендарный",
        "health": 1100, "damage": 245, "price": 0,
        "description": "Быстрый легендарный боец. Награда за 2000 кубков."
    },
    "draco": {
        "name": "Драко", "rarity": "Легендарный",
        "health": 1450, "damage": 260, "price": 0,
        "description": "Рокер на драконе. Эксклюзивный боец из бета-акции."
    },
}

# ------------------------- РЕЖИМЫ -------------------------

MODES = {
    "showdown": {
        "name": "Столкновение", "enemy_hp": 700,
        "enemy_damage": (55, 100), "reward": 8, "coins": 20
    },
    "duo": {
        "name": "Дуо", "enemy_hp": 1000,
        "enemy_damage": (60, 110), "reward": 10, "coins": 25
    },
    "3v3": {
        "name": "3 на 3", "enemy_hp": 1300,
        "enemy_damage": (70, 120), "reward": 12, "coins": 30
    },
    "knockout": {
        "name": "Нокаут", "enemy_hp": 1500,
        "enemy_damage": (80, 130), "reward": 15, "coins": 35
    },
    "training": {
        "name": "Тренировка", "enemy_hp": 500,
        "enemy_damage": (20, 45), "reward": 0, "coins": 0
    },
}

# ------------------------- ЯЩИКИ --------------------------

BOXES = {
    "small": {"name": "Малый ящик", "price": 50, "coins": (20, 90), "chance": 12, "pp": (5, 15)},
    "big": {"name": "Большой ящик", "price": 150, "coins": (80, 220), "chance": 25, "pp": (15, 35)},
    "mega": {"name": "Мегаящик", "price": 400, "coins": (180, 450), "chance": 45, "pp": (30, 70)},
    "omega": {"name": "Омегаящик", "price": 900, "coins": (400, 900), "chance": 70, "pp": (60, 130)},
}

STAR_DROPS = {
    "rare": {"name": "Редкий старр-дроп", "price": 100, "coins": (40, 100), "pp": (10, 20)},
    "super": {"name": "Сверхредкий старр-дроп", "price": 180, "coins": (70, 150), "pp": (15, 35)},
    "epic": {"name": "Эпический старр-дроп", "price": 300, "coins": (100, 230), "pp": (25, 50)},
    "mythic": {"name": "Мифический старр-дроп", "price": 500, "coins": (180, 350), "pp": (40, 80)},
    "legendary": {"name": "Легендарный старр-дроп", "price": 800, "coins": (300, 600), "pp": (70, 120)},
}

players = {}
battles = {}


def get_player(user):
    uid = user.id
    if uid not in players:
        players[uid] = {
            "name": user.first_name or "Игрок",
            "coins": 500,
            "gems": 1000,
            "trophies": 0,
            "wins": 0,
            "losses": 0,
            "battles": 0,
            "owned": ["shelly"],
            "fighter": "shelly",
            "boxes_opened": 0,
            "power_points": 0,
            "levels": {"shelly": 1},
            "claimed_road": [],
            "claimed_offers": [],
            "title": "Новичок",
            "titles": ["Новичок"],
            "pass_xp": 0,
            "pass_plus": False,
            "pass_daily_date": str(date.today()),
            "pass_daily": {"battles": 0, "wins": 0},
            "pass_season": {"wins": 0, "boxes": 0},
            "pass_done": [],
            "pass_rewards": [],
            "pass_bonus_claimed": [],

        }
    players[uid]["name"] = user.first_name or "Игрок"
    return players[uid]


def fighter_stats(player, key=None):
    key = key or player["fighter"]
    base = BRAWLERS[key]
    level = player["levels"].get(key, 1)
    return {
        "name": base["name"],
        "rarity": base["rarity"],
        "health": int(base["health"] * (1 + 0.08 * (level - 1))),
        "damage": int(base["damage"] * (1 + 0.08 * (level - 1))),
        "level": level,
        "description": base["description"],
    }


def get_brawler(user_id):
    return fighter_stats(players[user_id])


def trophy_road_rewards(player):
    rewards = []
    for threshold, key in ((1000, "fang"), (2000, "crow")):
        if player["trophies"] >= threshold and key not in player["claimed_road"]:
            rewards.append((threshold, key))
    return rewards


def unlock_trophy_road(player):
    messages = []
    for threshold, key in ((1000, "fang"), (2000, "crow")):
        if player["trophies"] >= threshold and key not in player["claimed_road"]:
            if key not in player["owned"]:
                player["owned"].append(key)
            player["claimed_road"].append(key)
            messages.append(f"🏆 Путь к славе: получен бравлер {BRAWLERS[key]['name']} за {threshold} кубков!")
    for threshold, title in ((100, "Новичок арены"), (500, "Боец арены"), (1500, "Легенда арены")):
        if player["trophies"] >= threshold and title not in player["titles"]:
            player["titles"].append(title)
            messages.append(f"🏷 Открыт новый титул: {title}!")
    return messages


# ------------------------- КЛАВИАТУРЫ ----------------------

def kb(rows):
    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_keyboard():
    return kb([
        [InlineKeyboardButton(text="🎟 Vanilla Pass", callback_data="vpass")],
        [InlineKeyboardButton(text="🎮 Играть", callback_data="play"),
         InlineKeyboardButton(text="🥊 Бойцы", callback_data="fighters")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile"),
         InlineKeyboardButton(text="🛒 Магазин", callback_data="shop")],
        [InlineKeyboardButton(text="🎁 Ящики", callback_data="boxes"),
         InlineKeyboardButton(text="🏆 Списки лидеров", callback_data="rating")],
        [InlineKeyboardButton(text="🌟 Путь к славе", callback_data="trophyroad")],
        [InlineKeyboardButton(text="🏷 Титулы", callback_data="titles")],
    ])


def back_keyboard(target="menu"):
    return kb([[InlineKeyboardButton(text="⬅️ Назад", callback_data=target)]])


def mode_keyboard():
    return kb([
        [InlineKeyboardButton(text="☠️ Столкновение", callback_data="mode:showdown")],
        [InlineKeyboardButton(text="👥 Дуо", callback_data="mode:duo")],
        [InlineKeyboardButton(text="⚔️ 3 на 3", callback_data="mode:3v3")],
        [InlineKeyboardButton(text="💀 Нокаут", callback_data="mode:knockout")],
        [InlineKeyboardButton(text="🎯 Тренировка", callback_data="mode:training")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
    ])


def battle_keyboard():
    return kb([
        [InlineKeyboardButton(text="⚔️ Атаковать", callback_data="battle:attack")],
        [InlineKeyboardButton(text="💥 Супер", callback_data="battle:super"),
         InlineKeyboardButton(text="💚 Лечение", callback_data="battle:heal")],
        [InlineKeyboardButton(text="🏳️ Сдаться", callback_data="battle:giveup")],
    ])


def fighters_keyboard(uid):
    p = players[uid]
    rows = []
    for key in p["owned"]:
        b = BRAWLERS[key]
        mark = "✅ " if p["fighter"] == key else ""
        level = p["levels"].get(key, 1)
        rows.append([InlineKeyboardButton(
            text=f"{mark}{b['name']} · ур. {level}",
            callback_data=f"select:{key}"
        )])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return kb(rows)


def shop_keyboard(uid):
    p = players[uid]
    rows = [
        [InlineKeyboardButton(text="🎁 Купить ящики", callback_data="boxes")],
        [InlineKeyboardButton(text="🌟 Купить старр-дропы", callback_data="stardrops")],
        [InlineKeyboardButton(text="🔥 Бета-акции", callback_data="offers")],
    ]
    for key, b in BRAWLERS.items():
        if key not in p["owned"] and b["price"] > 0:
            rows.append([InlineKeyboardButton(
                text=f"🥊 {b['name']} — {b['price']} 🪙",
                callback_data=f"buy:{key}"
            )])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return kb(rows)


def boxes_keyboard(uid=None):
    rows = []
    for key, data in BOXES.items():
        rows.append([InlineKeyboardButton(
            text=f"🎁 {data['name']} — {data['price']} 🪙",
            callback_data=f"box:{key}"
        )])
    rows.append([InlineKeyboardButton(text="🎁 Открыть омегаящик из акции", callback_data="box:bonus_omega")])
    rows.append([InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")])
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    return kb(rows)


def stardrop_keyboard():
    rows = []
    for key, data in STAR_DROPS.items():
        rows.append([InlineKeyboardButton(
            text=f"🌟 {data['name']} — {data['price']} 🪙",
            callback_data=f"drop:{key}"
        )])
    rows.append([InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")])
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    return kb(rows)


def upgrade_keyboard(uid, key):
    return kb([
        [InlineKeyboardButton(text="⬆️ Улучшить бойца", callback_data=f"upgrade:{key}")],
        [InlineKeyboardButton(text="⬅️ К бойцам", callback_data="fighters")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ])


# ------------------------- ЭКРАНЫ / ФОТО -------------------

async def safe_delete(message):
    try:
        await message.delete()
    except Exception:
        pass


async def send_screen(chat_id, text, keyboard, image="menu"):
    # image=None означает текстовый экран: например, бой или открытие ящика.
    if image is None:
        await bot.send_message(chat_id=chat_id, text=text, reply_markup=keyboard)
        return

    path = IMAGES.get(image, IMAGES["menu"])
    if not path.exists():
        path = IMAGES["menu"]

    if path.exists():
        await bot.send_photo(
            chat_id=chat_id,
            photo=FSInputFile(path),
            caption=text,
            reply_markup=keyboard
        )
    else:
        await bot.send_message(chat_id=chat_id, text=text, reply_markup=keyboard)


async def replace_screen(message, text, keyboard, image="menu"):
    await safe_delete(message)
    await send_screen(message.chat.id, text, keyboard, image)


async def show_main_menu(chat_id, user):
    p = get_player(user)
    await send_screen(
        chat_id,
        f"⭐ <b>VANILLA BRAWL</b>\n\n"
        f"Привет, {html.escape(p['name'])}!\n"
        "Добро пожаловать на арену.\n\n"
        f"🏆 Кубки: {p['trophies']}   🪙 Монеты: {p['coins']}   💎 Гемы: {p['gems']}\n\n"
        "Выбирай раздел:",
        main_keyboard(),
        "menu"
    )


# ------------------------- START ----------------------------

@dp.message(CommandStart())
async def start(message: Message):
    if not message.from_user:
        return
    get_player(message.from_user)
    await show_main_menu(message.chat.id, message.from_user)


@dp.message()
async def other_messages(message: Message):
    try:
        await message.answer("Используй кнопки меню. Для начала напиши /start.")
    except TelegramBadRequest as error:
        # Например, Telegram уже не находит чат для старого/недоступного обновления.
        logger.warning(
            "Не удалось ответить на сообщение: chat_id=%s error=%s",
            message.chat.id,
            error
        )


@dp.callback_query(F.data == "menu")
async def menu(callback: CallbackQuery):
    await safe_delete(callback.message)
    await show_main_menu(callback.message.chat.id, callback.from_user)
    await callback.answer()


# ------------------------- ИГРА -----------------------------

@dp.callback_query(F.data == "play")
async def play(callback: CallbackQuery):
    await replace_screen(
        callback.message,
        "🎮 <b>ВЫБОР РЕЖИМА</b>\n\nВыбери режим, в котором хочешь сразиться!",
        mode_keyboard(), "menu"
    )
    await callback.answer()


# ------------------------- ПРОФИЛЬ -------------------------

@dp.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery):
    p = get_player(callback.from_user)
    b = get_brawler(callback.from_user.id)
    total = p["wins"] + p["losses"]
    winrate = round(p["wins"] / total * 100) if total else 0
    text = (
        "👤 <b>ПРОФИЛЬ ИГРОКА</b>\n\n"
        f"🎮 Имя: {html.escape(p['name'])}\n"
        f"🆔 ID: <code>{callback.from_user.id}</code>\n"
        f"🏆 Кубки: <b>{p['trophies']}</b>\n"
        f"🪙 Монеты: {p['coins']}\n"
        f"💎 Гемы: {p['gems']}\n"
        f"🏷 Титул: {html.escape(p['title'])}\n"
        f"⚔️ Боёв: {p['battles']}  |  🥇 Побед: {p['wins']}  |  💀 Поражений: {p['losses']}\n"
        f"📈 Побед: {winrate}%\n\n"
        "<b>ТЕКУЩИЙ БРАВЛЕР</b>\n"
        f"🥊 {b['name']} · {b['rarity']}\n"
        f"⭐ Уровень: {b['level']}/11\n"
        f"❤️ Здоровье: {b['health']}  |  ⚔️ Урон: {b['damage']}\n\n"
        f"🧩 Бойцов: {len(p['owned'])}/{len(BRAWLERS)}\n"
        f"📦 Открыто ящиков: {p['boxes_opened']}\n"
        f"💪 Очки силы: {p['power_points']}"
    )
    await replace_screen(callback.message, text, back_keyboard(), "profile")
    await callback.answer()


# ------------------------- БОЙЦЫ / ПРОКАЧКА ----------------

@dp.callback_query(F.data == "fighters")
async def fighters(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = (
        "🥊 <b>ВЫБОР БОЙЦА</b>\n\n"
        f"Открыто: {len(p['owned'])}/{len(BRAWLERS)}\n"
        "Выбери бойца, чтобы посмотреть характеристики и улучшить его."
    )
    await replace_screen(callback.message, text, fighters_keyboard(callback.from_user.id), "fighters")
    await callback.answer()


@dp.callback_query(F.data.startswith("select:"))
async def select_fighter(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]
    if key not in BRAWLERS or key not in p["owned"]:
        await callback.answer("Этот боец ещё не открыт!", show_alert=True)
        return
    p["fighter"] = key
    b = fighter_stats(p, key)
    cost_coins = b["level"] * 100
    cost_pp = b["level"] * 20
    text = (
        f"🥊 <b>{b['name'].upper()}</b>\n\n"
        f"⭐ Редкость: {b['rarity']}\n"
        f"📈 Уровень: {b['level']}/11\n"
        f"❤️ Здоровье: {b['health']}\n"
        f"⚔️ Урон: {b['damage']}\n\n"
        f"{b['description']}\n\n"
        f"💪 Твои очки силы: {p['power_points']}\n"
        f"⬆️ Следующее улучшение: {cost_coins} 🪙 и {cost_pp} очков силы."
    )
    await replace_screen(callback.message, text, upgrade_keyboard(callback.from_user.id, key), "fighters")
    await callback.answer("Боец выбран!")


@dp.callback_query(F.data.startswith("upgrade:"))
async def upgrade_fighter(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]
    if key not in p["owned"]:
        await callback.answer("Сначала открой этого бойца.", show_alert=True)
        return
    level = p["levels"].get(key, 1)
    if level >= 11:
        await callback.answer("У бойца максимальный уровень!", show_alert=True)
        return
    coin_cost = level * 100
    pp_cost = level * 20
    if p["coins"] < coin_cost or p["power_points"] < pp_cost:
        await callback.answer(
            f"Нужно {coin_cost} монет и {pp_cost} очков силы.",
            show_alert=True
        )
        return
    p["coins"] -= coin_cost
    p["power_points"] -= pp_cost
    p["levels"][key] = level + 1
    b = fighter_stats(p, key)
    text = (
        f"🎉 <b>{b['name']} улучшен!</b>\n\n"
        f"⭐ Новый уровень: {b['level']}/11\n"
        f"❤️ Здоровье: {b['health']}\n"
        f"⚔️ Урон: {b['damage']}\n\n"
        f"Осталось: {p['coins']} 🪙 и {p['power_points']} очков силы."
    )
    await replace_screen(callback.message, text, upgrade_keyboard(callback.from_user.id, key), "fighters")
    await callback.answer("Уровень повышен!")


# ------------------------- МАГАЗИН -------------------------

@dp.callback_query(F.data == "shop")
async def shop(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = (
        "🛒 <b>МАГАЗИН VANILLA BRAWL</b>\n\n"
        f"Твой баланс: <b>{p['coins']} 🪙</b>\n"
        f"Гемы: <b>{p['gems']} 💎</b>\n"
        f"Очки силы: {p['power_points']} 💪\n\n"
        "Покупай бойцов, ящики, старр-дропы и временные бета-предложения!"
    )
    await replace_screen(callback.message, text, shop_keyboard(callback.from_user.id), "shop")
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
    if b["price"] <= 0:
        await callback.answer("Этот боец выдаётся за путь к славе.", show_alert=True)
        return
    if p["coins"] < b["price"]:
        await callback.answer("Недостаточно монет!", show_alert=True)
        return
    p["coins"] -= b["price"]
    p["owned"].append(key)
    p["levels"][key] = 1
    await replace_screen(
        callback.message,
        f"🎉 <b>БРАВЛЕР ОТКРЫТ!</b>\n\n🥊 {b['name']}\n⭐ {b['rarity']}\n\nОсталось монет: {p['coins']} 🪙",
        shop_keyboard(callback.from_user.id), "shop"
    )
    await callback.answer("Бравлер куплен!")


# ------------------------- БЕТА-АКЦИИ И ТИТУЛЫ ----------------

OFFERS = {
    "draco_bundle": {"name": "Драко + 2000 монет + 1000 очков силы", "price": 599},
    "kasparyan_bundle": {"name": "Титул «Юрий Каспарян» + 100 гемов + 3 омегаящика", "price": 299},
}

def offers_keyboard(player):
    rows = []
    for key, offer in OFFERS.items():
        if key not in player["claimed_offers"]:
            rows.append([InlineKeyboardButton(text=f"🔥 {offer['name']} — {offer['price']} 💎", callback_data=f"offer:{key}")])
        else:
            rows.append([InlineKeyboardButton(text=f"✅ {offer['name']} — куплено", callback_data="offers")])
    rows += [[InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")], [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")]]
    return kb(rows)

@dp.callback_query(F.data == "offers")
async def offers_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = ("🔥 <b>БЕТА-АКЦИИ</b>\n\n"
            "Предложения действуют до выхода Vanilla Brawl из бета-теста.\n\n"
            f"💎 Твои гемы: <b>{p['gems']}</b>\n\n"
            "Покупка каждого предложения доступна один раз.")
    await replace_screen(callback.message, text, offers_keyboard(p), "shop")
    await callback.answer()

@dp.callback_query(F.data.startswith("offer:"))
async def buy_offer(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]
    if key not in OFFERS:
        await callback.answer("Предложение не найдено.", show_alert=True); return
    if key in p["claimed_offers"]:
        await callback.answer("Ты уже покупал эту акцию.", show_alert=True); return
    offer = OFFERS[key]
    if p["gems"] < offer["price"]:
        await callback.answer(f"Не хватает гемов. Нужно {offer['price']} 💎.", show_alert=True); return
    p["gems"] -= offer["price"]
    p["claimed_offers"].append(key)
    if key == "draco_bundle":
        if "draco" not in p["owned"]: p["owned"].append("draco")
        p["levels"].setdefault("draco", 1)
        p["coins"] += 2000
        p["power_points"] += 1000
        reward = "🥊 Драко добавлен в коллекцию!\n🪙 +2000 монет\n💪 +1000 очков силы"
    else:
        p["titles"].append("Юрий Каспарян")
        p["gems"] += 100
        p["boxes_opened"] += 0
        p["omega_boxes"] = p.get("omega_boxes", 0) + 3
        reward = "🏷 Получен титул «Юрий Каспарян»!\n💎 +100 гемов\n🎁 +3 омегаящика"
    text = f"🎉 <b>ПОКУПКА УСПЕШНА!</b>\n\n{reward}\n\nОстаток: {p['gems']} 💎"
    await replace_screen(callback.message, text, offers_keyboard(p), "shop")
    await callback.answer("Акция приобретена!")

@dp.callback_query(F.data == "titles")
async def titles_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    rows = [[InlineKeyboardButton(text=("✅ " if p["title"] == title else "🏷 ") + title, callback_data=f"title:{i}")] for i, title in enumerate(p["titles"])]
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    await replace_screen(callback.message, f"🏷 <b>ТИТУЛЫ</b>\n\nВыбери титул для профиля.\nТекущий: <b>{html.escape(p['title'])}</b>", kb(rows), "menu")
    await callback.answer()

@dp.callback_query(F.data.startswith("title:"))
async def choose_title(callback: CallbackQuery):
    p = get_player(callback.from_user)
    try: idx = int(callback.data.split(":", 1)[1]); title = p["titles"][idx]
    except (ValueError, IndexError):
        await callback.answer("Титул не найден.", show_alert=True); return
    p["title"] = title
    rows = [[InlineKeyboardButton(text=("✅ " if p["title"] == t else "🏷 ") + t, callback_data=f"title:{i}")] for i, t in enumerate(p["titles"])]
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    await replace_screen(callback.message, f"🏷 Титул установлен: <b>{html.escape(title)}</b>", kb(rows), "menu")
    await callback.answer("Титул выбран!")

# ------------------------- ЯЩИКИ ---------------------------

@dp.callback_query(F.data == "boxes")
async def boxes(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = (
        "🎁 <b>ЯЩИКИ</b>\n\n"
        f"Твои монеты: {p['coins']} 🪙\n"
        f"Бонусных омегаящиков: {p.get('omega_boxes', 0)} 🎁\n\n"
        "Выбирай ящик. Внутри могут быть монеты, очки силы или новый боец."
    )
    await replace_screen(callback.message, text, boxes_keyboard(), None)
    await callback.answer()


async def grant_random_reward(player, coins_range, pp_range, brawler_chance):
    locked = [k for k in BRAWLERS if k not in player["owned"] and k not in ("fang", "crow")]
    if locked and random.randint(1, 100) <= brawler_chance:
        key = random.choice(locked)
        player["owned"].append(key)
        player["levels"][key] = 1
        b = BRAWLERS[key]
        return f"🌟 Выпал новый бравлер: <b>{b['name']}</b> ({b['rarity']})!"
    coins = random.randint(*coins_range)
    pp = random.randint(*pp_range)
    player["coins"] += coins
    player["power_points"] += pp
    return f"🪙 Монеты: +{coins}\n💪 Очки силы: +{pp}"


@dp.callback_query(F.data.startswith("box:"))
async def open_box(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]
    if key == "bonus_omega":
        if p.get("omega_boxes", 0) <= 0:
            await callback.answer("У тебя нет бонусных омегаящиков.", show_alert=True); return
        p["omega_boxes"] -= 1
        data = BOXES["omega"]
        price = 0
    else:
        if key not in BOXES:
            await callback.answer("Неизвестный ящик!", show_alert=True)
            return
        data = BOXES[key]
        price = data["price"]
    if p["coins"] < price:
        await callback.answer("Не хватает монет!", show_alert=True)
        return
    p["coins"] -= price
    p["boxes_opened"] += 1
    pass_add_progress(p, "boxes", 1)
    reward = await grant_random_reward(p, data["coins"], data["pp"], data["chance"])
    text = (
        f"🎁 <b>{data['name'].upper()} ОТКРЫТ!</b>\n\n"
        f"{reward}\n\n"
        f"Баланс: {p['coins']} 🪙\nОчки силы: {p['power_points']} 💪"
    )
    await replace_screen(callback.message, text, boxes_keyboard(), None)
    await callback.answer("Ящик открыт!")


# ------------------------- СТАРР-ДРОПЫ ----------------------

@dp.callback_query(F.data == "stardrops")
async def stardrops(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = (
        "🌟 <b>СТАРР-ДРОПЫ</b>\n\n"
        f"Баланс: {p['coins']} 🪙\n\n"
        "Выбери редкость старр-дропа:"
    )
    await replace_screen(callback.message, text, stardrop_keyboard(), None)
    await callback.answer()


@dp.callback_query(F.data.startswith("drop:"))
async def buy_stardrop(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]
    if key not in STAR_DROPS:
        await callback.answer("Старр-дроп не найден!", show_alert=True)
        return
    data = STAR_DROPS[key]
    if p["coins"] < data["price"]:
        await callback.answer("Недостаточно монет!", show_alert=True)
        return
    p["coins"] -= data["price"]
    p["boxes_opened"] += 1
    # Чем выше редкость, тем выше шанс на бойца.
    chance = {"rare": 5, "super": 10, "epic": 20, "mythic": 35, "legendary": 55}[key]
    reward = await grant_random_reward(p, data["coins"], data["pp"], chance)
    text = (
        f"🌟 <b>{data['name'].upper()} ОТКРЫТ!</b>\n\n"
        f"{reward}\n\n"
        f"Баланс: {p['coins']} 🪙\nОчки силы: {p['power_points']} 💪"
    )
    await replace_screen(callback.message, text, stardrop_keyboard(), None)
    await callback.answer("Старр-дроп открыт!")


# ------------------------- ПУТЬ К СЛАВЕ ---------------------

@dp.callback_query(F.data == "trophyroad")
async def trophyroad(callback: CallbackQuery):
    p = get_player(callback.from_user)
    fang_status = "✅ Получен" if "fang" in p["owned"] else ("🎁 Можно получить!" if p["trophies"] >= 1000 else "🔒 Не открыто")
    crow_status = "✅ Получен" if "crow" in p["owned"] else ("🎁 Можно получить!" if p["trophies"] >= 2000 else "🔒 Не открыто")
    text = (
        "🏆 <b>ПУТЬ К СЛАВЕ</b>\n\n"
        f"Твои кубки: <b>{p['trophies']}</b>\n\n"
        f"🥊 <b>1000 кубков — Фэнг</b>\n{fang_status}\n\n"
        f"🐦 <b>2000 кубков — Ворон</b>\n{crow_status}\n\n"
        "Награды выдаются автоматически при достижении нужного количества кубков."
    )
    await replace_screen(callback.message, text, back_keyboard(), "menu")
    await callback.answer()


# ------------------------- СПИСКИ ЛИДЕРОВ ------------------

@dp.callback_query(F.data == "rating")
async def rating(callback: CallbackQuery):
    p = get_player(callback.from_user)
    ordered = sorted(players.values(), key=lambda x: x["trophies"], reverse=True)
    lines = ["🏆 <b>СПИСОК ЛИДЕРОВ VANILLA BRAWL</b>\n"]
    for i, player in enumerate(ordered[:10], 1):
        lines.append(f"{i}. {html.escape(player['name'])} — {player['trophies']} 🏆")
    if not ordered:
        lines.append("Пока нет игроков.")
    await replace_screen(callback.message, "\n".join(lines), back_keyboard(), "rating")
    await callback.answer()


# ------------------------- БОИ ------------------------------

def battle_text(battle):
    b = battle["brawler"]
    mode = MODES[battle["mode"]]
    return (
        f"⚔️ <b>{mode['name'].upper()}</b>\n\n"
        f"🥊 Твой боец: {b['name']} · ур. {b['level']}\n"
        f"❤️ Твоё здоровье: {battle['hp']}/{b['health']}\n\n"
        + (("👥 <b>Случайные напарники:</b>\n" + "\n".join(f"• {html.escape(a['name'])} — {a['hp']} ❤️" for a in battle.get("allies", [])) + "\n\n") if battle.get("allies") else "")
        + "👾 <b>Противник</b>\n"
        f"❤️ Здоровье врага: {max(0, battle['enemy_hp'])}\n\n"
        f"💥 Супер: {'использован' if battle['super_used'] else 'готов'}\n"
        "Выбирай действие:"
    )


@dp.callback_query(F.data.startswith("mode:"))
async def start_battle(callback: CallbackQuery):
    p = get_player(callback.from_user)
    uid = callback.from_user.id
    mode = callback.data.split(":", 1)[1]
    if mode not in MODES:
        await callback.answer("Режим не найден!", show_alert=True)
        return
    if uid in battles:
        await callback.answer("Ты уже в бою!", show_alert=True)
        return
    b = get_brawler(uid)
    ally_count = 1 if mode == "duo" else (2 if mode in ("3v3", "knockout") else 0)
    ally_pool = [x["name"] for k, x in BRAWLERS.items() if k != p["fighter"]]
    allies = [{"name": random.choice(ally_pool), "hp": random.randint(700, 1100), "damage": random.randint(70, 130)} for _ in range(ally_count)]
    battles[uid] = {
        "allies": allies,
        "hp": b["health"],
        "enemy_hp": MODES[mode]["enemy_hp"],
        "super_used": False,
        "mode": mode,
        "brawler": b,
    }
    p["battles"] += 1
    pass_add_progress(p, "battles", 1)
    await replace_screen(
        callback.message,
        "🚀 <b>БОЙ НАЧАЛСЯ!</b>\n\n" + battle_text(battles[uid]),
        battle_keyboard(), None
    )
    await callback.answer("Вперёд!")


@dp.callback_query(F.data.startswith("battle:"))
async def battle_action(callback: CallbackQuery):
    uid = callback.from_user.id
    p = get_player(callback.from_user)
    if uid not in battles:
        await callback.answer("Ты сейчас не в бою!", show_alert=True)
        return
    battle = battles[uid]
    action = callback.data.split(":", 1)[1]
    b = battle["brawler"]
    mode = MODES[battle["mode"]]

    if action == "giveup":
        del battles[uid]
        p["losses"] += 1
        await replace_screen(callback.message, "🏳️ Ты покинул бой. Поражение засчитано.", back_keyboard(), None)
        await callback.answer()
        return

    if action == "attack":
        damage = random.randint(int(b["damage"] * 0.75), int(b["damage"] * 1.25))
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
        damage = 0
        result = f"💚 Восстановлено {battle['hp'] - old_hp} здоровья!"
    else:
        await callback.answer()
        return

    battle["enemy_hp"] -= damage
    ally_damage = 0
    for ally in battle.get("allies", []):
        if ally["hp"] > 0 and battle["enemy_hp"] > 0:
            hit = random.randint(int(ally["damage"] * 0.7), int(ally["damage"] * 1.2))
            battle["enemy_hp"] -= hit
            ally_damage += hit

    if battle["enemy_hp"] <= 0:
        del battles[uid]
        p["wins"] += 1
        pass_add_progress(p, "wins", 1)
        p["trophies"] += mode["reward"]
        p["coins"] += mode["coins"]
        road_messages = unlock_trophy_road(p)
        extra = ("\n\n" + "\n".join(road_messages)) if road_messages else ""
        text = (
            "🏆 <b>ПОБЕДА!</b>\n\n"
            f"{result}\n" + (f"👥 Напарники нанесли {ally_damage} урона.\n" if ally_damage else "") + "\n"
            f"🏆 +{mode['reward']} кубков\n"
            f"🪙 +{mode['coins']} монет"
            f"{extra}"
        )
        await replace_screen(callback.message, text, back_keyboard(), None)
        await callback.answer("Победа!")
        return

    enemy_damage = random.randint(*mode["enemy_damage"])
    battle["hp"] -= enemy_damage
    if battle["hp"] <= 0:
        del battles[uid]
        p["losses"] += 1
        await replace_screen(
            callback.message,
            "💀 <b>ПОРАЖЕНИЕ!</b>\n\n"
            f"{result}\nПротивник нанёс {enemy_damage} урона.\n\nПопробуй ещё раз!",
            back_keyboard(), None
        )
        await callback.answer("Поражение!")
        return

    await replace_screen(
        callback.message,
        battle_text(battle) + f"\n\n{result}\n" + (f"👥 Напарники нанесли {ally_damage} урона.\n" if ally_damage else "") + f"👾 Враг нанёс {enemy_damage} урона.",
        battle_keyboard(), None
    )
    await callback.answer()




# ------------------------- VANILLA PASS -------------------------

PASS_LEVEL_XP = 100
PASS_PRICE_STARS = 50

BONUS_REWARDS = {
    "обычная": [
        ("50 монет", "coins", 50, "100 очков силы", "power_points", 100, 2),
        ("Маленький ящик", "small_box", 1, "250 монет", "coins", 250, 5),
        ("3 гема", "gems", 3, "3 Старр-дропа", "stardrops", 3, 6),
    ],
    "необычная": [
        ("250 монет", "coins", 250, "Большой ящик", "big_box", 1, 10),
        ("850 очков силы", "power_points", 850, "3 Мегаящика", "mega_box", 3, 29),
        ("7 гемов", "gems", 7, "Любой эпический боец", "epic_brawler", 1, 59),
    ],
    "редкая": [
        ("Мегаящик", "mega_box", 1, "15 Старр-дропов", "stardrops", 15, 39),
        ("Мегаящик", "mega_box", 1, "Омегаящик", "omega_box", 1, 69),
        ("20 гемов", "gems", 20, "3 Омегаящика", "omega_box", 3, 149),
    ],
}

def pass_level(p):
    return p.get("pass_xp", 0) // PASS_LEVEL_XP

def pass_bonus_level(p):
    return max(0, pass_level(p) - 50)

def pass_add_progress(p, kind, amount=1):
    today = str(date.today())
    if p.get("pass_daily_date") != today:
        p["pass_daily_date"] = today
        p["pass_daily"] = {"battles": 0, "wins": 0}
        p["pass_done"] = [q for q in p.get("pass_done", []) if not q.startswith("daily:")]
    daily = p.setdefault("pass_daily", {"battles": 0, "wins": 0})
    season = p.setdefault("pass_season", {"wins": 0, "boxes": 0})
    if kind in ("battles", "wins"):
        daily[kind] = daily.get(kind, 0) + amount
    if kind in ("wins", "boxes"):
        season[kind] = season.get(kind, 0) + amount
    quests = [
        ("daily:battles", daily.get("battles", 0), 3, 50, "Сыграть 3 боя"),
        ("daily:wins", daily.get("wins", 0), 2, 75, "Победить 2 раза"),
        ("season:wins", season.get("wins", 0), 20, 250, "Одержать 20 побед"),
        ("season:boxes", season.get("boxes", 0), 5, 200, "Открыть 5 ящиков"),
    ]
    messages = []
    for qid, progress, target, xp, title in quests:
        if progress >= target and qid not in p.setdefault("pass_done", []):
            p["pass_done"].append(qid)
            p["pass_xp"] = p.get("pass_xp", 0) + xp
            messages.append(f"✅ {title}: +{xp} XP")
    return messages

def pass_keyboard(p):
    plus_label = "✅ Vanilla Plus куплен" if p.get("pass_plus") else "⭐ Купить Vanilla Plus — 50 Stars"
    return kb([
        [InlineKeyboardButton(text="📋 Квесты", callback_data="vpass:quests")],
        [InlineKeyboardButton(text="🎁 Награды", callback_data="vpass:rewards")],
        [InlineKeyboardButton(text=plus_label, callback_data="vpass:buy")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ])

def pass_rewards_keyboard(p):
    rows = []
    if pass_level(p) >= 25 and "25free" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🎁 Забрать Омегаящик (25)", callback_data="vpass:claim25free")])
    if pass_level(p) >= 25 and p.get("pass_plus") and "25plus" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🥊 Забрать Кольта (25)", callback_data="vpass:claim25plus")])
    if pass_level(p) >= 50 and "50free" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🏆 Забрать награду (50)", callback_data="vpass:claim50free")])
    if pass_level(p) >= 50 and p.get("pass_plus") and "50plus" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🏴‍☠️ Забрать Корсара Кольта", callback_data="vpass:claim50plus")])
    if pass_bonus_level(p) > len(p.get("pass_bonus_claimed", [])):
        rows.append([InlineKeyboardButton(text="🎲 Получить бонусный уровень", callback_data="vpass:bonus")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="vpass")])
    return kb(rows)

def pass_give(p, kind, amount):
    if kind == "coins":
        p["coins"] += amount
    elif kind == "gems":
        p["gems"] += amount
    elif kind == "power_points":
        p["power_points"] = p.get("power_points", 0) + amount
    elif kind == "small_box":
        p["small_boxes"] = p.get("small_boxes", 0) + amount
    elif kind == "big_box":
        p["big_boxes"] = p.get("big_boxes", 0) + amount
    elif kind == "mega_box":
        p["mega_boxes"] = p.get("mega_boxes", 0) + amount
    elif kind == "omega_box":
        p["omega_boxes"] = p.get("omega_boxes", 0) + amount
    elif kind == "stardrops":
        p["bonus_stardrops"] = p.get("bonus_stardrops", 0) + amount

@dp.callback_query(F.data == "vpass")
async def vpass_open(callback: CallbackQuery):
    p = get_player(callback.from_user)
    xp = p.get("pass_xp", 0)
    level = pass_level(p)
    text = (
        "🎟 <b>VANILLA PASS</b>\n🎄 Сезон 1 — «Рождественский праздник»\n\n"
        f"⭐ Опыт: <b>{xp} XP</b>\n🏅 Уровень: <b>{level}/50</b>\n"
        f"🎲 Бонусные уровни: <b>{pass_bonus_level(p)}</b>\n"
        f"💎 Vanilla Plus: {'активен' if p.get('pass_plus') else 'не куплен'}\n\n"
        "Опыт начисляется только за выполнение квестов, а не за сами бои.\n"
        f"До следующего уровня: {PASS_LEVEL_XP - xp % PASS_LEVEL_XP} XP."
    )
    await replace_screen(callback.message, text, pass_keyboard(p), None)
    await callback.answer()

@dp.callback_query(F.data == "vpass:quests")
async def vpass_quests(callback: CallbackQuery):
    p = get_player(callback.from_user)
    d, s = p["pass_daily"], p["pass_season"]
    done = p["pass_done"]
    text = (
        "📋 <b>КВЕСТЫ VANILLA PASS</b>\n\n"
        f"Ежедневные:\n• Сыграть 3 боя — {min(d['battles'], 3)}/3 {'✅' if 'daily:battles' in done else ''}\n"
        f"• Победить 2 раза — {min(d['wins'], 2)}/2 {'✅' if 'daily:wins' in done else ''}\n\n"
        f"Сезонные:\n• Одержать 20 побед — {min(s['wins'], 20)}/20 {'✅' if 'season:wins' in done else ''}\n"
        f"• Открыть 5 ящиков — {min(s['boxes'], 5)}/5 {'✅' if 'season:boxes' in done else ''}\n\n"
        f"Твой опыт: <b>{p['pass_xp']} XP</b>\nXP начисляется автоматически после выполнения задания."
    )
    await replace_screen(callback.message, text, back_keyboard("vpass"), None)
    await callback.answer()

@dp.callback_query(F.data == "vpass:rewards")
async def vpass_rewards(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = (
        "🎁 <b>НАГРАДЫ СЕЗОНА</b>\n\n"
        "25 уровень:\n• Бесплатная дорожка — Омегаящик\n• Vanilla Plus — Кольт\n\n"
        "50 уровень:\n• Бесплатная дорожка — Осьминог Фэнг; если Фэнг уже открыт — скин «Колдунья Шелли», если он уже есть — легендарный боец. Если все легендарные бойцы открыты — 5000 монет.\n"
        "• Vanilla Plus — эксклюзивный скин «Корсар Кольт»\n\n"
        "Оба скина сезона эксклюзивные. После 50 уровня идут бонусные уровни."
    )
    await replace_screen(callback.message, text, pass_rewards_keyboard(p), None)
    await callback.answer()

@dp.callback_query(F.data == "vpass:buy")
async def vpass_buy(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if p.get("pass_plus"):
        await callback.answer("Vanilla Plus уже активен.", show_alert=True)
        return
    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="Vanilla Plus — сезон 1",
        description="Платная дорожка Vanilla Pass и бесплатный выбор одной из двух наград бонусного уровня.",
        payload=f"vanilla_plus:{callback.from_user.id}",
        currency="XTR",
        prices=[LabeledPrice(label="Vanilla Plus", amount=PASS_PRICE_STARS)],
    )
    await callback.answer("Счёт отправлен в личные сообщения.")

@dp.pre_checkout_query()
async def vpass_precheckout(query: PreCheckoutQuery):
    if (query.invoice_payload != f"vanilla_plus:{query.from_user.id}"
            or query.currency != "XTR" or query.total_amount != PASS_PRICE_STARS):
        await query.answer(ok=False, error_message="Не удалось проверить оплату Vanilla Plus.")
        return
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def vpass_payment(message: Message):
    payment = message.successful_payment
    if (payment.invoice_payload != f"vanilla_plus:{message.from_user.id}"
            or payment.currency != "XTR" or payment.total_amount != PASS_PRICE_STARS):
        await message.answer("Платёж получен, но данные счёта не совпали. Обратись к администратору.")
        return
    p = get_player(message.from_user)
    p["pass_plus"] = True
    await message.answer("🎉 Vanilla Plus активирован! Платная дорожка открыта.")

@dp.callback_query(F.data == "vpass:claim25free")
async def vpass_claim25free(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if pass_level(p) < 25 or "25free" in p["pass_rewards"]:
        await callback.answer("Награда недоступна или уже получена.", show_alert=True); return
    p["omega_boxes"] = p.get("omega_boxes", 0) + 1
    p["pass_rewards"].append("25free")
    await replace_screen(callback.message, "🎁 Ты получил Омегаящик!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")

@dp.callback_query(F.data == "vpass:claim25plus")
async def vpass_claim25plus(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if pass_level(p) < 25 or not p.get("pass_plus") or "25plus" in p["pass_rewards"]:
        await callback.answer("Награда недоступна.", show_alert=True); return
    if "colt" not in p["owned"]:
        p["owned"].append("colt")
        p["levels"]["colt"] = 1
    p["pass_rewards"].append("25plus")
    await replace_screen(callback.message, "🥊 Кольт добавлен в коллекцию!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")

@dp.callback_query(F.data == "vpass:claim50free")
async def vpass_claim50free(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if pass_level(p) < 50 or "50free" in p["pass_rewards"]:
        await callback.answer("Награда недоступна или уже получена.", show_alert=True); return
    if "fang" not in p["owned"]:
        p["owned"].append("fang"); p["levels"].setdefault("fang", 1)
        reward = "Осьминог Фэнг"
    elif "witch_shelly" not in p.get("pass_skins", []):
        p.setdefault("pass_skins", []).append("witch_shelly")
        reward = "эксклюзивный скин «Колдунья Шелли»"
    else:
        legendary = [k for k, b in BRAWLERS.items() if b.get("rarity") == "Легендарный" and k not in p["owned"]]
        if legendary:
            key = legendary[0]; p["owned"].append(key); p["levels"].setdefault(key, 1)
            reward = BRAWLERS[key]["name"]
        else:
            p["coins"] += 5000
            reward = "5000 монет"
    p["pass_rewards"].append("50free")
    await replace_screen(callback.message, f"🏆 Получена награда 50 уровня: {reward}!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")

@dp.callback_query(F.data == "vpass:claim50plus")
async def vpass_claim50plus(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if pass_level(p) < 50 or not p.get("pass_plus") or "50plus" in p["pass_rewards"]:
        await callback.answer("Награда недоступна.", show_alert=True); return
    p.setdefault("pass_skins", []).append("corsair_colt")
    p["pass_rewards"].append("50plus")
    await replace_screen(callback.message, "🏴‍☠️ Получен эксклюзивный скин «Корсар Кольт»!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")

@dp.callback_query(F.data == "vpass:bonus")
async def vpass_bonus(callback: CallbackQuery):
    p = get_player(callback.from_user)
    number = len(p.get("pass_bonus_claimed", [])) + 1
    if pass_bonus_level(p) < number:
        await callback.answer("Сначала заработай опыт для бонусного уровня.", show_alert=True); return
    rarity = random.choices(["обычная", "необычная", "редкая"], weights=[50, 35, 15])[0]
    reward = random.choice(BONUS_REWARDS[rarity])
    p["pass_bonus_pending"] = {"number": number, "rarity": rarity, "reward": reward}
    name_a, _, _, name_b, _, _, price = reward
    label_b = f"🎁 {name_b} — бесплатно с Plus" if p.get("pass_plus") else f"💎 {name_b} — {price} гемов"
    rows = [
        [InlineKeyboardButton(text=f"🎁 {name_a}", callback_data="vpass:bonus:free")],
        [InlineKeyboardButton(text=label_b, callback_data="vpass:bonus:paid")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="vpass:rewards")],
    ]
    await replace_screen(callback.message, f"🎲 <b>БОНУСНЫЙ УРОВЕНЬ {number}</b>\nРедкость: <b>{rarity}</b>\n\nВыбери только одну награду:", kb(rows), None)
    await callback.answer()

@dp.callback_query(F.data.in_({"vpass:bonus:free", "vpass:bonus:paid"}))
async def vpass_bonus_choose(callback: CallbackQuery):
    p = get_player(callback.from_user)
    pending = p.get("pass_bonus_pending")
    if not pending:
        await callback.answer("Открой бонусный уровень заново.", show_alert=True); return
    name_a, item_a, amount_a, name_b, item_b, amount_b, price = pending["reward"]
    paid = callback.data.endswith(":paid")
    if paid and not p.get("pass_plus"):
        if p["gems"] < price:
            await callback.answer(f"Не хватает {price} гемов.", show_alert=True); return
        p["gems"] -= price
    if paid and item_b == "epic_brawler":
        available = [k for k, b in BRAWLERS.items() if b.get("rarity") == "Эпический" and k not in p["owned"]]
        if available:
            key = available[0]; p["owned"].append(key); p["levels"].setdefault(key, 1)
            result = BRAWLERS[key]["name"]
        else:
            p["coins"] += 1000; result = "1000 монет (эпические бойцы уже открыты)"
    elif paid:
        pass_give(p, item_b, amount_b); result = name_b
    else:
        pass_give(p, item_a, amount_a); result = name_a
    p.setdefault("pass_bonus_claimed", []).append(pending["number"])
    p.pop("pass_bonus_pending", None)
    await replace_screen(callback.message, f"🎉 Получена награда: {result}!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


# ---------------------- НЕИЗВЕСТНЫЕ КНОПКИ -------------------

@dp.callback_query()
async def unknown_callback(callback: CallbackQuery):
    logger.warning(
        "UNMATCHED BUTTON: user=%s callback_data=%r",
        callback.from_user.id,
        callback.data
    )
    await callback.answer(
        "Эта кнопка пока не подключена. Напиши /start.",
        show_alert=True
    )


# ------------------------- WEBHOOK --------------------------

@app.get("/")
async def health():
    return {"status": "Vanilla Brawl is running"}


@app.post("/telegram")
async def telegram_webhook(request: Request):
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret, WEBHOOK_SECRET):
        raise HTTPException(status_code=403, detail="Invalid secret")
    data = await request.json()
    try:
        update = Update.model_validate(data, context={"bot": bot})
        await dp.feed_update(bot, update)
    except Exception:
        # Возвращаем Telegram успешный HTTP-ответ, чтобы он не зацикливал
        # повторную доставку одного и того же обновления.
        logger.exception("Ошибка обработки Telegram update")
    return {"ok": True}


@app.on_event("startup")
async def startup():
    webhook_url = f"{BASE_URL.rstrip('/')}/telegram"
    await bot.set_webhook(url=webhook_url, secret_token=WEBHOOK_SECRET)
    logger.info("Vanilla Brawl webhook установлен: %s", webhook_url)


@app.on_event("shutdown")
async def shutdown():
    await bot.delete_webhook()
    await bot.session.close()
    logger.info("Vanilla Brawl остановлен.")
