# Ежедневные задания Vanilla Brawl.
from core import *

DAILY_MISSIONS = {
    "win": {"title": "Одержать 1 победу", "field": "wins", "goal": 1, "coins": 180, "gems": 2},
    "boxes": {"title": "Открыть 2 ящика", "field": "boxes_opened", "goal": 2, "coins": 150, "gems": 0},
    "battles": {"title": "Сыграть 2 боя", "field": "battles", "goal": 2, "coins": 120, "gems": 0},
}


def daily_mission_state(player):
    today = str(date.today())
    if player.get("daily_missions_date") != today:
        player["daily_missions_date"] = today
        player["daily_missions_base"] = {
            key: int(player.get(task["field"], 0))
            for key, task in DAILY_MISSIONS.items()
        }
        player["daily_missions_claimed"] = []
    base = player.setdefault("daily_missions_base", {})
    claimed = player.setdefault("daily_missions_claimed", [])
    state = {}
    for key, task in DAILY_MISSIONS.items():
        start = int(base.get(key, player.get(task["field"], 0)))
        progress = max(0, int(player.get(task["field"], 0)) - start)
        state[key] = {
            "progress": min(progress, task["goal"]),
            "goal": task["goal"],
            "done": progress >= task["goal"],
            "claimed": key in claimed,
        }
    return state


def daily_missions_keyboard(state):
    rows = []
    for key, item in state.items():
        if item["done"] and not item["claimed"]:
            rows.append([InlineKeyboardButton(
                text=f"🎁 Забрать награду: {DAILY_MISSIONS[key]['title']}",
                callback_data=f"missions:claim:{key}"
            )])
    rows.append([InlineKeyboardButton(text="🔄 Обновить задания", callback_data="missions")])
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    return kb(rows)


@dp.callback_query(F.data == "missions")
async def daily_missions_screen(callback: CallbackQuery):
    player = get_player(callback.from_user)
    state = daily_mission_state(player)
    lines = [
        "📋 <b>ЕЖЕДНЕВНЫЕ ЗАДАНИЯ</b>",
        "",
        "Выполняй небольшие цели и получай дополнительные награды.",
        "Задания обновляются каждый день.",
        "",
    ]
    for key, task in DAILY_MISSIONS.items():
        item = state[key]
        status = "✅ Получено" if item["claimed"] else ("🎁 Готово к получению" if item["done"] else "🔒 В процессе")
        lines.append(f"{status} · <b>{task['title']}</b>")
        lines.append(f"Прогресс: {item['progress']}/{item['goal']}")
        lines.append(f"Награда: {task['coins']} 🪙" + (f" + {task['gems']} 💎" if task["gems"] else ""))
        lines.append("")
    completed = sum(1 for item in state.values() if item["claimed"])
    lines.append(f"Получено наград сегодня: <b>{completed}/{len(DAILY_MISSIONS)}</b>")
    await save_player(callback.from_user.id)
    await replace_screen(callback.message, "\n".join(lines), daily_missions_keyboard(state), None)
    await callback.answer()


@dp.callback_query(F.data.startswith("missions:claim:"))
async def daily_mission_claim(callback: CallbackQuery):
    key = callback.data.rsplit(":", 1)[1]
    task = DAILY_MISSIONS.get(key)
    if not task:
        await callback.answer("Задание не найдено.", show_alert=True)
        return
    player = get_player(callback.from_user)
    state = daily_mission_state(player)
    item = state[key]
    if item["claimed"]:
        await callback.answer("Эта награда уже получена.", show_alert=True)
        return
    if not item["done"]:
        await callback.answer("Сначала выполни задание.", show_alert=True)
        return
    player["coins"] = player.get("coins", 0) + task["coins"]
    player["gems"] = player.get("gems", 0) + task["gems"]
    player.setdefault("daily_missions_claimed", []).append(key)
    await save_player(callback.from_user.id)
    state = daily_mission_state(player)
    await replace_screen(
        callback.message,
        f"🎉 <b>НАГРАДА ЗА ЗАДАНИЕ ПОЛУЧЕНА!</b>\n\n"
        f"{task['title']}\n"
        f"🪙 +{task['coins']} монет\n"
        + (f"💎 +{task['gems']} гемов\n" if task["gems"] else "")
        + f"\nБаланс: {player.get('coins', 0)} 🪙 · {player.get('gems', 0)} 💎",
        daily_missions_keyboard(state),
        None
    )
    await callback.answer("Награда получена!")
