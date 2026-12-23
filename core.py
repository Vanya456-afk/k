import os
import json
import random
import logging
import hmac
import html
from datetime import date, timedelta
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
# VANILLA BRAWL — release version (PostgreSQL player storage)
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
    "angel_menu": ROOT / "images" / "angel_menu.png",
    "demon_menu": ROOT / "images" / "demon_menu.png",
    "angel_gift": ROOT / "images" / "angel_gift.png",
    "demon_gift": ROOT / "images" / "demon_gift.png",
    "shop": ROOT / "images" / "season2_shop.png",
    "fighters": ROOT / "brawlers.png",
    "profile": ROOT / "profile.png",
    "rating": ROOT / "leaderboard.png",
    "vanilla_pass": ROOT / "images" / "season2.png",
    "trophy_road": ROOT / "images" / "trophy_road.png",
    "mode_select": ROOT / "images" / "mode_select.png",
    "season2": ROOT / "images" / "season2.png",
    "season2_shop": ROOT / "images" / "season2_shop.png",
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
        message = event.message
        if message and message.chat.type in ("group", "supergroup"):
            owner_id = screen_owners.get((message.chat.id, message.message_id))
            if owner_id is None:
                await event.answer("Это старое меню. Напиши /start, чтобы открыть своё.", show_alert=True)
                return None
            if not event.from_user or event.from_user.id != owner_id:
                await event.answer("Это меню другого игрока. Напиши /start, чтобы открыть своё.", show_alert=True)
                return None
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
        "description": "Рокер на драконе. Эксклюзивный боец."
    },
    "melody": {
        "name": "Мелоди", "rarity": "Мифический",
        "health": 1150, "damage": 220, "price": 0,
        "description": "Музыкальная звезда с мощными атаками."
    },
    "kit": {
        "name": "Кит", "rarity": "Мифический",
        "health": 1200, "damage": 230, "price": 0,
        "description": "Эксклюзивный персонаж Vanilla VIP."
    },
    "maisie": {
        "name": "Мэйси", "rarity": "Эпический",
        "health": 1250, "damage": 210, "price": 0,
        "description": "Меткий боец с мощными дальними атаками."
    },
    "edgar": {"name": "Эдгар", "rarity": "Эпический", "health": 1050, "damage": 230, "price": 0, "description": "Прыгает к противникам и атакует быстрыми ударами."},
    "juju": {"name": "Джу Джу", "rarity": "Мифический", "health": 1100, "damage": 220, "price": 0, "description": "Управляет стихиями и атакует на расстоянии."},
    "shade": {"name": "Шейд", "rarity": "Эпический", "health": 1200, "damage": 215, "price": 0, "description": "Призрачный боец, способный проходить сквозь препятствия."},
    "buster": {"name": "Бастер", "rarity": "Мифический", "health": 1750, "damage": 190, "price": 0, "description": "Защищает команду и отражает атаки."},
    "eight_bit": {"name": "8-Бит", "rarity": "Сверхредкий", "health": 1600, "damage": 205, "price": 0, "description": "Мощный игровой автомат с усиленным уроном."},
    "gene": {"name": "Джин", "rarity": "Мифический", "health": 1250, "damage": 205, "price": 0, "description": "Магический боец, притягивающий противников."},
    "larry_lawrie": {"name": "Ларри и Лори", "rarity": "Мифический", "health": 1350, "damage": 215, "price": 0, "description": "Дуэт братьев-полицейских. Сражаются вместе."},
    "lily": {"name": "Лили", "rarity": "Мифический", "health": 1300, "damage": 235, "price": 0, "description": "Скрытная боец ближнего боя."},
    "max": {"name": "Макс", "rarity": "Мифический", "health": 1200, "damage": 210, "price": 0, "description": "Быстрая героиня, усиливающая темп команды."},
    "willow": {"name": "Виллоу", "rarity": "Мифический", "health": 1150, "damage": 200, "price": 0, "description": "Управляет разумом противников."},
    "otis": {"name": "Отис", "rarity": "Мифический", "health": 1250, "damage": 215, "price": 0, "description": "Морской художник, способный обезоружить врага."},
    "colette": {"name": "Колетт", "rarity": "Эпический", "health": 1150, "damage": 225, "price": 0, "description": "Охотится за коллекционными трофеями."},
    "emz": {"name": "Эмз", "rarity": "Эпический", "health": 1250, "damage": 205, "price": 0, "description": "Атакует облаком едкого лака для волос."},
    "gus": {"name": "Гас", "rarity": "Сверхредкий", "health": 1200, "damage": 185, "price": 0, "description": "Создаёт духов и защитные щиты."},
    "meg": {"name": "Мэг", "rarity": "Легендарный", "health": 1300, "damage": 225, "price": 0, "description": "Сражается в боевом меха-костюме."},
    "amber": {"name": "Амбер", "rarity": "Легендарный", "health": 1150, "damage": 245, "price": 0, "description": "Управляет огнём и поджигает поле боя."},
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

# PostgreSQL — постоянное хранилище прогресса игроков.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
db_pool = None

async def init_database():
    global db_pool
    if not DATABASE_URL:
        logger.warning("DATABASE_URL не задан: бот временно работает без сохранения прогресса.")
        return
    import asyncpg
    db_pool = await asyncpg.create_pool(dsn=DATABASE_URL, min_size=1, max_size=5, command_timeout=15)
    async with db_pool.acquire() as conn:
        await conn.execute("CREATE TABLE IF NOT EXISTS players (user_id BIGINT PRIMARY KEY, data JSONB NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        await conn.execute("CREATE TABLE IF NOT EXISTS secret_santa (id INTEGER PRIMARY KEY CHECK (id = 1), data JSONB NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        await conn.execute("CREATE TABLE IF NOT EXISTS vanilla_news (message_id BIGINT PRIMARY KEY, published_at TIMESTAMPTZ NOT NULL, text TEXT NOT NULL)")
        rows = await conn.fetch("SELECT user_id, data FROM players")
    loaded = 0
    for row in rows:
        data = row["data"]
        if isinstance(data, str):
            data = json.loads(data)
        players[int(row["user_id"])] = data
        loaded += 1
    logger.info("PostgreSQL подключён. Загружено игроков: %s", loaded)

async def save_player(user_id):
    if db_pool is None:
        logger.error("Прогресс игрока %s НЕ сохранён: DATABASE_URL не настроен.", user_id)
        return
    player = players.get(int(user_id))
    if player is None:
        return
    payload = json.dumps(player, ensure_ascii=False, separators=(",", ":"))
    async with db_pool.acquire() as conn:
        await conn.execute("INSERT INTO players (user_id, data, updated_at) VALUES ($1, $2::jsonb, NOW()) ON CONFLICT (user_id) DO UPDATE SET data = EXCLUDED.data, updated_at = NOW()", int(user_id), payload)

async def close_database():
    global db_pool
    if db_pool is not None:
        await db_pool.close()
        db_pool = None

# В группах каждое игровое меню закрепляется за создавшим его игроком.
screen_owners = {}


def battle_text(battle):
    """Формирует актуальное состояние боя для Telegram."""
    mode = MODES.get(battle.get("mode"), {})
    brawler = battle.get("brawler", {})
    allies = battle.get("allies", [])
    lines = [
        f"🎮 Режим: <b>{html.escape(str(mode.get('name', 'Бой')))}</b>",
        f"🥊 Боец: <b>{html.escape(str(brawler.get('name', 'Неизвестно')))}</b>",
        "",
        f"❤️ Твоё здоровье: <b>{max(0, int(battle.get('hp', 0)))}/{int(brawler.get('health', 0))}</b>",
        f"👾 Здоровье врага: <b>{max(0, int(battle.get('enemy_hp', 0)))}</b>",
        f"💥 Урон: <b>{int(brawler.get('damage', 0))}</b>",
        f"✨ Супер: {'использован' if battle.get('super_used') else 'готов'}",
    ]
    if allies:
        lines.extend(["", "<b>Напарники:</b>"])
        for ally in allies:
            lines.append(
                f"👥 {html.escape(str(ally.get('name', 'Боец')))} — "
                f"❤️ {max(0, int(ally.get('hp', 0)))}"
            )
    return "\n".join(lines)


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
            "mastery": {},
            "skins": {"shelly": ["classic"]},
            "equipped_skins": {"shelly": "classic"},
            "claimed_achievements": [],
            "promo_codes": [],
            "daily_gift_date": "",
            "daily_gift_streak": 0,
            "daily_shop_date": "",
            "daily_shop_claimed": False,
            "vanilla_id": f"VB-{uid}",

        }
    players[uid]["name"] = user.first_name or "Игрок"
    players[uid]["username"] = (user.username or "").lower()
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


TROPHY_ROAD_REWARDS = {
    100: ("coins", 100, "100 монет"),
    250: ("power_points", 100, "100 очков силы"),
    500: ("gems", 5, "5 гемов"),
    750: ("small_box", 1, "Малый ящик"),
    1250: ("coins", 250, "250 монет"),
    1500: ("gems", 10, "10 гемов"),
    1750: ("big_box", 1, "Большой ящик"),
    2500: ("coins", 500, "500 монет"),
    3000: ("gems", 15, "15 гемов"),
    4000: ("mega_box", 1, "Мегаящик"),
    5000: ("omega_box", 1, "Омегаящик"),
}


def trophy_road_rewards(player):
    rewards = []
    for threshold, key in ((1000, "fang"), (2000, "crow")):
        if player["trophies"] >= threshold and key not in player["claimed_road"]:
            rewards.append((threshold, key))
    return rewards


def unlock_trophy_road(player):
    messages = []
    claimed = player.setdefault("claimed_road", [])
    for threshold, (kind, amount, label) in TROPHY_ROAD_REWARDS.items():
        reward_id = f"reward_{threshold}"
        if player.get("trophies", 0) >= threshold and reward_id not in claimed:
            pass_give(player, kind, amount)
            claimed.append(reward_id)
            messages.append(f"🏆 Путь к славе: {threshold} кубков — {label}!")
    for threshold, key in ((1000, "fang"), (2000, "crow")):
        if player["trophies"] >= threshold and key not in claimed:
            if key not in player["owned"]:
                player["owned"].append(key)
                player.setdefault("levels", {}).setdefault(key, 1)
            claimed.append(key)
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
        [InlineKeyboardButton(text="🎯 Достижения", callback_data="achievements")],
        [InlineKeyboardButton(text="🎄 Предновогодний календарь", callback_data="winter_calendar")],
        [InlineKeyboardButton(text="📰 Новости Vanilla Brawl", callback_data="vanilla_news")],
        [InlineKeyboardButton(text="📋 Ежедневные задания", callback_data="missions")],
        [InlineKeyboardButton(text="📅 Еженедельные испытания", callback_data="weekly")],
        [InlineKeyboardButton(text="📚 Коллекция бойцов", callback_data="collection")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="🎲 Случайный боец", callback_data="random_fighter"),
         InlineKeyboardButton(text="🎮 Случайный режим", callback_data="random_mode")],
        [InlineKeyboardButton(text="👥 Друзья и кланы", callback_data="social")],
        [InlineKeyboardButton(text="😇😈 Битва Ангелов и Демонов", callback_data="events")],
        [InlineKeyboardButton(text="🎟 Промокоды", callback_data="promos")],
        [InlineKeyboardButton(text="🎅 Тайный Санта", callback_data="santa:screen")],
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
        mastery = p.setdefault("mastery", {}).get(key, 0)
        tier = "Бронза" if mastery < 100 else ("Серебро" if mastery < 200 else "Золото")
        rows.append([InlineKeyboardButton(
            text=f"{mark}{b['name']} · ур. {level} · 🏅 {tier} {mastery}",
            callback_data=f"select:{key}"
        )])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return kb(rows)


def shop_keyboard(uid):
    p = players[uid]
    rows = [
        [InlineKeyboardButton(text="🎁 Купить ящики", callback_data="boxes")],
        [InlineKeyboardButton(text="🌟 Купить старр-дропы", callback_data="stardrops")],
        [InlineKeyboardButton(text="🎨 Скины", callback_data="shop:skins")],
        [InlineKeyboardButton(text="🔥 Специальные акции", callback_data="special_actions")],
        [InlineKeyboardButton(text="🎄 Предновогодние акции", callback_data="winter_offers")],
        [InlineKeyboardButton(text="🔥 Акции дня", callback_data="dailyshop")],
        [InlineKeyboardButton(text="🎁 Ежедневные награды", callback_data="dailygift")],
    ]
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return kb(rows)


def boxes_keyboard(uid=None):
    rows = []
    for key, data in BOXES.items():
        rows.append([InlineKeyboardButton(
            text=f"🎁 {data['name']} — {data['price']} 🪙",
            callback_data=f"box:{key}"
        )])
    player = players.get(int(uid), {}) if uid is not None else {}
    inventory = [
        ("small_boxes", "bonus_small", "Малый ящик"),
        ("big_boxes", "bonus_big", "Большой ящик"),
        ("mega_boxes", "bonus_mega", "Мегаящик"),
        ("omega_boxes", "bonus_omega", "Омегаящик"),
    ]
    for field, callback, label in inventory:
        count = player.get(field, 0)
        if count > 0:
            rows.append([InlineKeyboardButton(
                text=f"🎁 Открыть {label} бесплатно ×{count}",
                callback_data=f"box:{callback}"
            )])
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
        [InlineKeyboardButton(text="🏅 Мастерство бойца", callback_data=f"mastery:{key}")],
        [InlineKeyboardButton(text="⬅️ К бойцам", callback_data="fighters")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ])


# ------------------------- ЭКРАНЫ / ФОТО -------------------

async def safe_delete(message):
    screen_owners.pop((message.chat.id, message.message_id), None)
    try:
        await message.delete()
    except Exception:
        pass


async def send_screen(chat_id, text, keyboard, image="menu", owner_id=None):
    # image=None означает текстовый экран: например, бой или открытие ящика.
    if image is None:
        sent = await bot.send_message(chat_id=chat_id, text=text, reply_markup=keyboard)
        if owner_id is not None and sent.chat.type in ("group", "supergroup"):
            screen_owners[(sent.chat.id, sent.message_id)] = owner_id
        return

    path = IMAGES.get(image, IMAGES["menu"])
    if not path.exists():
        path = IMAGES["menu"]

    if path.exists():
        sent = await bot.send_photo(
            chat_id=chat_id,
            photo=FSInputFile(path),
            caption=text,
            reply_markup=keyboard
        )
    else:
        sent = await bot.send_message(chat_id=chat_id, text=text, reply_markup=keyboard)
    if owner_id is not None and sent.chat.type in ("group", "supergroup"):
        screen_owners[(sent.chat.id, sent.message_id)] = owner_id


async def replace_screen(message, text, keyboard, image="menu"):
    owner_id = screen_owners.pop((message.chat.id, message.message_id), None)
    await safe_delete(message)
    await send_screen(message.chat.id, text, keyboard, image, owner_id=owner_id)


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
        ("angel_menu" if p.get("faction") == "angel" else "demon_menu" if p.get("faction") == "demon" else "menu"),
        owner_id=user.id
    )





# ------------------------- VANILLA FEATURES -------------------------

def feature_mastery_win(player):
    key = player.get("fighter", "shelly")
    mastery = player.setdefault("mastery", {})
    mastery[key] = mastery.get(key, 0) + 20
    return mastery[key]


def feature_check_achievements(player):
    checks = [
        ("first_win", "Первая победа", player.get("wins", 0) >= 1, 100),
        ("wins_10", "Боец арены", player.get("wins", 0) >= 10, 300),
        ("wins_50", "Легенда арены", player.get("wins", 0) >= 50, 1000),
        ("trophies_100", "Первые кубки", player.get("trophies", 0) >= 100, 150),
        ("trophies_500", "Путь к вершине", player.get("trophies", 0) >= 500, 500),
        ("fighters_5", "Коллекционер", len(player.get("owned", [])) >= 5, 500),
        ("boxes_10", "Любитель сюрпризов", player.get("boxes_opened", 0) >= 10, 250),
    ]
    messages = []
    claimed = player.setdefault("claimed_achievements", [])
    for aid, title, done, reward in checks:
        if done and aid not in claimed:
            claimed.append(aid)
            player["coins"] = player.get("coins", 0) + reward
            messages.append(f"🏅 {title}: +{reward} монет")
    return messages


def feature_skin_catalog():
    return {
        "classic": {"name": "Классический", "price": 0},
        "gold": {"name": "Золотой", "price": 500},
        "neon": {"name": "Неоновый", "price": 900},
        "ice": {"name": "Ледяной", "price": 1200},
        "hacker": {"name": "Взломщик Кит", "price": 0},
    }

# ------------------------- START ----------------------------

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
    return max(0, pass_level(p) - 70)

def vip_active(player):
    expires = player.get("vanilla_vip_until")
    if not expires:
        return False
    try:
        return date.today() <= date.fromisoformat(expires)
    except (TypeError, ValueError):
        return False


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
            p["pass_xp"] = p.get("pass_xp", 0) + (xp * 2 if vip_active(p) else xp)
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

PASS_TRACK_REWARDS = {
    5: {"free": ("coins", 100, "100 монет"), "plus": ("coins", 150, "150 монет")},
    10: {"free": ("power_points", 50, "50 очков силы"), "plus": ("gems", 5, "5 гемов")},
    15: {"free": ("gems", 3, "3 гема"), "plus": ("power_points", 150, "150 очков силы")},
    20: {"free": ("small_box", 1, "Малый ящик"), "plus": ("big_box", 1, "Большой ящик")},
    30: {"free": ("coins", 200, "200 монет"), "plus": ("gems", 10, "10 гемов")},
    35: {"free": ("power_points", 100, "100 очков силы"), "plus": ("power_points", 250, "250 очков силы")},
    40: {"free": ("gems", 5, "5 гемов"), "plus": ("mega_box", 1, "Мегаящик")},
    45: {"free": ("mega_box", 1, "Мегаящик"), "plus": ("omega_box", 1, "Омегаящик")},
    55: {"free": ("coins", 500, "500 монет"), "plus": ("gems", 25, "25 гемов")},
    60: {"free": ("power_points", 300, "300 очков силы"), "plus": ("mega_box", 2, "2 Мегаящика")},
    65: {"free": ("gems", 15, "15 гемов"), "plus": ("omega_box", 1, "Омегаящик")},
}


def pass_rewards_keyboard(p):
    rows = []
    claimed = p.setdefault("pass_track_claimed", [])
    level = pass_level(p)
    for milestone, tracks in PASS_TRACK_REWARDS.items():
        if level >= milestone and f"{milestone}:free" not in claimed:
            rows.append([InlineKeyboardButton(
                text=f"🎁 Забрать бесплатную награду · {milestone} ур.",
                callback_data=f"vpass:claim:{milestone}:free"
            )])
        if level >= milestone and p.get("pass_plus") and f"{milestone}:plus" not in claimed:
            rows.append([InlineKeyboardButton(
                text=f"⭐ Забрать Plus-награду · {milestone} ур.",
                callback_data=f"vpass:claim:{milestone}:plus"
            )])
    if level >= 25 and "25free" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🎁 Забрать Омегаящик (25)", callback_data="vpass:claim25free")])
    if level >= 25 and p.get("pass_plus") and "25plus" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🥊 Забрать Кольта (25)", callback_data="vpass:claim25plus")])
    if level >= 50 and "50free" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🏆 Забрать награду (50)", callback_data="vpass:claim50free")])
    if level >= 50 and p.get("pass_plus") and "50plus" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🏴‍☠️ Забрать Корсара Кольта", callback_data="vpass:claim50plus")])
    if level >= 70 and "70angels" not in p.setdefault("pass_rewards", []):
        rows.append([InlineKeyboardButton(text="😇 Забрать Ангелов Ларри и Лори · 70 ур.", callback_data="vpass:claim70")])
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

OFFERS = {
    "melody_champion": {"name": "Мелоди + титул «Чемпион бета теста»", "price": 199},
    "thanks_titles": {"name": "4 титула: Спасибо, Эдгар / Кольт / Ворон / Эль Примо", "price": 0},
    "release_gift": {"name": "105 гемов + 105 монет + 105 очков силы", "price": 0},
    "release_title": {"name": "Титул «Релиз Vanilla Brawl»", "price": 499},
}


def offers_keyboard(player):
    rows = []
    for key, offer in OFFERS.items():
        label = "БЕСПЛАТНО" if offer["price"] == 0 else f'{offer["price"]} 💎'
        if key not in player.setdefault("claimed_offers", []):
            rows.append([InlineKeyboardButton(
                text=f'🎁 {offer["name"]} — {label}',
                callback_data=f"offer:{key}"
            )])
        else:
            rows.append([InlineKeyboardButton(
                text=f'✅ {offer["name"]} — получено',
                callback_data="offers"
            )])
    rows += [
        [InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")]
    ]
    return kb(rows)
