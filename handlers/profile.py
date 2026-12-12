# Обработчики Vanilla Brawl: profile.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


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
    rows = [
        [InlineKeyboardButton(text="🏷 Выбрать титул", callback_data="titles")],
        [InlineKeyboardButton(text="🪪 Vanilla ID", callback_data="vanillaid")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
    ]
    await replace_screen(callback.message, text, kb(rows), "profile")
    await callback.answer()


# ------------------------- БОЙЦЫ / ПРОКАЧКА ----------------
