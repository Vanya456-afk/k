import os
import sys
import logging
import asyncio
import random
import sqlite3

# Настраиваем подробные логи, чтобы видеть ВСЕ ошибки на Render
logging.basicConfig(level=logging.INFO, stream=sys.stdout)

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.filters import CommandStart

from database import init_db
from admin import admin_router

# Вставь свой токен вторым аргументом (вместо 'ТВОЙ_ТОКЕН_ТУТ')
BOT_TOKEN = os.getenv("BOT_TOKEN", "8486862609:AAFr81Q3ymky0ZrkveGE7xyzIDhVa4EDR7M")
if not BOT_TOKEN:
    logging.error("❌ КРИТИЧЕСКАЯ ОШИБКА: Переменная BOT_TOKEN не найдена!")
    sys.exit(1)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Подключаем админский роутер
dp.include_router(admin_router)

# Главная клавиатура
def main_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🏢 Мой Буткемп"), KeyboardButton(text="👥 Состав Команды")],
            [KeyboardButton(text="🏆 Турниры"), KeyboardButton(text="🛒 Трансферный Рынок")]
        ],
        resize_keyboard=True
    )

# Турниры для самостоятельного участия
TOURNAMENTS = {
    "lan": {
        "title": "🥉 Дворовый LAN-турнир",
        "fee": 100,
        "prize": 500,
        "min_skill": 80,
        "fans_reward": 50
    },
    "regional": {
        "title": "🥈 Региональный Кубок",
        "fee": 500,
        "prize": 3000,
        "min_skill": 130,
        "fans_reward": 300
    },
    "major": {
        "title": "🥇 Международный Мажор",
        "fee": 2500,
        "prize": 15000,
        "min_skill": 200,
        "fans_reward": 1500
    }
}

def get_tournaments_kb():
    buttons = []
    for code, t in TOURNAMENTS.items():
        buttons.append([
            InlineKeyboardButton(
                text=f"{t['title']} (Взнос: ${t['fee']})", 
                callback_data=f"play_tourn:{code}"
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@dp.message(CommandStart())
async def start_cmd(message: Message):
    user_id = message.from_user.id
    conn = sqlite3.connect('esports_tycoon.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM teams WHERE user_id = ?', (user_id,))
    team = cursor.fetchone()
    
    if not team:
        team_name = f"Team {message.from_user.first_name}"
        cursor.execute(
            'INSERT INTO teams (user_id, team_name, money, fans) VALUES (?, ?, ?, ?)',
            (user_id, team_name, 1000, 50)
        )
        
        starter_roles = ["Капитан", "Снайпер", "Штурмовик"]
        for role in starter_roles:
            nick = f"Player_{random.randint(100, 999)}"
            skill = random.randint(30, 45)
            salary = skill * 5
            cursor.execute(
                'INSERT INTO players (owner_id, nickname, role, skill, salary) VALUES (?, ?, ?, ?, ?)',
                (user_id, nick, role, skill, salary)
            )
        
        conn.commit()
        await message.answer(
            f"🎮 **Добро пожаловать в Киберспортивный Тайкун!**\n\n"
            f"Вы основали команду **{team_name}**!\n"
            f"Вам выделен стартовый бюджет: **$1,000** и 3 начинающих игрока.\n\n"
            f"Используйте меню ниже для управления!",
            reply_markup=main_kb(),
            parse_mode="Markdown"
        )
    else:
        await message.answer(
            f"С возвращением на буткемп команды **{team[1]}**!",
            reply_markup=main_kb()
        )
    
    conn.close()

@dp.message(F.text == "🏢 Мой Буткемп")
async def show_bootcamp(message: Message):
    conn = sqlite3.connect('esports_tycoon.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT team_name, money, fans, bootcamp_level, synergy FROM teams WHERE user_id = ?', (message.from_user.id,))
    team = cursor.fetchone()
    conn.close()
    
    if not team:
        await message.answer("Сначала введите /start для создания команды!")
        return

    bootcamp_names = {1: "Съемная квартира", 2: "Компьютерный клуб", 3: "Полноценный Буткемп", 4: "Кибер-Арена"}
    
    text = (
        f"🏢 **Профиль Команды: {team[0]}**\n\n"
        f"💰 Баланс: **${team[1]:,}**\n"
        f"📣 Фанаты: **{team[2]:,}** чел.\n"
        f"🏠 База: **{bootcamp_names.get(team[3], 'Неизвестно')}** (Ур. {team[3]})\n"
        f"🤝 Сыгранность: **{team[4]}%**"
    )
    await message.answer(text, parse_mode="Markdown")

@dp.message(F.text == "👥 Состав Команды")
async def show_roster(message: Message):
    conn = sqlite3.connect('esports_tycoon.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT nickname, role, skill, morale, salary FROM players WHERE owner_id = ?', (message.from_user.id,))
    players = cursor.fetchall()
    conn.close()
    
    if not players:
        await message.answer("У вас пока нет игроков!")
        return
        
    text = "👥 **Ваш текущий состав:**\n\n"
    total_skill = 0
    total_salary = 0
    
    for p in players:
        text += f"🎯 **{p[0]}** | Роль: *{p[1]}*\n"
        text += f"   • Скилл: `{p[2]}` | Мораль: `{p[3]}%` | Зарплата: `${p[4]}/матч`\n\n"
        total_skill += p[2]
        total_salary += p[4]
        
    text += f"⚔️ **Суммарная сила:** `{total_skill}`\n"
    text += f"💸 **Расходы на зарплаты:** `${total_salary}`"
    
    await message.answer(text, parse_mode="Markdown")

@dp.message(F.text == "🏆 Турниры")
async def show_tournaments(message: Message):
    text = (
        "🏆 **Выберите турнир для участия:**\n\n"
        "Чем выше статус турнира, тем более опытные соперники вам противостоят, "
        "но и призовой фонд со сбором фанатов значительно больше!"
    )
    await message.answer(text, reply_markup=get_tournaments_kb(), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("play_tourn:"))
async def process_tournament(call: CallbackQuery):
    user_id = call.from_user.id
    tourn_code = call.data.split(":")[1]
    tourn = TOURNAMENTS.get(tourn_code)

    conn = sqlite3.connect('esports_tycoon.db')
    cursor = conn.cursor()

    cursor.execute('SELECT money, synergy, fans FROM teams WHERE user_id = ?', (user_id,))
    team = cursor.fetchone()

    if not team or team[0] < tourn["fee"]:
        await call.answer("❌ Недостаточно средств для взноса на турнир!", show_alert=True)
        conn.close()
        return

    cursor.execute('SELECT nickname, skill, morale FROM players WHERE owner_id = ?', (user_id,))
    players = cursor.fetchall()

    if not players:
        await call.answer("❌ У вас нет игроков в составе!", show_alert=True)
        conn.close()
        return

    new_money = team[0] - tourn["fee"]
    cursor.execute('UPDATE teams SET money = ? WHERE user_id = ?', (new_money, user_id))
    conn.commit()

    await call.message.edit_text(f"⚔️ **Ваша команда выезжает на {tourn['title']}!**\nМатч начинается...")
    await asyncio.sleep(1.5)

    total_skill = sum(p[1] for p in players)
    avg_morale = sum(p[2] for p in players) / len(players)
    synergy = team[1]

    luck_factor = random.uniform(0.85, 1.15)
    team_power = (total_skill * (1 + synergy / 200) * (avg_morale / 100)) * luck_factor
    enemy_power = tourn["min_skill"] * random.uniform(0.9, 1.2)

    mvp_player = random.choice(players)[0]
    
    highlights = [
        f"🔫 **Раунд 1:** {mvp_player} делает эффектный первый минус с авп!",
        "💣 **Раунд 2:** Соперники разминируют бомбу в самый последний момент!",
        f"🎯 **Раунд 3:** {mvp_player} берёт важнейший клатч 1 в 2!",
        "🔥 **Финал матча:** Идёт плотная борьба за каждый раунд..."
    ]

    for line in highlights:
        await call.message.edit_text(f"🏆 **{tourn['title']} — ПРЯМАЯ ТРАНСЛЯЦИЯ**\n\n{line}")
        await asyncio.sleep(1.5)

    if team_power >= enemy_power:
        prize = tourn["prize"]
        new_money += prize
        new_fans = team[2] + tourn["fans_reward"]

        cursor.execute('UPDATE teams SET money = ?, fans = ? WHERE user_id = ?', (new_money, new_fans, user_id))
        cursor.execute('UPDATE players SET morale = MIN(100, morale + 5) WHERE owner_id = ?', (user_id,))
        conn.commit()

        result_text = (
            f"🎉 **ПОБЕДА НА ТУРНИРЕ!**\n\n"
            f"Ваша команда показала потрясающий уровень игры и забрала кубок!\n\n"
            f"💰 Выигрыш: **+${prize:,}**\n"
            f"📣 Новые фанаты: **+{tourn['fans_reward']}** чел.\n"
            f"🔥 Мораль игроков поднялась!"
        )
    else:
        cursor.execute('UPDATE players SET morale = MAX(20, morale - 10) WHERE owner_id = ?', (user_id,))
        conn.commit()

        result_text = (
            f"💔 **ПОРАЖЕНИЕ...**\n\n"
            f"К сожалению, соперники оказались сильнее. Команде не хватило сыгранности или индивидуального скилла.\n\n"
            f"💸 Взнос **${tourn['fee']}** потерян.\n"
            f"📉 Мораль игроков упала на 10%."
        )

    conn.close()
    await call.message.edit_text(result_text, parse_mode="Markdown")

@dp.message(F.text == "🛒 Трансферный Рынок")
async def transfer_market(message: Message):
    await message.answer("🛒 Раздел трансферов в разработке! Скоро вы сможете покупать новых звёздных игроков.")

async def main():
    try:
        init_db()
        logging.info("База данных успешно инициализирована.")
        logging.info("Запуск бота...")
        await dp.start_polling(bot)
    except Exception as e:
        logging.critical(f"❌ Произошла ошибка при запуске бота: {e}", exc_info=True)

if __name__ == "__main__":
    asyncio.run(main())
