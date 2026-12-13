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


VIP_PLANS = {
    "30": {"days": 30, "stars": 25, "label": "1 месяц"},
    "90": {"days": 90, "stars": 75, "label": "3 месяца"},
    "180": {"days": 180, "stars": 125, "label": "6 месяцев"},
    "365": {"days": 365, "stars": 175, "label": "1 год"},
}


def vip_keyboard(player):
    rows = []
    if vip_active(player):
        rows.append([InlineKeyboardButton(text="🎁 Забрать 100 гемов за неделю", callback_data="vip:weekly")])
    for code, plan in VIP_PLANS.items():
        rows.append([InlineKeyboardButton(
            text=f"⭐ {plan['label']} — {plan['stars']} Stars",
            callback_data=f"vip:buy:{code}"
        )])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="events")])
    return kb(rows)


@dp.callback_query(F.data == "vip:screen")
async def vip_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    active = vip_active(p)
    expires = p.get("vanilla_vip_until", "—")
    text = (
        "⭐ <b>VANILLA VIP</b>\\n\\n"
        + ("<b>Статус: АКТИВЕН</b>\\n" if active else "<b>Статус: не активен</b>\\n")
        + (f"Действует до: <b>{expires}</b>\\n\\n" if active else "\\n")
        + "Уникальности VIP:\\n"
        "🏷 Особый титул «Участник Вип»\\n"
        "🏆 Х2 кубки за победы\\n"
        "💎 100 гемов каждую неделю\\n"
        "🎟 Х2 опыта Vanilla Pass\\n"
        "⭐ Vanilla Plus со скидкой — 25 Stars\\n"
        "🐱 Эксклюзивный персонаж Кит\\n"
        "🕶 Особый скин «Взломщик Кит»\\n\\n"
        "Выбери срок подписки:"
    )
    await replace_screen(callback.message, text, vip_keyboard(p), "menu")
    await callback.answer()


@dp.callback_query(F.data.startswith("vip:buy:"))
async def vip_buy(callback: CallbackQuery):
    if callback.message.chat.type != "private":
        await callback.answer("Покупка VIP доступна только в личном чате с ботом.", show_alert=True)
        return
    code = callback.data.rsplit(":", 1)[1]
    plan = VIP_PLANS.get(code)
    if not plan:
        await callback.answer("Тариф не найден.", show_alert=True)
        return
    p = get_player(callback.from_user)
    try:
        me = await bot.get_me()
        await bot.send_invoice(
            chat_id=callback.from_user.id,
            title=f"Vanilla VIP — {plan['label']}",
            description="Подписка Vanilla VIP: Х2 кубки и опыт, еженедельные гемы, Кит и эксклюзивный скин.",
            payload=f"vanilla_vip:{callback.from_user.id}:{plan['days']}:{plan['stars']}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label=f"Vanilla VIP · {plan['label']}", amount=plan["stars"])],
        )
        await callback.answer(f"Счёт на {plan['stars']} Stars отправлен в личные сообщения.")
    except Exception:
        logger.exception("Не удалось создать счёт Vanilla VIP для %s", callback.from_user.id)
        await callback.answer("Не удалось создать счёт. Попробуй позже.", show_alert=True)


@dp.callback_query(F.data == "vip:weekly")
async def vip_weekly(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if not vip_active(p):
        await callback.answer("VIP не активен.", show_alert=True)
        return
    today = date.today()
    week_key = f"{today.isocalendar().year}-{today.isocalendar().week}"
    if p.get("vip_weekly_claimed") == week_key:
        await callback.answer("100 гемов за эту неделю уже получены.", show_alert=True)
        return
    p["gems"] = p.get("gems", 0) + 100
    p["vip_weekly_claimed"] = week_key
    await save_player(callback.from_user.id)
    await replace_screen(callback.message, "💎 <b>VIP-БОНУС ПОЛУЧЕН!</b>\\n\\n+100 гемов. Возвращайся на следующей неделе!", back_keyboard("vip:screen"), "menu")
    await callback.answer("100 гемов начислено!")
