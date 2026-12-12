# Админ-панель Vanilla Brawl — доступ только владельцу.
from core import *
from aiogram.filters import Command

ADMIN_ID = 7844240869
admin_sessions = {}

def is_admin(user):
    return bool(user and user.id == ADMIN_ID)

def admin_reward_keyboard():
    return kb([
        [InlineKeyboardButton(text="🪙 Монеты", callback_data="admin:reward:coins"),
         InlineKeyboardButton(text="💎 Гемы", callback_data="admin:reward:gems")],
        [InlineKeyboardButton(text="💪 Очки силы", callback_data="admin:reward:power_points")],
        [InlineKeyboardButton(text="🥊 Выдать бойца", callback_data="admin:reward:brawler")],
        [InlineKeyboardButton(text="🏷 Выдать титул", callback_data="admin:reward:title")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="admin:cancel")],
    ])

@dp.message(Command("admin"))
async def admin_open(message: Message):
    if not is_admin(message.from_user):
        return
    admin_sessions[message.from_user.id] = {"step": "username"}
    await message.answer("🛠 <b>АДМИН-ПАНЕЛЬ</b>\n\nОтправь @username игрока, которому нужно выдать награду.")

@dp.callback_query(F.data.startswith("admin:"))
async def admin_callbacks(callback: CallbackQuery):
    if not is_admin(callback.from_user):
        await callback.answer("Нет доступа.", show_alert=True)
        return
    uid = callback.from_user.id
    session = admin_sessions.get(uid)
    if callback.data == "admin:cancel":
        admin_sessions.pop(uid, None)
        await callback.message.answer("Действие отменено.")
        await callback.answer()
        return
    if not session or "target_id" not in session:
        await callback.answer("Сначала укажи игрока через /admin.", show_alert=True)
        return
    action = callback.data.split(":")[-1]
    if callback.data == "admin:reward:brawler":
        rows = []
        for key, item in BRAWLERS.items():
            rows.append([InlineKeyboardButton(text=item["name"], callback_data=f"admin:brawler:{key}")])
        rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="admin:cancel")])
        await callback.message.answer("Выбери бойца:", reply_markup=kb(rows))
        await callback.answer()
        return
    if callback.data.startswith("admin:brawler:"):
        key = callback.data.rsplit(":", 1)[1]
        target = players.get(session["target_id"])
        if key not in BRAWLERS or target is None:
            await callback.answer("Боец или игрок не найден.", show_alert=True)
            return
        if key not in target.setdefault("owned", []):
            target["owned"].append(key)
        target.setdefault("levels", {}).setdefault(key, 1)
        await save_player(session["target_id"])
        admin_sessions.pop(uid, None)
        await callback.message.answer(f"✅ Игроку @{html.escape(session.get('target_username') or str(session['target_id']))} выдан боец: <b>{BRAWLERS[key]['name']}</b>.")
        await callback.answer("Боец выдан!")
        return
    if callback.data == "admin:reward:title":
        session["step"] = "title"
        await callback.message.answer("Отправь название титула одним сообщением.")
        await callback.answer()
        return
    if callback.data.startswith("admin:reward:"):
        kind = callback.data.rsplit(":", 1)[1]
        if kind not in ("coins", "gems", "power_points"):
            await callback.answer("Награда не найдена.", show_alert=True)
            return
        session["step"] = "amount"
        session["kind"] = kind
        labels = {"coins": "монет", "gems": "гемов", "power_points": "очков силы"}
        await callback.message.answer(f"Сколько {labels[kind]} выдать? Отправь целое число.")
        await callback.answer()
        return
    await callback.answer("Неизвестное действие.", show_alert=True)

@dp.message(lambda m: m.from_user is not None and m.from_user.id == ADMIN_ID)
async def admin_text_input(message: Message):
    session = admin_sessions.get(message.from_user.id)
    if not session:
        return
    text_value = (message.text or "").strip()
    if session.get("step") == "username":
        username = text_value.lstrip("@").lower()
        if not username or any(ch.isspace() for ch in username):
            await message.answer("Укажи корректный @username.")
            return
        matches = [(pid, p) for pid, p in players.items() if p.get("username", "").lower() == username]
        if not matches:
            await message.answer("❌ Игрок с таким username не найден. Бот должен хотя бы раз увидеть его аккаунт — например, игрок должен написать /start или воспользоваться ботом.")
            return
        target_id, target = matches[0]
        session.update({"target_id": target_id, "target_username": username, "step": "reward"})
        await message.answer(
            f"Игрок найден: <b>{html.escape(target.get('name', 'Игрок'))}</b> (@{html.escape(username)})\n"
            f"Монеты: {target.get('coins', 0)} · Гемы: {target.get('gems', 0)}\n\nВыбери награду:",
            reply_markup=admin_reward_keyboard()
        )
        return
    if session.get("step") == "amount":
        try:
            amount = int(text_value)
            if amount <= 0 or amount > 1_000_000_000:
                raise ValueError
        except ValueError:
            await message.answer("Введи целое число от 1 до 1 000 000 000.")
            return
        target_id = session["target_id"]
        target = players.get(target_id)
        if target is None:
            await message.answer("Профиль игрока не найден.")
            admin_sessions.pop(message.from_user.id, None)
            return
        kind = session["kind"]
        target[kind] = int(target.get(kind, 0)) + amount
        await save_player(target_id)
        labels = {"coins": "монет", "gems": "гемов", "power_points": "очков силы"}
        admin_sessions.pop(message.from_user.id, None)
        await message.answer(f"✅ Выдано <b>{amount}</b> {labels[kind]} игроку @{html.escape(session.get('target_username') or str(target_id))}.")
        return
    if session.get("step") == "title":
        if not text_value or len(text_value) > 40:
            await message.answer("Название титула должно содержать от 1 до 40 символов.")
            return
        target_id = session["target_id"]
        target = players.get(target_id)
        if target is None:
            await message.answer("Профиль игрока не найден.")
            admin_sessions.pop(message.from_user.id, None)
            return
        titles = target.setdefault("titles", ["Новичок"])
        if text_value not in titles:
            titles.append(text_value)
        await save_player(target_id)
        admin_sessions.pop(message.from_user.id, None)
        await message.answer(f"✅ Титул «{html.escape(text_value)}» выдан игроку @{html.escape(session.get('target_username') or str(target_id))}.")
