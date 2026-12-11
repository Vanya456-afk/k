# Обработчики Vanilla Brawl: shop.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


@dp.callback_query(F.data == "shop")
async def shop(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = (
        "🛒 <b>МАГАЗИН VANILLA BRAWL</b>\n\n"
        f"Твой баланс: <b>{p['coins']} 🪙</b>\n"
        f"Гемы: <b>{p['gems']} 💎</b>\n"
        f"Очки силы: {p['power_points']} 💪\n\n"
        "Покупай бойцов, ящики, старр-дропы и специальные предложения релиза!"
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


# ------------------------- РЕЛИЗНЫЕ ПРЕДЛОЖЕНИЯ И ТИТУЛЫ ----------------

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


@dp.callback_query(F.data == "offers")
async def offers_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = (
        "🎉 <b>ПРЕДЛОЖЕНИЯ РЕЛИЗА VANILLA BRAWL</b>\n\n"
        "Здесь доступны специальные награды к запуску версии 1.0. "
        "Каждое предложение можно получить только один раз.\n\n"
        f"💎 Твои гемы: <b>{p['gems']}</b>"
    )
    await replace_screen(callback.message, text, offers_keyboard(p), "shop")
    await callback.answer()


@dp.callback_query(F.data.startswith("offer:"))
async def buy_offer(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]
    if key not in OFFERS:
        await callback.answer("Предложение не найдено.", show_alert=True)
        return
    claimed = p.setdefault("claimed_offers", [])
    if key in claimed:
        await callback.answer("Ты уже получил это предложение.", show_alert=True)
        return

    offer = OFFERS[key]
    price = offer["price"]
    if p["gems"] < price:
        await callback.answer(f"Не хватает гемов. Нужно {price} 💎.", show_alert=True)
        return

    p["gems"] -= price
    reward_lines = []

    if key == "melody_champion":
        if "melody" not in p["owned"]:
            p["owned"].append("melody")
        p.setdefault("levels", {}).setdefault("melody", 1)
        if "Чемпион бета теста" not in p["titles"]:
            p["titles"].append("Чемпион бета теста")
        reward_lines = ["🥊 Мелоди добавлена в коллекцию!", "🏷 Получен титул «Чемпион бета теста»!"]
    elif key == "thanks_titles":
        for title in ("Спасибо, Эдгар", "Спасибо, Кольт", "Спасибо, Ворон", "Спасибо, Эль Примо"):
            if title not in p["titles"]:
                p["titles"].append(title)
        reward_lines = [
            "🏷 Получены титулы:",
            "• Спасибо, Эдгар",
            "• Спасибо, Кольт",
            "• Спасибо, Ворон",
            "• Спасибо, Эль Примо",
        ]
    elif key == "release_gift":
        p["gems"] += 105
        p["coins"] += 105
        p["power_points"] = p.get("power_points", 0) + 105
        reward_lines = ["💎 +105 гемов", "🪙 +105 монет", "💪 +105 очков силы"]
    elif key == "release_title":
        if "Релиз Vanilla Brawl" not in p["titles"]:
            p["titles"].append("Релиз Vanilla Brawl")
        reward_lines = ["🏷 Получен титул «Релиз Vanilla Brawl»!"]

    claimed.append(key)
    text = (
        "🎉 <b>НАГРАДА ПОЛУЧЕНА!</b>\n\n"
        + "\n".join(reward_lines)
        + f"\n\nОстаток: {p['gems']} 💎"
    )
    await replace_screen(callback.message, text, offers_keyboard(p), "shop")
    await callback.answer("Награда получена!")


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
