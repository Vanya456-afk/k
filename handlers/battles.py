# Обработчики Vanilla Brawl: battles.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


@dp.callback_query(F.data.startswith("mode:"))
async def start_battle(callback: CallbackQuery):
    p = get_player(callback.from_user)
    uid = callback.from_user.id
    mode = callback.data.split(":", 1)[1]
    if mode not in MODES:
        await callback.answer("Режим не найден!", show_alert=True)
        return
    if uid in battles:
        await callback.answer("Ты уже в бою!", show_alert=True)
        return
    b = get_brawler(uid)
    ally_count = 1 if mode == "duo" else (2 if mode in ("3v3", "knockout") else 0)
    ally_pool = [x["name"] for k, x in BRAWLERS.items() if k != p["fighter"]]
    allies = [{"name": random.choice(ally_pool), "hp": random.randint(700, 1100), "damage": random.randint(70, 130)} for _ in range(ally_count)]
    battles[uid] = {
        "allies": allies,
        "hp": b["health"],
        "enemy_hp": MODES[mode]["enemy_hp"],
        "super_used": False,
        "mode": mode,
        "brawler": b,
    }
    p["battles"] += 1
    pass_add_progress(p, "battles", 1)
    await replace_screen(
        callback.message,
        "🚀 <b>БОЙ НАЧАЛСЯ!</b>\n\n" + battle_text(battles[uid]),
        battle_keyboard(), None
    )
    await callback.answer("Вперёд!")


@dp.callback_query(F.data.startswith("battle:"))
async def battle_action(callback: CallbackQuery):
    uid = callback.from_user.id
    p = get_player(callback.from_user)
    if uid not in battles:
        await callback.answer("Ты сейчас не в бою!", show_alert=True)
        return
    battle = battles[uid]
    action = callback.data.split(":", 1)[1]
    b = battle["brawler"]
    mode = MODES[battle["mode"]]

    if action == "giveup":
        del battles[uid]
        p["losses"] += 1
        await replace_screen(callback.message, "🏳️ Ты покинул бой. Поражение засчитано.", back_keyboard(), None)
        await callback.answer()
        return

    if action == "attack":
        damage = random.randint(int(b["damage"] * 0.75), int(b["damage"] * 1.25))
        result = f"⚔️ Ты нанёс {damage} урона!"
    elif action == "super":
        if battle["super_used"]:
            await callback.answer("Супер уже использован!", show_alert=True)
            return
        damage = int(b["damage"] * 2.2)
        battle["super_used"] = True
        result = f"💥 СУПЕР! Нанесено {damage} урона!"
    elif action == "heal":
        healing = random.randint(100, 200)
        old_hp = battle["hp"]
        battle["hp"] = min(b["health"], battle["hp"] + healing)
        damage = 0
        result = f"💚 Восстановлено {battle['hp'] - old_hp} здоровья!"
    else:
        await callback.answer()
        return

    battle["enemy_hp"] -= damage
    ally_damage = 0
    for ally in battle.get("allies", []):
        if ally["hp"] > 0 and battle["enemy_hp"] > 0:
            hit = random.randint(int(ally["damage"] * 0.7), int(ally["damage"] * 1.2))
            battle["enemy_hp"] -= hit
            ally_damage += hit

    if battle["enemy_hp"] <= 0:
        del battles[uid]
        p["wins"] += 1
        first_win_bonus = ""
        if not p.get("first_win_bonus_claimed"):
            p["coins"] = p.get("coins", 0) + 150
            p["gems"] = p.get("gems", 0) + 3
            p["first_win_bonus_claimed"] = True
            first_win_bonus = "\n🎉 Бонус за первую победу: +150 монет и +3 гема!"
        mastery_points = feature_mastery_win(p)
        pass_add_progress(p, "wins", 1)
        p["trophies"] += mode["reward"] * (2 if vip_active(p) else 1)
        achievement_messages = feature_check_achievements(p)
        p["coins"] += mode["coins"]
        road_messages = unlock_trophy_road(p)
        extra_lines = road_messages + achievement_messages
        extra = ("\n\n" + "\n".join(extra_lines)) if extra_lines else ""
        extra += f"\n🏅 Мастерство {BRAWLERS[p['fighter']]['name']}: {mastery_points}"
        extra += first_win_bonus
        text = (
            "🏆 <b>ПОБЕДА!</b>\n\n"
            f"{result}\n" + (f"👥 Напарники нанесли {ally_damage} урона.\n" if ally_damage else "") + "\n"
            f"🏆 +{mode['reward']} кубков\n"
            f"🪙 +{mode['coins']} монет"
            f"{extra}"
        )
        await save_player(uid)
        await replace_screen(callback.message, text, back_keyboard(), None)
        await callback.answer("Победа!")
        return

    enemy_damage = random.randint(*mode["enemy_damage"])
    battle["hp"] -= enemy_damage
    if battle["hp"] <= 0:
        del battles[uid]
        p["losses"] += 1
        await replace_screen(
            callback.message,
            "💀 <b>ПОРАЖЕНИЕ!</b>\n\n"
            f"{result}\nПротивник нанёс {enemy_damage} урона.\n\nПопробуй ещё раз!",
            back_keyboard(), None
        )
        await callback.answer("Поражение!")
        return

    await replace_screen(
        callback.message,
        battle_text(battle) + f"\n\n{result}\n" + (f"👥 Напарники нанесли {ally_damage} урона.\n" if ally_damage else "") + f"👾 Враг нанёс {enemy_damage} урона.",
        battle_keyboard(), None
    )
    await callback.answer()




# ------------------------- VANILLA PASS -------------------------

PASS_LEVEL_XP = 100
PASS_PRICE_STARS = 50

BONUS_REWARDS = {
    "обычная": [
        ("50 монет", "coins", 50, "100 очков силы", "power_points", 100, 2),
        ("Маленький ящик", "small_box", 1, "250 монет", "coins", 250, 5),
        ("3 гема", "gems", 3, "3 Старр-дропа", "stardrops", 3, 6),
    ],
    "необычная": [
        ("250 монет", "coins", 250, "Большой ящик", "big_box", 1, 10),
        ("850 очков силы", "power_points", 850, "3 Мегаящика", "mega_box", 3, 29),
        ("7 гемов", "gems", 7, "Любой эпический боец", "epic_brawler", 1, 59),
    ],
    "редкая": [
        ("Мегаящик", "mega_box", 1, "15 Старр-дропов", "stardrops", 15, 39),
        ("Мегаящик", "mega_box", 1, "Омегаящик", "omega_box", 1, 69),
        ("20 гемов", "gems", 20, "3 Омегаящика", "omega_box", 3, 149),
    ],
}

def pass_level(p):
    return p.get("pass_xp", 0) // PASS_LEVEL_XP

def pass_bonus_level(p):
    return max(0, pass_level(p) - 50)

def pass_add_progress(p, kind, amount=1):
    today = str(date.today())
    if p.get("pass_daily_date") != today:
        p["pass_daily_date"] = today
        p["pass_daily"] = {"battles": 0, "wins": 0}
        p["pass_done"] = [q for q in p.get("pass_done", []) if not q.startswith("daily:")]
    daily = p.setdefault("pass_daily", {"battles": 0, "wins": 0})
    season = p.setdefault("pass_season", {"wins": 0, "boxes": 0})
    if kind in ("battles", "wins"):
        daily[kind] = daily.get(kind, 0) + amount
    if kind in ("wins", "boxes"):
        season[kind] = season.get(kind, 0) + amount
    quests = [
        ("daily:battles", daily.get("battles", 0), 3, 50, "Сыграть 3 боя"),
        ("daily:wins", daily.get("wins", 0), 2, 75, "Победить 2 раза"),
        ("season:wins", season.get("wins", 0), 20, 250, "Одержать 20 побед"),
        ("season:boxes", season.get("boxes", 0), 5, 200, "Открыть 5 ящиков"),
    ]
    messages = []
    for qid, progress, target, xp, title in quests:
        if progress >= target and qid not in p.setdefault("pass_done", []):
            p["pass_done"].append(qid)
            p["pass_xp"] = p.get("pass_xp", 0) + (xp * 2 if vip_active(p) else xp)
            messages.append(f"✅ {title}: +{xp} XP")
    return messages

def pass_keyboard(p):
    plus_label = "✅ Vanilla Plus куплен" if p.get("pass_plus") else ("⭐ Купить Vanilla Plus — 25 Stars (VIP)" if vip_active(p) else "⭐ Купить Vanilla Plus — 50 Stars")
    return kb([
        [InlineKeyboardButton(text="📋 Квесты", callback_data="vpass:quests")],
        [InlineKeyboardButton(text="🎁 Награды", callback_data="vpass:rewards")],
        [InlineKeyboardButton(text=plus_label, callback_data="vpass:buy")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ])

def pass_rewards_keyboard(p):
    rows = []
    if pass_level(p) >= 25 and "25free" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🎁 Забрать Омегаящик (25)", callback_data="vpass:claim25free")])
    if pass_level(p) >= 25 and p.get("pass_plus") and "25plus" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🥊 Забрать Кольта (25)", callback_data="vpass:claim25plus")])
    if pass_level(p) >= 50 and "50free" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🏆 Забрать награду (50)", callback_data="vpass:claim50free")])
    if pass_level(p) >= 50 and p.get("pass_plus") and "50plus" not in p["pass_rewards"]:
        rows.append([InlineKeyboardButton(text="🏴‍☠️ Забрать Корсара Кольта", callback_data="vpass:claim50plus")])
    if pass_bonus_level(p) > len(p.get("pass_bonus_claimed", [])):
        rows.append([InlineKeyboardButton(text="🎲 Получить бонусный уровень", callback_data="vpass:bonus")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="vpass")])
    return kb(rows)

def pass_give(p, kind, amount):
    if kind == "coins":
        p["coins"] += amount
    elif kind == "gems":
        p["gems"] += amount
    elif kind == "power_points":
        p["power_points"] = p.get("power_points", 0) + amount
    elif kind == "small_box":
        p["small_boxes"] = p.get("small_boxes", 0) + amount
    elif kind == "big_box":
        p["big_boxes"] = p.get("big_boxes", 0) + amount
    elif kind == "mega_box":
        p["mega_boxes"] = p.get("mega_boxes", 0) + amount
    elif kind == "omega_box":
        p["omega_boxes"] = p.get("omega_boxes", 0) + amount
    elif kind == "stardrops":
        p["bonus_stardrops"] = p.get("bonus_stardrops", 0) + amount
