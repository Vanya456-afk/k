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
        "Покупай ящики, старр-дропы, скины и специальные предложения!"
    )
    await replace_screen(callback.message, text, shop_keyboard(callback.from_user.id), "shop")
    await callback.answer()


# ------------------------- РЕЛИЗНЫЕ ПРЕДЛОЖЕНИЯ И ТИТУЛЫ ----------------

OFFERS = {
    "maisie_gems": {"name": "Мэйси + 100 гемов", "price": 199},
    "draco_dark_knight": {"name": "Драко + скин «Тёмный Рыцарь Драко»", "price": 329},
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
        "🎉 <b>СПЕЦПРЕДЛОЖЕНИЯ</b>\n\n"
        "Эксклюзивные наборы и награды. Каждое предложение можно получить только один раз.\n\n"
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

    if key == "maisie_gems":
        if "maisie" not in p["owned"]:
            p["owned"].append("maisie")
        p.setdefault("levels", {}).setdefault("maisie", 1)
        p["gems"] += 100
        reward_lines = ["🥊 Мэйси добавлена в коллекцию!", "💎 +100 гемов"]
    elif key == "draco_dark_knight":
        if "draco" not in p["owned"]:
            p["owned"].append("draco")
        p.setdefault("levels", {}).setdefault("draco", 1)
        p.setdefault("shop_skins", [])
        if "dark_knight_draco" not in p["shop_skins"]:
            p["shop_skins"].append("dark_knight_draco")
        p.setdefault("equipped_skins", {})["draco"] = "dark_knight_draco"
        reward_lines = ["🥊 Драко добавлен в коллекцию!", "🎨 Получен скин «Тёмный Рыцарь Драко»!"]
    elif key == "melody_champion":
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
    await replace_screen(callback.message, f"🏷 <b>ТИТУЛЫ</b>\n\nВыбери титул для профиля.\nТекущий: <b>{html.escape(p['title'])}</b>", kb(rows), "profile")
    await callback.answer()


@dp.callback_query(F.data.startswith("title:"))
async def choose_title(callback: CallbackQuery):
    p = get_player(callback.from_user)
    try: idx = int(callback.data.split(":", 1)[1]); title = p["titles"][idx]
    except (ValueError, IndexError):
        await callback.answer("Титул не найден.", show_alert=True); return
    p["title"] = title
    rows = [[InlineKeyboardButton(text=("✅ " if p["title"] == t else "🏷 ") + t, callback_data=f"title:{i}")] for i, t in enumerate(p["titles"])]
    rows.append([InlineKeyboardButton(text="⬅️ В профиль", callback_data="profile")])
    await replace_screen(callback.message, f"🏷 Титул установлен: <b>{html.escape(title)}</b>", kb(rows), "profile")
    await callback.answer("Титул выбран!")


# ------------------------- СПЕЦИАЛЬНЫЕ АКЦИИ -------------------------

SPECIAL_ACTIONS = {
    "coin_boost": {
        "name": "Монетный запас",
        "price": 49,
        "rewards": [("coins", 700), ("power_points", 100)],
        "description": "700 монет + 100 очков силы",
    },
    "power_bundle": {
        "name": "Усиление бойцов",
        "price": 99,
        "rewards": [("coins", 1200), ("power_points", 350), ("small_box", 2)],
        "description": "1 200 монет + 350 очков силы + 2 малых ящика",
    },
    "mega_bundle": {
        "name": "Меганабор",
        "price": 199,
        "rewards": [("coins", 2500), ("power_points", 700), ("mega_box", 1)],
        "description": "2 500 монет + 700 очков силы + Мегаящик",
    },
    "champion_bundle": {
        "name": "Набор чемпиона",
        "price": 299,
        "rewards": [("coins", 4000), ("power_points", 1200), ("big_box", 3)],
        "description": "4 000 монет + 1 200 очков силы + 3 больших ящика",
    },
}


def special_actions_keyboard(player):
    claimed = player.setdefault("claimed_special_actions", [])
    rows = []
    for action_id, action in SPECIAL_ACTIONS.items():
        if action_id in claimed:
            label = f"✅ {action['name']} — куплено"
            callback_data = "special_actions"
        else:
            label = f"🔥 {action['name']} — {action['price']} 💎"
            callback_data = f"special_action:buy:{action_id}"
        rows.append([InlineKeyboardButton(text=label, callback_data=callback_data)])
    rows.extend([
        [InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ])
    return kb(rows)


@dp.callback_query(F.data == "special_actions")
async def special_actions_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    lines = [
        "🔥 <b>СПЕЦИАЛЬНЫЕ АКЦИИ</b>",
        "",
        "Выгодные наборы ресурсов. Каждую акцию можно купить только один раз.",
        "",
        f"💎 Твой баланс: <b>{p.get('gems', 0)}</b>",
        "",
    ]
    for action in SPECIAL_ACTIONS.values():
        lines.append(f"• <b>{action['name']}</b> — {action['price']} 💎")
        lines.append(f"  {action['description']}")
    await replace_screen(callback.message, "\n".join(lines), special_actions_keyboard(p), "shop")
    await callback.answer()


@dp.callback_query(F.data.startswith("special_action:buy:"))
async def buy_special_action(callback: CallbackQuery):
    p = get_player(callback.from_user)
    action_id = callback.data.rsplit(":", 1)[1]
    action = SPECIAL_ACTIONS.get(action_id)
    if action is None:
        await callback.answer("Акция не найдена.", show_alert=True)
        return

    claimed = p.setdefault("claimed_special_actions", [])
    if action_id in claimed:
        await callback.answer("Ты уже покупал эту акцию.", show_alert=True)
        return
    price = action["price"]
    if p.get("gems", 0) < price:
        await callback.answer(f"Не хватает гемов. Нужно {price} 💎.", show_alert=True)
        return

    p["gems"] -= price
    reward_lines = []
    for kind, amount in action["rewards"]:
        pass_give(p, kind, amount)
        labels = {
            "coins": f"{amount} монет",
            "power_points": f"{amount} очков силы",
            "small_box": f"{amount} малых ящика",
            "big_box": f"{amount} больших ящика",
            "mega_box": f"{amount} Мегаящик",
        }
        reward_lines.append(f"• {labels.get(kind, str(amount) + ' ' + kind)}")

    claimed.append(action_id)
    result_text = (
        "🎉 <b>АКЦИЯ КУПЛЕНА!</b>\n\n"
        + "\n".join(reward_lines)
        + f"\n\nОстаток: {p['gems']} 💎"
    )
    await replace_screen(callback.message, result_text, special_actions_keyboard(p), "shop")
    await callback.answer("Набор получен!")


# ------------------------- СКИНЫ В МАГАЗИНЕ -------------------------

SHOP_SKINS = {
    "harpy_melodie": {"name": "Гарпия Мелоди", "brawler": "melody", "price": 149, "faction": "neutral"},
    "shark_colt": {"name": "Акула Кольт", "brawler": "colt", "price": 49, "faction": "neutral"},
    "ghost_rider_draco": {"name": "Призрачный Всадник Драко", "brawler": "draco", "price": 299, "faction": "neutral"},
    "witch_shelly": {"name": "Колдунья Шелли", "brawler": "shelly", "price": 199, "faction": "neutral"},
    "angel_buster": {"name": "Ангел Бастер", "brawler": "buster", "price": 149, "faction": "angel"},
    "angel_gene": {"name": "Ангел Джин", "brawler": "gene", "price": 49, "faction": "angel"},
    "angel_lily": {"name": "Ангел Лили", "brawler": "lily", "unlock": "angel_drop", "faction": "angel"},
    "light_colt": {"name": "Ангел Света Кольт", "brawler": "colt", "unlock": "angel_gift", "faction": "angel"},
    "heavenly_meg": {"name": "Небесная Мэг", "brawler": "meg", "price": 149, "faction": "angel"},
    "dark_angel_edgar": {"name": "Тёмный Ангел Эдгар", "brawler": "edgar", "unlock": "angel_drop", "faction": "angel"},
    "lightbringer_edgar": {"name": "Светоносный Эдгар", "brawler": "edgar", "unlock": "angel_drop", "faction": "angel"},
    "herald_darkness_edgar": {"name": "Вестник Тьмы Эдгар", "brawler": "edgar", "unlock": "angel_drop", "faction": "angel"},
    "ascended_8bit": {"name": "Вознёсшийся 8-Бит", "brawler": "eight_bit", "price": 149, "faction": "angel"},
    "hellfang": {"name": "Адский Фэнг", "brawler": "fang", "price": 149, "faction": "demon"},
    "imp_colette": {"name": "Бесёнок Колетт", "brawler": "colette", "price": 79, "faction": "demon"},
    "demon_bo": {"name": "Демон Бо", "brawler": "bo", "price": 149, "faction": "demon"},
    "demon_bull": {"name": "Демон Булл", "brawler": "bull", "unlock": "demon_gift", "faction": "demon"},
    "demon_willow": {"name": "Демон Виллоу", "brawler": "willow", "price": 149, "faction": "demon"},
    "demon_mortis": {"name": "Демон Мортис", "brawler": "mortis", "unlock": "demon_drop", "faction": "demon"},
    "devil_mortis": {"name": "Дьявольский Мортис", "brawler": "mortis", "unlock": "demon_drop", "faction": "demon"},
    "otherworld_mortis": {"name": "Потусторонний Мортис", "brawler": "mortis", "unlock": "demon_drop", "faction": "demon"},
    "demon_emz": {"name": "Демон Эмз", "brawler": "emz", "unlock": "demon_drop", "faction": "demon"},
    "devilish_amber": {"name": "Дьявольская Амбер", "brawler": "amber", "price": 0, "faction": "demon"},
    "gloomy_gus": {"name": "Мрачный Гас", "brawler": "gus", "price": 199, "faction": "demon"},
    "dark_angel_colt": {"name": "Тёмный Ангел Кольт", "brawler": "colt", "unlock": "advent", "faction": "angel"},
    "nutcracker_draco": {"name": "Щелкунчик Драко", "brawler": "draco", "unlock": "advent", "faction": "neutral"},
    "angels_larry_lawrie": {"name": "Ангелы Ларри и Лори", "brawler": "larry_lawrie", "unlock": "pass70", "faction": "angel"},
    "radiant_angels_larry_lawrie": {"name": "Сияющие Ангелы Ларри и Лори", "brawler": "larry_lawrie", "unlock": "pass70", "faction": "angel"},
    "dark_angels_larry_lawrie": {"name": "Тёмные Ангелы Ларри и Лори", "brawler": "larry_lawrie", "unlock": "pass70", "faction": "angel"},
}


def _skin_owned(player, skin_id):
    return skin_id in player.setdefault("shop_skins", [])


def _skin_button_label(player, skin_id, skin):
    if _skin_owned(player, skin_id):
        return ("✅ Надет" if player.setdefault("equipped_skins", {}).get(skin["brawler"]) == skin_id else "Надеть")
    if "price" in skin:
        return "БЕСПЛАТНО" if skin["price"] == 0 else f"{skin['price']} 💎"
    unlock_labels = {
        "angel_drop": "Только из ангельских дропов",
        "demon_drop": "Только из демонских дропов",
        "angel_gift": "Подарок Ангела",
        "demon_gift": "Подарок Демона",
        "advent": "Предновогодний календарь",
        "pass70": "Vanilla Pass · 70 уровень",
    }
    return unlock_labels.get(skin.get("unlock"), "Особая награда")


def shop_skins_keyboard(player, faction):
    rows = []
    for skin_id, skin in SHOP_SKINS.items():
        if skin["faction"] != faction:
            continue
        rows.append([InlineKeyboardButton(
            text=f"🎨 {skin['name']} — {_skin_button_label(player, skin_id, skin)}",
            callback_data=(f"shop_skin:equip:{skin_id}" if _skin_owned(player, skin_id)
                           else f"shop_skin:buy:{skin_id}" if "price" in skin
                           else "shop:skins:" + faction)
        )])
    rows.extend([
        [InlineKeyboardButton(text="😈 Перейти к Демонам" if faction == "angel" else "😇 Перейти к Ангелам",
                              callback_data="shop:skins:demon" if faction == "angel" else "shop:skins:angel")],
        [InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")],
    ])
    return kb(rows)


@dp.callback_query(F.data == "shop:skins")
async def shop_skins_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    await replace_screen(
        callback.message,
        "🎨 <b>СКИНЫ СЕЗОНА «БИТВА АНГЕЛОВ И ДЕМОНОВ»</b>\n\nВыбери сторону:",
        kb([
            [InlineKeyboardButton(text="😇 Ангелы", callback_data="shop:skins:angel")],
            [InlineKeyboardButton(text="😈 Демоны", callback_data="shop:skins:demon")],
            [InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")],
        ]),
        "shop"
    )
    await callback.answer()


@dp.callback_query(F.data.in_({"shop:skins:angel", "shop:skins:demon"}))
async def shop_skins_faction(callback: CallbackQuery):
    p = get_player(callback.from_user)
    faction = callback.data.rsplit(":", 1)[1]
    title = "АНГЕЛЫ 😇" if faction == "angel" else "ДЕМОНЫ 😈"
    lines = [f"🎨 <b>СКИНЫ — {title}</b>", "", f"Твои гемы: <b>{p.get('gems', 0)}</b>", ""]
    for skin in SHOP_SKINS.values():
        if skin["faction"] == faction:
            price = f"{skin['price']} 💎" if "price" in skin else _skin_button_label(p, next(k for k,v in SHOP_SKINS.items() if v is skin), skin)
            lines.append(f"• <b>{skin['name']}</b> — {price}")
    await replace_screen(callback.message, "\n".join(lines), shop_skins_keyboard(p, faction), "shop")
    await callback.answer()


@dp.callback_query(F.data.startswith("shop_skin:buy:"))
async def shop_skin_buy(callback: CallbackQuery):
    p = get_player(callback.from_user)
    skin_id = callback.data.rsplit(":", 1)[1]
    skin = SHOP_SKINS.get(skin_id)
    if not skin or "price" not in skin:
        await callback.answer("Этот скин нельзя купить здесь. Получи его указанным способом.", show_alert=True)
        return
    if _skin_owned(p, skin_id):
        await callback.answer("Этот скин уже получен.", show_alert=True)
        return
    price = skin["price"]
    if p.get("gems", 0) < price:
        await callback.answer(f"Не хватает гемов. Нужно {price} 💎.", show_alert=True)
        return
    p["gems"] -= price
    p.setdefault("shop_skins", []).append(skin_id)
    p.setdefault("equipped_skins", {})[skin["brawler"]] = skin_id
    await save_player(callback.from_user.id)
    await replace_screen(
        callback.message,
        f"🎉 <b>СКИН ПОЛУЧЕН!</b>\n\n🎨 {skin['name']}\n💎 Осталось: {p['gems']}",
        shop_skins_keyboard(p, skin["faction"]),
        "shop"
    )
    await callback.answer("Скин получен и надет!")


@dp.callback_query(F.data.startswith("shop_skin:equip:"))
async def shop_skin_equip(callback: CallbackQuery):
    p = get_player(callback.from_user)
    skin_id = callback.data.rsplit(":", 1)[1]
    skin = SHOP_SKINS.get(skin_id)
    if not skin or not _skin_owned(p, skin_id):
        await callback.answer("Сначала получи этот скин.", show_alert=True)
        return
    p.setdefault("equipped_skins", {})[skin["brawler"]] = skin_id
    await save_player(callback.from_user.id)
    await replace_screen(
        callback.message,
        f"✅ Скин «{skin['name']}» надет на {BRAWLERS[skin['brawler']]['name']}.",
        shop_skins_keyboard(p, skin["faction"]),
        "shop"
    )
    await callback.answer("Скин надет!")




# ------------------------- ПРЕДНОВОГОДНИЕ АКЦИИ -------------------------

WINTER_OFFERS = {
    "winter_coins": {
        "name": "Новогодний запас",
        "price": 49,
        "description": "500 монет + 150 очков силы",
        "rewards": [("coins", 500), ("power_points", 150)],
    },
    "winter_mega": {
        "name": "Праздничный набор",
        "price": 99,
        "description": "2 Мегаящика + 300 очков силы",
        "rewards": [("mega_box", 2), ("power_points", 300)],
    },
    "winter_omega": {
        "name": "Набор «Снежный вихрь»",
        "price": 199,
        "description": "3 Омегаящика + 1 000 монет",
        "rewards": [("omega_box", 3), ("coins", 1000)],
    },
}


def winter_offers_keyboard(player):
    claimed = player.setdefault("claimed_winter_offers", [])
    rows = []
    for offer_id, offer in WINTER_OFFERS.items():
        if offer_id in claimed:
            label = f"✅ {offer['name']} — куплено"
            callback_data = "winter_offers"
        else:
            label = f"🎄 {offer['name']} — {offer['price']} 💎"
            callback_data = f"winter_offer:buy:{offer_id}"
        rows.append([InlineKeyboardButton(text=label, callback_data=callback_data)])
    rows.append([InlineKeyboardButton(text="⬅️ В магазин", callback_data="shop")])
    return kb(rows)


@dp.callback_query(F.data == "winter_offers")
async def winter_offers_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = date.today()
    lines = [
        "🎄 <b>ПРЕДНОВОГОДНИЕ АКЦИИ</b>",
        "",
        "Праздничные наборы — отдельно от остальных предложений.",
        "Старые акции и спецпредложения остаются без изменений.",
        "",
        f"💎 Твои гемы: <b>{p.get('gems', 0)}</b>",
        "",
    ]
    for offer in WINTER_OFFERS.values():
        lines.append(f"🎁 <b>{offer['name']}</b> — {offer['price']} 💎")
        lines.append(offer["description"])
        lines.append("")
    if today > date(2026, 12, 31):
        lines.append("Предновогодние предложения завершены.")
    await replace_screen(callback.message, "\n".join(lines), winter_offers_keyboard(p), "shop")
    await callback.answer()


@dp.callback_query(F.data.startswith("winter_offer:buy:"))
async def winter_offer_buy(callback: CallbackQuery):
    p = get_player(callback.from_user)
    offer_id = callback.data.rsplit(":", 1)[1]
    offer = WINTER_OFFERS.get(offer_id)
    if offer is None:
        await callback.answer("Акция не найдена.", show_alert=True)
        return
    if date.today() > date(2026, 12, 31):
        await callback.answer("Предновогодние акции завершены.", show_alert=True)
        return
    claimed = p.setdefault("claimed_winter_offers", [])
    if offer_id in claimed:
        await callback.answer("Ты уже покупал этот набор.", show_alert=True)
        return
    if p.get("gems", 0) < offer["price"]:
        await callback.answer(f"Не хватает гемов. Нужно {offer['price']} 💎.", show_alert=True)
        return
    p["gems"] -= offer["price"]
    for kind, amount in offer["rewards"]:
        pass_give(p, kind, amount)
    claimed.append(offer_id)
    await save_player(callback.from_user.id)
    await replace_screen(
        callback.message,
        f"🎉 <b>ПРЕДНОВОГОДНЯЯ АКЦИЯ ПОЛУЧЕНА!</b>\n\n"
        f"🎁 {offer['name']}\n{offer['description']}\n"
        f"💎 Осталось: {p['gems']}",
        winter_offers_keyboard(p),
        "shop"
    )
    await callback.answer("Набор получен!")

# ------------------------- ЯЩИКИ ---------------------------
