# Обработчики Vanilla Brawl: brawlers.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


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
        f"⚔️ Урон: {b['damage']}\n"
        f"🏅 Мастерство: {p.setdefault('mastery', {}).get(key, 0)} очков\n"
        f"🎁 Награды мастерства можно забрать отдельно.\n\n"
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
