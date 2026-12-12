# Обработчики Vanilla Brawl: boxes.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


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
    await replace_screen(callback.message, text, back_keyboard(), "trophy_road")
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
