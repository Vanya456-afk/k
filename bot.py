
import os
import random
import logging
import hmac

from fastapi import FastAPI, Request, HTTPException
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Update,
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Настройки
BOT_TOKEN = os.getenv("BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
BASE_URL = os.getenv("RENDER_EXTERNAL_URL")

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в Render Environment!")

if not BASE_URL:
    raise RuntimeError("Render не передал RENDER_EXTERNAL_URL!")

if not WEBHOOK_SECRET:
    raise RuntimeError("Не задан WEBHOOK_SECRET в Render Environment!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
app = FastAPI()

# Временное хранение данных — без базы данных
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
    return players[user.id]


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


@dp.message(F.text == "/start")
async def start(message: Message):
    player = get_player(message.from_user)

    await message.answer(
        f"⭐ Добро пожаловать в Vanilla Brawl, {player['name']}!\n\n"
        "Выбирай, что будем делать:",
        reply_markup=main_keyboard()
    )


@dp.message()
async def other_messages(message: Message):
    await message.answer(
        "Используй кнопки меню, чтобы играть в Vanilla Brawl.",
        reply_markup=main_keyboard()
    )


@dp.callback_query(F.data == "menu")
async def menu(callback: CallbackQuery):
    get_player(callback.from_user)

    await callback.message.edit_text(
        "⭐ **Vanilla Brawl**\n\nГлавное меню:",
        reply_markup=main_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


@dp.callback_query(F.data == "play")
async def play(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="⚔️ Столкновение",
            callback_data="mode:showdown"
        )],
        [InlineKeyboardButton(
            text="👥 3 на 3",
            callback_data="mode:3v3"
        )],
        [InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data="menu"
        )]
    ])

    await callback.message.edit_text(
        "🎮 **Выбор режима**\n\nВыбери режим игры:",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )
    await callback.answer()


@dp.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery):
    p = get_player(callback.from_user)

    await callback.message.edit_text(
        f"👤 **Профиль игрока**\n\n"
        f"Имя: {p['name']}\n"
        f"🥊 Боец: {p['fighter']}\n"
        f"🏆 Кубки: {p['trophies']}\n"
        f"🪙 Монеты: {p['coins']}\n"
        f"✅ Победы: {p['wins']}\n"
        f"❌ Поражения: {p['losses']}",
        reply_markup=back_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


@dp.callback_query(F.data == "fighters")
async def fighters(callback: CallbackQuery):
    await callback.message.edit_text(
        "🥊 **Твои бойцы**\n\n"
        "⭐ Шелли — начальный боец.\n\n"
        "Других бойцов добавим в следующих обновлениях!",
        reply_markup=back_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


@dp.callback_query(F.data == "shop")
async def shop(callback: CallbackQuery):
    await callback.message.edit_text(
        "🛒 **Магазин**\n\n"
        "Магазин пока находится в разработке.",
        reply_markup=back_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


@dp.callback_query(F.data == "boxes")
async def boxes(callback: CallbackQuery):
    await callback.message.edit_text(
        "🎁 **Ящики**\n\n"
        "Система ящиков появится в следующих обновлениях.",
        reply_markup=back_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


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
            text += f"{i}. {p['name']} — {p['trophies']} кубков\n"

    await callback.message.edit_text(
        text,
        reply_markup=back_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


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


def battle_text(battle):
    return (
        f"⚔️ **Бой начался!**\n\n"
        f"Твой боец: Шелли\n"
        f"❤️ Твоё здоровье: {battle['hp']}\n\n"
        f"👾 Противник: Вражеский боец\n"
        f"❤️ Здоровье противника: {battle['enemy_hp']}\n\n"
        f"Выбирай действие:"
    )


@dp.callback_query(F.data.startswith("mode:"))
async def start_battle(callback: CallbackQuery):
    p = get_player(callback.from_user)
    mode = callback.data.split(":")[1]

    if callback.from_user.id in battles:
        await callback.answer("Ты уже участвуешь в бою!", show_alert=True)
        return

    enemy_hp = 500 if mode == "showdown" else 900

    battles[callback.from_user.id] = {
        "hp": 1000,
        "enemy_hp": enemy_hp,
        "super_used": False,
        "mode": mode
    }

    await callback.message.edit_text(
        battle_text(battles[callback.from_user.id]),
        reply_markup=battle_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer("Бой начался!")


@dp.callback_query(F.data.startswith("battle:"))
async def battle_action(callback: CallbackQuery):
    user_id = callback.from_user.id
    p = get_player(callback.from_user)

    if user_id not in battles:
        await callback.answer("Сначала начни бой!", show_alert=True)
        return

    battle = battles[user_id]
    action = callback.data.split(":")[1]

    if action == "giveup":
        del battles[user_id]
        p["losses"] += 1

        await callback.message.edit_text(
            "🏳️ Ты сдался!\n\n"
            "Возвращайся в главное меню.",
            reply_markup=back_keyboard()
        )
        await callback.answer()
        return

    if action == "attack":
        damage = random.randint(80, 150)
        battle["enemy_hp"] -= damage
        result = f"⚔️ Ты нанёс {damage} урона!"

    elif action == "super":
        if battle["super_used"]:
            await callback.answer("Супер уже использован!", show_alert=True)
            return

        damage = random.randint(180, 250)
        battle["enemy_hp"] -= damage
        battle["super_used"] = True
        result = f"💥 Супер! Нанесено {damage} урона!"

    elif action == "heal":
        heal = random.randint(100, 200)
        old_hp = battle["hp"]
        battle["hp"] = min(1000, battle["hp"] + heal)
        result = f"💚 Восстановлено {battle['hp'] - old_hp} здоровья!"

    else:
        await callback.answer()
        return

    if battle["enemy_hp"] <= 0:
        del battles[user_id]
        p["wins"] += 1
        p["trophies"] += 8
        p["coins"] += 20

        await callback.message.edit_text(
            f"🏆 **ПОБЕДА!**\n\n"
            f"{result}\n\n"
            "Ты получил:\n"
            "🏆 +8 кубков\n"
            "🪙 +20 монет",
            reply_markup=back_keyboard(),
            parse_mode="Markdown"
        )
        await callback.answer("Победа!")
        return

    enemy_damage = random.randint(50, 110)
    battle["hp"] -= enemy_damage

    if battle["hp"] <= 0:
        del battles[user_id]
        p["losses"] += 1

        await callback.message.edit_text(
            f"💀 **ПОРАЖЕНИЕ!**\n\n"
            f"{result}\n"
            "Твой боец проиграл.",
            reply_markup=back_keyboard(),
            parse_mode="Markdown"
        )
        await callback.answer("Поражение!")
        return

    await callback.message.edit_text(
        battle_text(battle) + f"\n\n{result}\n"
        f"👾 Противник нанёс тебе {enemy_damage} урона.",
        reply_markup=battle_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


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
        url=f"{BASE_URL}/telegram",
        secret_token=WEBHOOK_SECRET
    )
    logger.info("Vanilla Brawl webhook установлен!")


@app.on_event("shutdown")
async def shutdown():
    await bot.session.close()
                   
