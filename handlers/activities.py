# Дополнительные игровые системы Vanilla Brawl: неделя, коллекция и статистика.
from core import *


WEEKLY_TASKS = {
    "wins": {"title": "Одержать 10 побед", "goal": 10, "reward": 700},
    "battles": {"title": "Сыграть 20 боёв", "goal": 20, "reward": 500},
    "boxes": {"title": "Открыть 10 ящиков", "goal": 10, "reward": 600},
}


def weekly_state(player):
    today = date.today()
    iso = today.isocalendar()
    week_key = f"{iso.year}-{iso.week}"
    if player.get("weekly_tasks_key") != week_key:
        player["weekly_tasks_key"] = week_key
        player["weekly_tasks_base"] = {
            "wins": int(player.get("wins", 0)),
            "battles": int(player.get("battles", 0)),
            "boxes": int(player.get("boxes_opened", 0)),
        }
        player["weekly_tasks_claimed"] = []
    base = player.setdefault("weekly_tasks_base", {})
    fields = {"wins": "wins", "battles": "battles", "boxes": "boxes_opened"}
    state = {}
    for key, task in WEEKLY_TASKS.items():
        progress = max(0, int(player.get(fields[key], 0)) - int(base.get(key, 0)))
        state[key] = {
            "progress": min(progress, task["goal"]),
            "done": progress >= task["goal"],
            "claimed": key in player.setdefault("weekly_tasks_claimed", []),
        }
    return state


@dp.callback_query(F.data == "weekly")
async def weekly_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    state = weekly_state(p)
    lines = ["📅 <b>ЕЖЕНЕДЕЛЬНЫЕ ИСПЫТАНИЯ</b>", "",
             "Выполняй большие цели в течение недели. Прогресс обновляется каждый понедельник.", ""]
    rows = []
    for key, task in WEEKLY_TASKS.items():
        item = state[key]
        status = "✅ Получено" if item["claimed"] else ("🎁 Готово" if item["done"] else "🔒 В процессе")
        lines.extend([f"{status} · <b>{task['title']}</b>",
                      f"Прогресс: {item['progress']}/{task['goal']}",
                      f"Награда: {task['reward']} 🪙", ""])
        if item["done"] and not item["claimed"]:
            rows.append([InlineKeyboardButton(text=f"🎁 Забрать · {task['reward']} монет",
                                              callback_data=f"weekly:claim:{key}")])
    rows.append([InlineKeyboardButton(text="🔄 Обновить", callback_data="weekly")])
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    await save_player(callback.from_user.id)
    await replace_screen(callback.message, "\n".join(lines), kb(rows), None)
    await callback.answer()


@dp.callback_query(F.data.startswith("weekly:claim:"))
async def weekly_claim(callback: CallbackQuery):
    key = callback.data.rsplit(":", 1)[1]
    task = WEEKLY_TASKS.get(key)
    if not task:
        await callback.answer("Задание не найдено.", show_alert=True)
        return
    p = get_player(callback.from_user)
    state = weekly_state(p)
    if state[key]["claimed"]:
        await callback.answer("Награда уже получена.", show_alert=True)
        return
    if not state[key]["done"]:
        await callback.answer("Сначала выполни задание.", show_alert=True)
        return
    p["coins"] = p.get("coins", 0) + task["reward"]
    p.setdefault("weekly_tasks_claimed", []).append(key)
    await save_player(callback.from_user.id)
    await replace_screen(callback.message,
        f"🎉 <b>НАГРАДА ПОЛУЧЕНА!</b>\n\n{task['title']}\n🪙 +{task['reward']} монет",
        back_keyboard("weekly"), None)
    await callback.answer("Монеты начислены!")


@dp.callback_query(F.data == "collection")
async def collection_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    owned = set(p.get("owned", []))
    rarities = ["Стартовый", "Редкий", "Сверхредкий", "Эпический", "Мифический", "Легендарный"]
    lines = ["📚 <b>КОЛЛЕКЦИЯ БОЙЦОВ</b>", "",
             f"Открыто бойцов: <b>{len(owned)}/{len(BRAWLERS)}</b>",
             f"Заполнено: <b>{round(len(owned) / max(1, len(BRAWLERS)) * 100)}%</b>", ""]
    for rarity in rarities:
        group = [(key, data) for key, data in BRAWLERS.items() if data.get("rarity") == rarity]
        count = sum(1 for key, _ in group if key in owned)
        if group:
            lines.append(f"<b>{rarity}</b>: {count}/{len(group)}")
            lines.append(" · ".join(data["name"] if key in owned else "❔" for key, data in group))
            lines.append("")
    lines.append("Открытые бойцы отмечены именами, закрытые — вопросительными знаками.")
    rows = [[InlineKeyboardButton(text="🥊 Открыть список бойцов", callback_data="fighters")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")]]
    await replace_screen(callback.message, "\n".join(lines), kb(rows), "fighters")
    await callback.answer()


@dp.callback_query(F.data == "stats")
async def stats_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    wins = int(p.get("wins", 0))
    losses = int(p.get("losses", 0))
    total = wins + losses
    rate = round(wins / total * 100) if total else 0
    owned = len(p.get("owned", []))
    lines = [
        "📊 <b>СТАТИСТИКА ИГРОКА</b>", "",
        f"⚔️ Всего боёв: <b>{p.get('battles', 0)}</b>",
        f"🥇 Побед: <b>{wins}</b>",
        f"💀 Поражений: <b>{losses}</b>",
        f"📈 Процент побед: <b>{rate}%</b>",
        f"🏆 Кубки: <b>{p.get('trophies', 0)}</b>",
        f"📦 Открыто ящиков и Старр-дропов: <b>{p.get('boxes_opened', 0)}</b>",
        f"🥊 Бойцов в коллекции: <b>{owned}/{len(BRAWLERS)}</b>",
        f"🏅 Очки мастерства: <b>{sum(p.get('mastery', {}).values())}</b>",
        f"🎟 Уровень Vanilla Pass: <b>{p.get('pass_xp', 0) // 100}</b>",
        "",
        f"🪙 Баланс: {p.get('coins', 0)} монет · {p.get('gems', 0)} гемов",
    ]
    await replace_screen(callback.message, "\n".join(lines), back_keyboard("profile"), "profile")
    await callback.answer()


@dp.callback_query(F.data == "random_fighter")
async def random_fighter(callback: CallbackQuery):
    p = get_player(callback.from_user)
    owned = [key for key in p.get("owned", []) if key in BRAWLERS]
    if not owned:
        await callback.answer("Сначала открой хотя бы одного бойца.", show_alert=True)
        return
    key = random.choice(owned)
    p["fighter"] = key
    await save_player(callback.from_user.id)
    data = fighter_stats(p, key)
    await replace_screen(
        callback.message,
        "🎲 <b>СЛУЧАЙНЫЙ БОЕЦ ВЫБРАН!</b>\n\n"
        f"🥊 <b>{data['name']}</b>\n"
        f"Редкость: {data['rarity']}\n"
        f"Уровень: {data['level']}\n"
        f"❤️ Здоровье: {data['health']}\n"
        f"⚔️ Урон: {data['damage']}\n\n"
        "Этот боец теперь выбран для следующего боя.",
        kb([
            [InlineKeyboardButton(text="🎲 Выбрать ещё раз", callback_data="random_fighter")],
            [InlineKeyboardButton(text="🎮 Начать бой", callback_data="play")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
        ]),
        "fighters"
    )
    await callback.answer("Боец выбран!")


@dp.callback_query(F.data == "random_mode")
async def random_mode(callback: CallbackQuery):
    modes = [key for key in MODES if key != "training"]
    key = random.choice(modes)
    mode = MODES[key]
    await replace_screen(
        callback.message,
        "🎲 <b>СЛУЧАЙНЫЙ РЕЖИМ</b>\n\n"
        f"Сегодня выпал режим: <b>{mode['name']}</b>!\n"
        "Попробуй свои силы на арене.",
        kb([
            [InlineKeyboardButton(text="⚔️ Играть в этот режим", callback_data=f"mode:{key}")],
            [InlineKeyboardButton(text="🎲 Другой режим", callback_data="random_mode")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
        ]),
        "mode_select"
    )
    await callback.answer("Режим выбран!")
