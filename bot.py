
import os
import random
import logging
import hmac
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Update,
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile
)
from aiogram.exceptions import TelegramBadRequest

# ---------------- CONFIG ----------------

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
    raise RuntimeError(
        "WEBHOOK_SECRET может содержать только английские буквы, цифры, _ и -"
    )

PHOTO_PATH = Path(__file__).parent / "menu.png"

if not PHOTO_PATH.exists():
    raise RuntimeError("Не найдена фотография menu.png!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
app = FastAPI()

# ---------------- TEMPORARY DATA ----------------

players = {}
battles = {}


def get_player(user):
    if user.id not in players:
        players[user.id] = {
            "name": user.first_name or "Игрок",
            "coins": 100,
            "trophies": 0,
            "wins": 0,
            "losses": 0,
            "fighter": "Шелли"
        }

    players[user.id]["name"] = user.first_name or "Игрок"
    return players[user.id]


# ---------------- KEYBOARDS ----------------

def main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🎮 Играть",
                callback_data="play"
            ),
            InlineKeyboardButton(
                text="🥊 Бойцы",
                callback_data="fighters"
            )
        ],
        [
            InlineKeyboardButton(
                text="👤 Профиль",
                callback_data="profile"
            ),
            InlineKeyboardButton(
                text="🛒 Магазин",
                callback_data="shop"
            )
        ],
        [
            InlineKeyboardButton(
                text="🎁 Ящики",
                callback_data="boxes"
            ),
            InlineKeyboardButton(
                text="🏆 Рейтинг",
                callback_data="rating"
            )
        ]
    ])


def back_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data="menu"
            )
        ]
    ])


def mode_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="⚔️ Столкновение",
                callback_data="mode:showdown"
            )
        ],
        [
            InlineKeyboardButton(
                text="👥 3 на 3",
                callback_data="mode:3v3"
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data="menu"
            )
        ]
    ])


def battle_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="⚔️ Атаковать",
                callback_data="battle:attack"
            )
        ],
        [
            InlineKeyboardButton(
                text="💥 Супер",
                callback_data="battle:super"
            ),
            InlineKeyboardButton(
                text="💚 Лечение",
                callback_data="battle:heal"
            )
        ],
        [
            InlineKeyboardButton(
                text="🏳️ Сдаться",
                callback_data="battle:giveup"
            )
        ]
    ])


# ---------------- SCREEN SYSTEM ----------------

async def delete_old_message(message):
    try:
        await message.delete()
    except TelegramBadRequest:
        pass


async def show_photo_screen(message, text, keyboard):
    """Экран с фотографией и кнопками."""
    await delete_old_message(message)

    await bot.send_photo(
        chat_id=message.chat.id,
        photo=FSInputFile(PHOTO_PATH),
        caption=text,
        reply_markup=keyboard,
        parse_mode="Markdown"
    )


async def show_text_screen(message, text, keyboard):
    """Обычный экран без фотографии."""
    await delete_old_message(message)

    await bot.send_message(
        chat_id=message.chat.id,
        text=text,
        reply_markup=keyboard,
        parse_mode="Markdown"
    )


async def show_main_menu(chat_id, user):
    player = get_player(user)

    await bot.send_photo(
        chat_id=chat_id,
        photo=FSInputFile(PHOTO_PATH),
        caption=(
            f"⭐ **Vanilla Brawl**\n\n"
            f"Добро пожаловать, {player['name']}!\n\n"
            "Выбирай, что будем делать:"
        ),
        reply_markup=main_keyboard(),
        parse_mode="Markdown"
    )


# ---------------- START ----------------

@dp.message(F.text == "/start")
async def start(message: Message):
    await show_main_menu(
        message.chat.id,
        message.from_user
    )


@dp.message()
async def other_messages(message: Message):
    await message.answer(
        "Используй кнопки меню Vanilla Brawl.\n"
        "Чтобы открыть меню, напиши /start."
    )


# ---------------- MAIN MENU ----------------

@dp.callback_query(F.data == "menu")
async def menu(callback: CallbackQuery):
    await delete_old_message(callback.message)

    await show_main_menu(
        callback.message.chat.id,
        callback.from_user
    )

    await callback.answer()


# ---------------- PLAY ----------------

@dp.callback_query(F.data == "play")
async def play(callback: CallbackQuery):
    await show_photo_screen(
        callback.message,
        "🎮 **Выбор режима**\n\n"
        "Выбери режим игры:",
        mode_keyboard()
    )

    await callback.answer()


# ---------------- PROFILE ----------------

@dp.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery):
    p = get_player(callback.from_user)

    text = (
        f"👤 **Профиль игрока**\n\n"
        f"Имя: {p['name']}\n"
        f"🥊 Боец: {p['fighter']}\n"
        f"🏆 Кубки: {p['trophies']}\n"
        f"🪙 Монеты: {p['coins']}\n"
        f"✅ Победы: {p['wins']}\n"
        f"❌ Поражения: {p['losses']}"
    )

    await show_photo_screen(
        callback.message,
        text,
        back_keyboard()
    )

    await callback.answer()


# ---------------- FIGHTERS ----------------

@dp.callback_query(F.data == "fighters")
async def fighters(callback: CallbackQuery):
    await show_text_screen(
        callback.message,
        "🥊 **Твои бойцы**\n\n"
        "⭐ Шелли — начальный боец.\n\n"
        "Другие бойцы появятся в следующих обновлениях!",
        back_keyboard()
    )

    await callback.answer()


# ---------------- SHOP ----------------

@dp.callback_query(F.data == "shop")
async def shop(callback: CallbackQuery):
    await show_text_screen(
        callback.message,
        "🛒 **Магазин**\n\n"
        "Магазин пока находится в разработке.",
        back_keyboard()
    )

    await callback.answer()


# ---------------- BOXES ----------------

@dp.callback_query(F.data == "boxes")
async def boxes(callback: CallbackQuery):
    await show_text_screen(
        callback.message,
        "🎁 **Ящики**\n\n"
        "Система ящиков появится в следующих обновлениях.",
        back_keyboard()
    )

    await callback.answer()


# ---------------- RATING ----------------

@dp.callback_query(F.data == "rating")
async def rating(callback: CallbackQuery):
    if not players:
        text = "🏆 Пока никто не играет."
    else:
        sorted_players = sorted(
            players.values(),
            key=lambda p: p["trophies"],
            reverse=True
        )

        text = "🏆 **Рейтинг Vanilla Brawl**\n\n"

        for i, p in enumerate(sorted_players[:10], start=1):
            text += (
                f"{i}. {p['name']} — "
                f"{p['trophies']} кубков\n"
            )

    await show_photo_screen(
        callback.message,
        text,
        back_keyboard()
    )

    await callback.answer()


# ---------------- BATTLE ----------------

def battle_text(battle):
    return (
        "⚔️ **БОЙ НАЧАЛСЯ!**\n\n"
        f"🥊 Твой боец: Шелли\n"
        f"❤️ Твоё здоровье: {battle['hp']}\n\n"
        "👾 Противник: Вражеский боец\n"
        f"❤️ Здоровье противника: {battle['enemy_hp']}\n\n"
        "Выбирай действие:"
    )


@dp.callback_query(F.data.startswith("mode:"))
async def start_battle(callback: CallbackQuery):
    get_player(callback.from_user)

    user_id = callback.from_user.id
    mode = callback.data.split(":")[1]

    if user_id in battles:
        await callback.answer(
            "Ты уже участвуешь в бою!",
            show_alert=True
        )
        return

    enemy_hp = 500 if mode == "showdown" else 900

    battles[user_id] = {
        "hp": 1000,
        "enemy_hp": enemy_hp,
        "super_used": False,
        "mode": mode
    }

    await show_text_screen(
        callback.message,
        battle_text(battles[user_id]),
        battle_keyboard()
    )

    await callback.answer("Бой начался!")


@dp.callback_query(F.data.startswith("battle:"))
async def battle_action(callback: CallbackQuery):
    user_id = callback.from_user.id
    p = get_player(callback.from_user)

    if user_id not in battles:
        await callback.answer(
            "Сначала начни бой!",
            show_alert=True
        )
        return

    battle = battles[user_id]
    action = callback.data.split(":")[1]

    # Сдача
    if action == "giveup":
        del battles[user_id]
        p["losses"] += 1

        await show_text_screen(
            callback.message,
            "🏳️ **Ты сдался!**\n\n"
            "Возвращайся в главное меню.",
            back_keyboard()
        )

        await callback.answer()
        return

    # Атака
    if action == "attack":
        damage = random.randint(80, 150)
        battle["enemy_hp"] -= damage
        result = f"⚔️ Ты нанёс {damage} урона!"

    # Супер
    elif action == "super":
        if battle["super_used"]:
            await callback.answer(
                "Супер уже использован!",
                show_alert=True
            )
            return

        damage = random.randint(180, 250)
        battle["enemy_hp"] -= damage
        battle["super_used"] = True

        result = f"💥 Супер! Нанесено {damage} урона!"

    # Лечение
    elif action == "heal":
        heal = random.randint(100, 200)
        old_hp = battle["hp"]

        battle["hp"] = min(
            1000,
            battle["hp"] + heal
        )

        result = (
            f"💚 Восстановлено "
            f"{battle['hp'] - old_hp} здоровья!"
        )

    else:
        await callback.answer()
        return

    # Победа
    if battle["enemy_hp"] <= 0:
        del battles[user_id]

        p["wins"] += 1
        p["trophies"] += 8
        p["coins"] += 20

        await show_text_screen(
            callback.message,
            f"🏆 **ПОБЕДА!**\n\n"
            f"{result}\n\n"
            "Ты получил:\n"
            "🏆 +8 кубков\n"
            "🪙 +20 монет",
            back_keyboard()
        )

        await callback.answer("Победа!")
        return

    # Ответ противника
    enemy_damage = random.randint(50, 110)
    battle["hp"] -= enemy_damage

    # Поражение
    if battle["hp"] <= 0:
        del battles[user_id]
        p["losses"] += 1

        await show_text_screen(
            callback.message,
            "💀 **ПОРАЖЕНИЕ!**\n\n"
            f"{result}\n\n"
            "Твой боец проиграл.",
            back_keyboard()
        )

        await callback.answer("Поражение!")
        return

    # Продолжение боя
    await show_text_screen(
        callback.message,
        battle_text(battle)
        + f"\n\n{result}\n"
        + f"👾 Противник нанёс тебе {enemy_damage} урона.",
        battle_keyboard()
    )

    await callback.answer()


# ---------------- WEBHOOK ----------------

@app.get("/")
async def health():
    return {
        "status": "Vanilla Brawl is running",
        "database": False
    }


@app.post("/telegram")
async def telegram_webhook(request: Request):
    secret = request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token",
        ""
    )

    if not hmac.compare_digest(secret, WEBHOOK_SECRET):
        raise HTTPException(
            status_code=403,
            detail="Invalid secret"
        )

    data = await request.json()

    update = Update.model_validate(
        data,
        context={"bot": bot}
    )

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
        
