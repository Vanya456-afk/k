# Дополнительные функции Vanilla Brawl.
from core import *


def skin_keyboard(player):
    key = player.get("fighter", "shelly")
    catalog = feature_skin_catalog()
    owned = player.setdefault("skins", {}).setdefault(key, ["classic"])
    equipped = player.setdefault("equipped_skins", {}).get(key, "classic")
    rows = []
    for skin_id, skin in catalog.items():
        if skin_id == "hacker" and key != "kit":
            continue
        if skin_id in owned:
            label = "✅ " if equipped == skin_id else "Надеть"
            action = f"skin:equip:{skin_id}"
        else:
            label = f"{skin['price']} 🪙"
            action = f"skin:buy:{skin_id}"
        rows.append([InlineKeyboardButton(text=f"{label} {skin['name']}", callback_data=action)])
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    return kb(rows)


@dp.callback_query(F.data == "skins")
async def skins_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    fighter = BRAWLERS[p.get("fighter", "shelly")]["name"]
    skin_id = p.get("equipped_skins", {}).get(p.get("fighter", "shelly"), "classic")
    skin_name = feature_skin_catalog().get(skin_id, {}).get("name", "Классический")
    await replace_screen(callback.message,
        f"🎨 <b>СКИНЫ</b>\n\nБоец: <b>{fighter}</b>\nНадет скин: <b>{skin_name}</b>\n\nСкины пока косметические и не меняют характеристики.",
        skin_keyboard(p), "fighters")
    await callback.answer()


@dp.callback_query(F.data.startswith("skin:buy:"))
async def skin_buy(callback: CallbackQuery):
    p = get_player(callback.from_user)
    skin_id = callback.data.rsplit(":", 1)[1]
    catalog = feature_skin_catalog()
    if skin_id not in catalog:
        await callback.answer("Скин не найден.", show_alert=True); return
    key = p.get("fighter", "shelly")
    owned = p.setdefault("skins", {}).setdefault(key, ["classic"])
    skin = catalog[skin_id]
    if skin_id in owned:
        await callback.answer("Этот скин уже есть.", show_alert=True); return
    if p.get("coins", 0) < skin["price"]:
        await callback.answer(f"Нужно {skin['price']} монет.", show_alert=True); return
    p["coins"] -= skin["price"]
    owned.append(skin_id)
    p.setdefault("equipped_skins", {})[key] = skin_id
    await replace_screen(callback.message, f"🎉 Скин «{skin['name']}» куплен и надет!\nОсталось: {p['coins']} 🪙",
                         skin_keyboard(p), "fighters")
    await callback.answer("Скин куплен!")


@dp.callback_query(F.data.startswith("skin:equip:"))
async def skin_equip(callback: CallbackQuery):
    p = get_player(callback.from_user)
    skin_id = callback.data.rsplit(":", 1)[1]
    key = p.get("fighter", "shelly")
    if skin_id not in p.setdefault("skins", {}).setdefault(key, ["classic"]):
        await callback.answer("Сначала купи этот скин.", show_alert=True); return
    p.setdefault("equipped_skins", {})[key] = skin_id
    await replace_screen(callback.message, f"✅ Скин «{feature_skin_catalog()[skin_id]['name']}» надет на {BRAWLERS[key]['name']}.",
                         skin_keyboard(p), "fighters")
    await callback.answer("Скин надет!")


MASTERY_REWARDS = {
    100: {"label": "200 монет", "coins": 200},
    300: {"label": "50 очков силы", "power_points": 50},
    500: {"label": "30 гемов", "gems": 30},
    1000: {"label": "Титул «Мастер бойца»", "title": True},
    2000: {"label": "500 монет + 100 гемов", "coins": 500, "gems": 100},
}


def mastery_keyboard(player, key):
    points = player.setdefault("mastery", {}).get(key, 0)
    claimed = player.setdefault("mastery_claimed", {}).setdefault(key, [])
    rows = []
    for threshold, reward in MASTERY_REWARDS.items():
        if threshold not in claimed and points >= threshold:
            rows.append([InlineKeyboardButton(
                text=f"🎁 Забрать награду · {threshold}",
                callback_data=f"mastery:claim:{key}:{threshold}"
            )])
    rows.append([InlineKeyboardButton(text="⬅️ К бойцу", callback_data=f"select:{key}")])
    rows.append([InlineKeyboardButton(text="⬅️ К бойцам", callback_data="fighters")])
    return kb(rows)


@dp.callback_query(F.data.startswith("mastery:claim:"))
async def mastery_claim(callback: CallbackQuery):
    parts = callback.data.split(":")
    if len(parts) != 4:
        await callback.answer("Неверная награда.", show_alert=True)
        return
    _, _, key, raw_threshold = parts
    if key not in BRAWLERS:
        await callback.answer("Боец не найден.", show_alert=True)
        return
    try:
        threshold = int(raw_threshold)
    except ValueError:
        await callback.answer("Неверная награда.", show_alert=True)
        return
    reward = MASTERY_REWARDS.get(threshold)
    if reward is None:
        await callback.answer("Награда не найдена.", show_alert=True)
        return

    p = get_player(callback.from_user)
    if key not in p.get("owned", []):
        await callback.answer("Этот боец ещё не открыт.", show_alert=True)
        return
    points = p.setdefault("mastery", {}).get(key, 0)
    claimed = p.setdefault("mastery_claimed", {}).setdefault(key, [])
    if threshold in claimed:
        await callback.answer("Эта награда уже получена.", show_alert=True)
        return
    if points < threshold:
        await callback.answer(f"Нужно {threshold} очков мастерства.", show_alert=True)
        return

    if reward.get("coins"):
        p["coins"] = p.get("coins", 0) + reward["coins"]
    if reward.get("gems"):
        p["gems"] = p.get("gems", 0) + reward["gems"]
    if reward.get("power_points"):
        p["power_points"] = p.get("power_points", 0) + reward["power_points"]
    if reward.get("title"):
        title = f"Мастер {BRAWLERS[key]['name']}"
        if title not in p.setdefault("titles", ["Новичок"]):
            p["titles"].append(title)
    claimed.append(threshold)

    await replace_screen(
        callback.message,
        f"🎉 <b>НАГРАДА МАСТЕРСТВА ПОЛУЧЕНА!</b>\n\n"
        f"🥊 Боец: <b>{BRAWLERS[key]['name']}</b>\n"
        f"🏅 Мастерство: {points}\n"
        f"🎁 Награда: <b>{reward['label']}</b>",
        mastery_keyboard(p, key), "fighters"
    )
    await callback.answer("Награда получена!")


@dp.callback_query(F.data.startswith("mastery:"))
async def mastery_screen(callback: CallbackQuery):
    key = callback.data.split(":", 1)[1]
    p = get_player(callback.from_user)
    if key not in BRAWLERS or key not in p.get("owned", []):
        await callback.answer("Боец не найден.", show_alert=True)
        return
    points = p.setdefault("mastery", {}).get(key, 0)
    claimed = p.setdefault("mastery_claimed", {}).setdefault(key, [])
    lines = [
        f"🥊 Боец: <b>{BRAWLERS[key]['name']}</b>",
        f"🏅 Очки мастерства: <b>{points}</b>",
        "",
        "<b>Награды мастерства:</b>",
    ]
    for threshold, reward in MASTERY_REWARDS.items():
        status = "✅ Получено" if threshold in claimed else ("🎁 Доступно" if points >= threshold else "🔒")
        lines.append(f"{status} · {threshold} очков — {reward['label']}")
    lines.append("")
    lines.append("За каждую победу этим бойцом начисляется +20 мастерства.")
    await replace_screen(
        callback.message,
        "🏅 <b>МАСТЕРСТВО БОЙЦА</b>\n\n" + "\n".join(lines),
        mastery_keyboard(p, key), "fighters"
    )
    await callback.answer()

def achievement_rows(player):
    return [
        ("first_win", "Первая победа", player.get("wins", 0) >= 1, "1 победа · 100 монет"),
        ("wins_10", "Боец арены", player.get("wins", 0) >= 10, "10 побед · 300 монет"),
        ("wins_50", "Легенда арены", player.get("wins", 0) >= 50, "50 побед · 1000 монет"),
        ("trophies_100", "Первые кубки", player.get("trophies", 0) >= 100, "100 кубков · 150 монет"),
        ("trophies_500", "Путь к вершине", player.get("trophies", 0) >= 500, "500 кубков · 500 монет"),
        ("fighters_5", "Коллекционер", len(player.get("owned", [])) >= 5, "5 бойцов · 500 монет"),
        ("boxes_10", "Любитель сюрпризов", player.get("boxes_opened", 0) >= 10, "10 ящиков · 250 монет"),
    ]


async def show_achievements(callback: CallbackQuery, selected="all"):
    p = get_player(callback.from_user)
    feature_check_achievements(p)
    checks = achievement_rows(p)
    claimed = set(p.get("claimed_achievements", []))
    if selected == "completed":
        visible = [item for item in checks if item[2]]
    elif selected == "progress":
        visible = [item for item in checks if not item[2]]
    else:
        visible = checks
    labels = {"all": "Все", "completed": "Выполненные", "progress": "В процессе"}
    lines = [
        "🎯 <b>ДОСТИЖЕНИЯ</b>",
        "",
        f"Фильтр: <b>{labels.get(selected, 'Все')}</b>",
        f"Выполнено: <b>{sum(1 for item in checks if item[2])}/{len(checks)}</b>",
        "",
        "Награда автоматически выдаётся при выполнении.",
        "",
    ]
    for aid, name, done, desc in visible:
        status = "✅" if aid in claimed else ("🔓" if done else "🔒")
        lines.append(f"{status} <b>{name}</b> — {desc}")
    if not visible:
        lines.append("В этой категории пока нет достижений.")
    rows = [
        [
            InlineKeyboardButton(text=("✅ " if selected == "all" else "") + "Все", callback_data="achievements:all"),
            InlineKeyboardButton(text=("✅ " if selected == "completed" else "") + "Выполненные", callback_data="achievements:completed"),
        ],
        [InlineKeyboardButton(text=("✅ " if selected == "progress" else "") + "В процессе", callback_data="achievements:progress")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="profile")],
    ]
    await replace_screen(callback.message, "\\n".join(lines), kb(rows), "profile")


@dp.callback_query(F.data == "achievements")
async def achievements_screen(callback: CallbackQuery):
    await show_achievements(callback, "all")
    await callback.answer()


@dp.callback_query(F.data.startswith("achievements:"))
async def achievements_filter(callback: CallbackQuery):
    selected = callback.data.split(":", 1)[1]
    if selected not in ("all", "completed", "progress"):
        await callback.answer("Неизвестный фильтр.", show_alert=True)
        return
    await show_achievements(callback, selected)
    await callback.answer()


PROMO_CODES = {
    "VANILLA": {"reward": "250 монет", "kind": "coins", "amount": 250},
    "WINTER2026": {"reward": "5 гемов", "kind": "gems", "amount": 5},
    "RELEASE VANILLA BRAWL": {
        "reward": "5 омегаящиков",
        "kind": "omega_boxes",
        "amount": 5,
        "expires": date(2026, 12, 17),
    },
}

# Пользователи, которым бот ожидает текст промокода.
promo_input_users = set()


@dp.callback_query(F.data == "promos")
async def promos_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    used = p.setdefault("promo_codes", [])
    lines = [
        "🎟 <b>АКТИВАЦИЯ ПРОМОКОДА</b>",
        "",
        "Нажми кнопку ниже и отправь промокод сообщением.",
        "Каждый код действует один раз на аккаунт.",
        "",
        "🎁 Доступные награды:",
        "• VANILLA — 250 монет",
        "• WINTER2026 — 5 гемов",
        "• RELEASE VANILLA BRAWL — 5 омегаящиков (до 17 декабря включительно)",
        "",
        f"Использовано кодов: {len(used)}",
    ]
    rows = [
        [InlineKeyboardButton(text="✍️ Ввести промокод", callback_data="promo:enter")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ]
    await replace_screen(callback.message, "\n".join(lines), kb(rows), "shop")
    await callback.answer()


@dp.callback_query(F.data == "promo:enter")
async def promo_enter(callback: CallbackQuery):
    if callback.message.chat.type != "private":
        await callback.answer("Промокоды можно вводить только в личных сообщениях с ботом.", show_alert=True)
        return
    promo_input_users.add(callback.from_user.id)
    await callback.message.answer(
        "✍️ <b>Отправь промокод следующим сообщением.</b>\n"
        "Для отмены нажми кнопку ниже.",
        reply_markup=kb([[InlineKeyboardButton(text="Отмена", callback_data="promo:cancel")]])
    )
    await callback.answer()


@dp.callback_query(F.data == "promo:cancel")
async def promo_cancel(callback: CallbackQuery):
    promo_input_users.discard(callback.from_user.id)
    await promos_screen(callback)


@dp.message(lambda message: message.from_user is not None and message.from_user.id in promo_input_users)
async def promo_redeem_message(message: Message):
    uid = message.from_user.id
    promo_input_users.discard(uid)
    p = get_player(message.from_user)
    code = " ".join((message.text or "").upper().split())

    if not code:
        await message.answer("Отправь текст промокода.")
        return
    if code not in PROMO_CODES:
        await message.answer("❌ Такой промокод не найден. Проверь написание и попробуй снова.")
        return

    promo = PROMO_CODES[code]
    expires = promo.get("expires")
    if expires and date.today() > expires:
        await message.answer("⌛ Срок действия этого промокода закончился.")
        return

    used = p.setdefault("promo_codes", [])
    if code in used:
        await message.answer("❌ Ты уже активировал этот промокод.")
        return

    kind = promo["kind"]
    p[kind] = p.get(kind, 0) + promo["amount"]
    used.append(code)
    await message.answer(
        f"🎉 <b>ПРОМОКОД АКТИВИРОВАН!</b>\n\n"
        f"Награда: <b>{promo['reward']}</b>."
    )


@dp.callback_query(F.data == "dailyshop")
async def daily_shop(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = str(date.today())
    offers = [
        ("coins", "300 монет", 100, 300, "coins"),
        ("power_points", "150 очков силы", 120, 150, "power_points"),
        ("gems", "5 гемов", 180, 5, "gems"),
    ]
    index = date.today().toordinal() % len(offers)
    kind, label, price, amount, field = offers[index]
    claimed = p.get("daily_shop_date") == today and p.get("daily_shop_claimed", False)
    rows = []
    if not claimed:
        rows.append([InlineKeyboardButton(text=f"Купить за {price} 🪙", callback_data="dailyshop:buy")])
    rows.append([InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")])
    p["daily_shop_offer"] = {"kind": kind, "label": label, "price": price, "amount": amount, "field": field, "date": today}
    await replace_screen(callback.message,
        f"🔥 <b>АКЦИИ ДНЯ</b>\n\nАкция дня: <b>{label}</b>\nЦена: {price} 🪙\n\n" +
        ("✅ Сегодняшняя покупка уже использована." if claimed else "Акция обновляется каждый день. Можно купить один раз."),
        kb(rows), "shop")
    await callback.answer()


@dp.callback_query(F.data == "dailyshop:buy")
async def daily_shop_buy(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = str(date.today())
    offer = p.get("daily_shop_offer")
    if p.get("daily_shop_date") == today and p.get("daily_shop_claimed", False):
        await callback.answer("Сегодня ты уже покупал.", show_alert=True); return
    if not offer or offer.get("date") != today:
        await callback.answer("Предложение обновилось. Открой акции дня заново.", show_alert=True); return
    if p.get("coins", 0) < offer["price"]:
        await callback.answer("Недостаточно монет.", show_alert=True); return
    p["coins"] -= offer["price"]
    p[offer["field"]] = p.get(offer["field"], 0) + offer["amount"]
    p["daily_shop_date"] = today
    p["daily_shop_claimed"] = True
    await replace_screen(callback.message,
        f"✅ Покупка успешна! Получено: {offer['label']}.\nОсталось: {p['coins']} 🪙",
        back_keyboard("shop"), "shop")
    await callback.answer("Покупка успешна!")


@dp.callback_query(F.data == "dailygift")
async def daily_gift(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = str(date.today())
    if p.get("daily_gift_date") == today:
        await replace_screen(callback.message,
            f"🎁 <b>ЕЖЕДНЕВНЫЙ ПОДАРОК</b>\n\nТы уже забрал подарок сегодня.\n🔥 Серия входов: {p.get('daily_gift_streak', 0)} дней.",
            back_keyboard("shop"), "shop")
        await callback.answer(); return
    yesterday = str(date.fromordinal(date.today().toordinal() - 1))
    streak = p.get("daily_gift_streak", 0) + 1 if p.get("daily_gift_date") == yesterday else 1
    reward = 100 + min(streak - 1, 6) * 50
    p["coins"] = p.get("coins", 0) + reward
    p["daily_gift_date"] = today
    p["daily_gift_streak"] = streak
    await replace_screen(callback.message,
        f"🎉 <b>ПОДАРОК ПОЛУЧЕН!</b>\n\n🪙 +{reward} монет\n🔥 Серия входов: {streak} дней.",
        back_keyboard("shop"), "shop")
    await callback.answer("Награда получена!")


@dp.callback_query(F.data == "vanillaid")
async def vanilla_id(callback: CallbackQuery):
    p = get_player(callback.from_user)
    total = p.get("wins", 0) + p.get("losses", 0)
    winrate = round(p.get("wins", 0) / total * 100) if total else 0
    await replace_screen(callback.message,
        "🪪 <b>VANILLA ID</b>\n\n"
        f"Уникальный тег: <code>{p.get('vanilla_id', f'VB-{callback.from_user.id}')}</code>\n"
        f"Игрок: <b>{html.escape(p.get('name', 'Игрок'))}</b>\n"
        f"Титул: <b>{html.escape(p.get('title', 'Новичок'))}</b>\n"
        f"Кубки: <b>{p.get('trophies', 0)}</b>\n"
        f"Победы: <b>{p.get('wins', 0)}</b> · Винрейт: <b>{winrate}%</b>\n"
        f"Боец: <b>{BRAWLERS[p.get('fighter', 'shelly')]['name']}</b>",
        back_keyboard(), "profile")
    await callback.answer()
