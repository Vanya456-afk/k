
import os
import asyncpg

from fastapi import FastAPI, Request, HTTPException
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Update,
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL")

if not BOT_TOKEN or not DATABASE_URL or not WEBHOOK_SECRET:
    raise RuntimeError("Не заданы обязательные переменные окружения!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
app = FastAPI()

db = None


# =========================
# БАЗА ДАННЫХ
# =========================

async def init_database():
    global db

    db = await asyncpg.create_pool(DATABASE_URL)

    async with db.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS players (
                user_id BIGINT PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                coins INTEGER DEFAULT 100,
                trophies INTEGER DEFAULT 0,
                wins INTEGER DEFAULT 0,
                losses INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS fighters (
                id SERIAL PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                rarity TEXT NOT NULL,
                health INTEGER NOT NULL,
                damage INTEGER NOT NULL
            )
        """)

        await conn.execute("""
            INSERT INTO fighters (name, rarity, health, damage)
            VALUES
            ('Шелли', 'Стартовый', 1000, 200),
            ('Нита', 'Редкий', 1200, 180),
            ('Кольт', 'Редкий', 900, 250),
            ('Булл', 'Редкий', 1800, 220),
            ('Брок', 'Редкий', 1000, 300)
            ON CONFLICT (name) DO NOTHING
        """)


async def register_player(user):
    async with db.acquire() as conn:
        await conn.execute("""
            INSERT INTO players
                (user_id, username, first_name)
            VALUES ($1, $2, $3)
            ON CONFLICT (user_id)
            DO UPDATE SET
                username = EXCLUDED.username,
                first_name = EXCLUDED.first_name
        """, user.id, user.username, user.first_name)


# =========================
# КЛАВИАТУРЫ
# =========================

def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="⚔️ Играть",
                callback_data="play"
            )
        ],
        [
            InlineKeyboardButton(
                text="🥊 Бойцы",
                callback_data="fighters"
            ),
            InlineKeyboardButton(
                text="👤 Профиль",
                callback_data="profile"
            )
        ],
        [
            InlineKeyboardButton(
                text="🛒 Магазин",
                callback_data="shop"
            ),
            InlineKeyboardButton(
                text="📦 Ящики",
                callback_data="boxes"
            )
        ],
        [
            InlineKeyboardButton(
                text="🏆 Рейтинг",
                callback_data="rating"
            )
        ]
    ])


def back_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="⬅️ Главное меню",
                callback_data="menu"
            )
        ]
    ])


# =========================
# КОМАНДЫ
# =========================

@dp.message(CommandStart())
async def start(message: Message):
    await register_player(message.from_user)

    await message.answer(
        "🔥 <b>VANILLA BRAWL</b>\n\n"
        "Добро пожаловать в мир сражений!\n"
        "Твой путь к вершине начинается здесь.",
        reply_markup=main_menu(),
        parse_mode="HTML"
    )


@dp.message(Command("menu"))
async def menu_command(message: Message):
    await register_player(message.from_user)

    await message.answer(
        "🎮 <b>VANILLA BRAWL</b>\n\nВыбери действие:",
        reply_markup=main_menu(),
        parse_mode="HTML"
    )


# =========================
# ОБРАБОТКА КНОПОК
# =========================

@dp.callback_query(F.data == "menu")
async def menu_callback(callback: CallbackQuery):
    await callback.message.edit_text(
        "🔥 <b>VANILLA BRAWL</b>\n\nВыбери действие:",
        reply_markup=main_menu(),
        parse_mode="HTML"
    )
    await callback.answer()


@dp.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery):
    async with db.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT * FROM players WHERE user_id = $1",
            callback.from_user.id
        )

    if not player:
        await register_player(callback.from_user)
        await callback.answer("Профиль создан!")
        return

    text = (
        "👤 <b>ТВОЙ ПРОФИЛЬ</b>\n\n"
        f"Игрок: {callback.from_user.first_name}\n"
        f"🪙 Монеты: {player['coins']}\n"
        f"🏆 Кубки: {player['trophies']}\n"
        f"⚔️ Победы: {player['wins']}\n"
        f"💀 Поражения: {player['losses']}"
    )

    await callback.message.edit_text(
        text,
        reply_markup=back_menu(),
        parse_mode="HTML"
    )
    await callback.answer()


@dp.callback_query(F.data == "fighters")
async def fighters(callback: CallbackQuery):
    async with db.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM fighters ORDER BY id"
        )

    text = "🥊 <b>КОЛЛЕКЦИЯ БОЙЦОВ</b>\n\n"

    for fighter in rows:
        text += (
            f"👊 <b>{fighter['name']}</b>\n"
            f"Редкость: {fighter['rarity']}\n"
            f"❤️ Здоровье: {fighter['health']}\n"
            f"💥 Урон: {fighter['damage']}\n\n"
        )

    await callback.message.edit_text(
        text,
        reply_markup=back_menu(),
        parse_mode="HTML"
    )
    await callback.answer()


@dp.callback_query(F.data == "play")
async def play(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="💀 Столкновение",
                callback_data="solo"
            )
        ],
        [
            InlineKeyboardButton(
                text="🔴🔵 3 на 3",
                callback_data="three"
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data="menu"
            )
        ]
    ])

    await callback.message.edit_text(
        "⚔️ <b>ВЫБЕРИ РЕЖИМ ИГРЫ</b>\n\n"
        "💀 Столкновение — каждый сам за себя.\n\n"
        "🔴🔵 3 на 3 — командное сражение.",
        reply_markup=keyboard,
        parse_mode="HTML"
    )

    await callback.answer()


@dp.callback_query(F.data.in_({"solo", "three"}))
async def select_mode(callback: CallbackQuery):
    mode = (
        "Столкновение"
        if callback.data == "solo"
        else "3 на 3"
    )

    await callback.message.edit_text(
        f"🎮 <b>{mode}</b>\n\n"
        "Система сражений готовится к запуску!\n"
        "В следующем этапе добавим подбор игроков "
        "и настоящие пошаговые бои.",
        reply_markup=back_menu(),
        parse_mode="HTML"
    )

    await callback.answer()


@dp.callback_query(F.data.in_({"shop", "boxes", "rating"}))
async def other_sections(callback: CallbackQuery):
    names = {
        "shop": "🛒 МАГАЗИН",
        "boxes": "📦 ЯЩИКИ",
        "rating": "🏆 РЕЙТИНГ"
    }

    await callback.message.edit_text(
        f"<b>{names[callback.data]}</b>\n\n"
        "Раздел будет добавлен в следующем обновлении!",
        reply_markup=back_menu(),
        parse_mode="HTML"
    )

    await callback.answer()


# =========================
# WEBHOOK И RENDER
# =========================

@app.on_event("startup")
async def on_startup():
    await init_database()

    if not RENDER_URL:
        raise RuntimeError("Не найден RENDER_EXTERNAL_URL")

    await bot.set_webhook(
        url=f"{RENDER_URL}/telegram",
        secret_token=WEBHOOK_SECRET,
        allowed_updates=dp.resolve_used_update_types()
    )


@app.on_event("shutdown")
async def on_shutdown():
    if db:
        await db.close()

    await bot.session.close()


@app.get("/")
async def health():
    return {"status": "ok", "game": "Vanilla Brawl"}


@app.post("/telegram")
async def telegram_webhook(request: Request):
    secret = request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token"
    )

    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403)

    data = await request.json()

    update = Update.model_validate(
        data,
        context={"bot": bot}
    )

    await dp.feed_update(bot, update)

    return {"ok": True}

