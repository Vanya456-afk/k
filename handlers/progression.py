# Дополнительная прогрессия: VIP, адвент и подарки сторон.
from core import *

EVENT_START = date(2026, 12, 13)
EVENT_END = date(2026, 12, 31)

ADVENT_REWARDS = {
    13: ("coins", 150, "150 монет"),
    14: ("power_points", 100, "100 очков силы"),
    15: ("gems", 5, "5 гемов"),
    16: ("small_boxes", 1, "Малый ящик"),
    17: ("coins", 250, "250 монет"),
    18: ("power_points", 150, "150 очков силы"),
    19: ("gems", 10, "10 гемов"),
    20: ("big_boxes", 1, "Большой ящик"),
    21: ("coins", 350, "350 монет"),
    22: ("power_points", 200, "200 очков силы"),
    23: ("gems", 15, "15 гемов"),
    24: ("mega_boxes", 1, "Мегаящик"),
    25: ("coins", 500, "500 монет"),
    26: ("power_points", 250, "250 очков силы"),
    27: ("gems", 20, "20 гемов"),
    28: ("omega_boxes", 1, "Омегаящик"),
    29: ("coins", 750, "750 монет"),
    30: ("gems", 25, "25 гемов"),
    31: ("omega_boxes", 2, "2 Омегаящика"),
}

GIFT_REWARDS = {
    "angel": {"coins": 500, "gems": 20, "power_points": 200, "title": "Посланник света"},
    "demon": {"coins": 500, "gems": 20, "omega_boxes": 1, "title": "Порождение тьмы"},
}


def event_keyboard():
    return kb([
        [InlineKeyboardButton(text="🎄 Адвент-календарь", callback_data="event:advent")],
        [InlineKeyboardButton(text="😇 Подарок ангела", callback_data="event:gift:angel")],
        [InlineKeyboardButton(text="😈 Подарок демона", callback_data="event:gift:demon")],
        [InlineKeyboardButton(text="🎁 Реферальная система", callback_data="referrals")],
        [InlineKeyboardButton(text="⭐ Vanilla VIP", callback_data="vip:screen")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ])


@dp.callback_query(F.data == "events")
async def events_screen(callback: CallbackQuery):
    await replace_screen(callback.message,
        "✨ <b>СЕЗОН ДУХОВ</b>\n\n"
        "Забирай ежедневные награды адвент-календаря и особые подарки двух сторон.\n"
        "Событие проходит с 13 по 31 декабря 2026 года.",
        event_keyboard(), "menu")
    await callback.answer()


@dp.callback_query(F.data == "event:advent")
async def advent_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = date.today()
    claimed = p.setdefault("advent_claimed", [])
    if today < EVENT_START or today > EVENT_END:
        text = "🎄 Адвент-календарь доступен с 13 по 31 декабря 2026 года."
        rows = [[InlineKeyboardButton(text="⬅️ Назад", callback_data="events")]]
    else:
        reward = ADVENT_REWARDS[today.day]
        done = today.day in claimed
        text = (f"🎄 <b>АДВЕНТ-КАЛЕНДАРЬ · {today.day} ДЕКАБРЯ</b>\n\n"
                f"Награда дня: <b>{reward[2]}</b>\n\n" +
                ("✅ Награда за сегодня уже получена." if done else "🎁 Забери подарок сегодняшнего дня!"))
        rows = []
        if not done:
            rows.append([InlineKeyboardButton(text="🎁 Забрать награду", callback_data="event:advent:claim")])
        rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="events")])
    await replace_screen(callback.message, text, kb(rows), "menu")
    await callback.answer()


@dp.callback_query(F.data == "event:advent:claim")
async def advent_claim(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = date.today()
    if today < EVENT_START or today > EVENT_END:
        await callback.answer("Адвент сейчас недоступен.", show_alert=True); return
    claimed = p.setdefault("advent_claimed", [])
    if today.day in claimed:
        await callback.answer("Подарок за сегодня уже получен.", show_alert=True); return
    kind, amount, label = ADVENT_REWARDS[today.day]
    p[kind] = p.get(kind, 0) + amount
    claimed.append(today.day)
    await save_player(callback.from_user.id)
    await replace_screen(callback.message, f"🎉 <b>ПОДАРОК ПОЛУЧЕН!</b>\n\n{label}", back_keyboard("events"), "menu")
    await callback.answer("Награда добавлена!")


@dp.callback_query(F.data.startswith("event:gift:"))
async def faction_gift(callback: CallbackQuery):
    faction = callback.data.rsplit(":", 1)[1]
    if faction not in GIFT_REWARDS:
        await callback.answer("Подарок не найден.", show_alert=True); return
    p = get_player(callback.from_user)
    claimed = p.setdefault("faction_gifts_claimed", [])
    if faction in claimed:
        await callback.answer("Этот подарок уже получен.", show_alert=True); return
    reward = GIFT_REWARDS[faction]
    p["coins"] = p.get("coins", 0) + reward["coins"]
    p["gems"] = p.get("gems", 0) + reward["gems"]
    p["power_points"] = p.get("power_points", 0) + reward.get("power_points", 0)
    p["omega_boxes"] = p.get("omega_boxes", 0) + reward.get("omega_boxes", 0)
    if reward["title"] not in p.setdefault("titles", ["Новичок"]):
        p["titles"].append(reward["title"])
    claimed.append(faction)
    await save_player(callback.from_user.id)
    side = "АНГЕЛА 😇" if faction == "angel" else "ДЕМОНА 😈"
    await replace_screen(callback.message,
        f"🎁 <b>ПОДАРОК {side} ПОЛУЧЕН!</b>\n\n"
        f"🪙 +{reward['coins']} монет\n💎 +{reward['gems']} гемов\n"
        + (f"💪 +{reward.get('power_points', 0)} очков силы\n" if reward.get("power_points") else "")
        + (f"🎁 +{reward.get('omega_boxes', 0)} Омегаящик\n" if reward.get("omega_boxes") else "")
        + f"🏷 Титул: {reward['title']}",
        back_keyboard("events"), "menu")
    await callback.answer("Подарок получен!")


@dp.callback_query(F.data == "vip:screen")
async def vip_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    active = p.get("vanilla_vip", False)
    text = ("⭐ <b>VANILLA VIP АКТИВЕН</b>\n\n"
            "Тебе доступен VIP-бонус: ежедневные 300 монет. Забрать можно один раз в день."
            if active else
            "⭐ <b>VANILLA VIP</b>\n\n"
            "Стоимость: <b>5 000 монет</b> (разовая покупка).\n"
            "Бонус: ежедневные 300 монет и особый титул «Vanilla VIP».")
    rows = []
    if active:
        rows.append([InlineKeyboardButton(text="🎁 Забрать VIP-бонус", callback_data="vip:daily")])
    else:
        rows.append([InlineKeyboardButton(text="⭐ Купить за 5 000 монет", callback_data="vip:buy")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="events")])
    await replace_screen(callback.message, text, kb(rows), "menu")
    await callback.answer()


@dp.callback_query(F.data == "vip:buy")
async def vip_buy(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if p.get("vanilla_vip"):
        await callback.answer("VIP уже активен.", show_alert=True); return
    if p.get("coins", 0) < 5000:
        await callback.answer("Нужно 5 000 монет.", show_alert=True); return
    p["coins"] -= 5000
    p["vanilla_vip"] = True
    if "Vanilla VIP" not in p.setdefault("titles", ["Новичок"]):
        p["titles"].append("Vanilla VIP")
    await save_player(callback.from_user.id)
    await replace_screen(callback.message, "⭐ <b>ПОЗДРАВЛЯЕМ!</b>\n\nVanilla VIP активирован навсегда. Ежедневный бонус — 300 монет.", back_keyboard("vip:screen"), "menu")
    await callback.answer("VIP активирован!")


@dp.callback_query(F.data == "vip:daily")
async def vip_daily(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = str(date.today())
    if not p.get("vanilla_vip"):
        await callback.answer("Сначала приобрети VIP.", show_alert=True); return
    if p.get("vip_daily_date") == today:
        await callback.answer("VIP-бонус уже получен сегодня.", show_alert=True); return
    p["coins"] = p.get("coins", 0) + 300
    p["vip_daily_date"] = today
    await save_player(callback.from_user.id)
    await replace_screen(callback.message, "⭐ <b>VIP-БОНУС ПОЛУЧЕН!</b>\n\n🪙 +300 монет", back_keyboard("vip:screen"), "menu")
    await callback.answer("300 монет начислено!")
