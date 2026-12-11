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
        "Покупай бойцов, ящики, старр-дропы и временные бета-предложения!"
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


# ------------------------- БЕТА-АКЦИИ И ТИТУЛЫ ----------------

OFFERS = {
    "draco_bundle": {"name": "Драко + 2000 монет + 1000 очков силы", "price": 599},
    "kasparyan_bundle": {"name": "Титул «Юрий Каспарян» + 100 гемов + 3 омегаящика", "price": 299},
}

def offers_keyboard(player):
    rows = []
    for key, offer in OFFERS.items():
        if key not in player["claimed_offers"]:
            rows.append([InlineKeyboardButton(text=f"🔥 {offer['name']} — {offer['price']} 💎", callback_data=f"offer:{key}")])
        else:
            rows.append([InlineKeyboardButton(text=f"✅ {offer['name']} — куплено", callback_data="offers")])
    rows += [[InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")], [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")]]
    return kb(rows)


@dp.callback_query(F.data == "offers")
async def offers_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    text = ("🔥 <b>БЕТА-АКЦИИ</b>\n\n"
            "Предложения действуют до выхода Vanilla Brawl из бета-теста.\n\n"
            f"💎 Твои гемы: <b>{p['gems']}</b>\n\n"
            "Покупка каждого предложения доступна один раз.")
    await replace_screen(callback.message, text, offers_keyboard(p), "shop")
    await callback.answer()


@dp.callback_query(F.data.startswith("offer:"))
async def buy_offer(callback: CallbackQuery):
    p = get_player(callback.from_user)
    key = callback.data.split(":", 1)[1]
    if key not in OFFERS:
        await callback.answer("Предложение не найдено.", show_alert=True); return
    if key in p["claimed_offers"]:
        await callback.answer("Ты уже покупал эту акцию.", show_alert=True); return
    offer = OFFERS[key]
    if p["gems"] < offer["price"]:
        await callback.answer(f"Не хватает гемов. Нужно {offer['price']} 💎.", show_alert=True); return
    p["gems"] -= offer["price"]
    p["claimed_offers"].append(key)
    if key == "draco_bundle":
        if "draco" not in p["owned"]: p["owned"].append("draco")
        p["levels"].setdefault("draco", 1)
        p["coins"] += 2000
        p["power_points"] += 1000
        reward = "🥊 Драко добавлен в коллекцию!\n🪙 +2000 монет\n💪 +1000 очков силы"
    else:
        p["titles"].append("Юрий Каспарян")
        p["gems"] += 100
        p["boxes_opened"] += 0
        p["omega_boxes"] = p.get("omega_boxes", 0) + 3
        reward = "🏷 Получен титул «Юрий Каспарян»!\n💎 +100 гемов\n🎁 +3 омегаящика"
    text = f"🎉 <b>ПОКУПКА УСПЕШНА!</b>\n\n{reward}\n\nОстаток: {p['gems']} 💎"
    await replace_screen(callback.message, text, offers_keyboard(p), "shop")
    await callback.answer("Акция приобретена!")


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
