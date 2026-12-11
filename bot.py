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

# Обработчики подключаются из отдельных модулей пакета handlers.
import handlers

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
