# Социальная система Vanilla Brawl: друзья, блокировки и кланы.
from core import *

social_input = {}


def social_player(uid):
    return players.get(int(uid))


def find_vanilla_id(tag):
    tag = (tag or "").strip().upper()
    for uid, player in players.items():
        if str(player.get("vanilla_id", f"VB-{uid}")).upper() == tag:
            return int(uid), player
    return None, None


def is_blocked(a, b):
    pa, pb = social_player(a), social_player(b)
    return bool(
        (pa and int(b) in pa.setdefault("blocked_users", [])) or
        (pb and int(a) in pb.setdefault("blocked_users", []))
    )


def social_keyboard():
    return kb([
        [InlineKeyboardButton(text="👥 Друзья", callback_data="social:friends"),
         InlineKeyboardButton(text="➕ Добавить", callback_data="social:add")],
        [InlineKeyboardButton(text="📨 Заявки", callback_data="social:requests"),
         InlineKeyboardButton(text="🚫 Чёрный список", callback_data="social:blocked")],
        [InlineKeyboardButton(text="🏰 Кланы", callback_data="clan:home")],
        [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")],
    ])


@dp.callback_query(F.data == "social")
async def social_home(callback: CallbackQuery):
    p = get_player(callback.from_user)
    await replace_screen(
        callback.message,
        "👥 <b>ДРУЗЬЯ И СОЦИАЛЬНЫЕ ФУНКЦИИ</b>\n\n"
        f"Друзей: {len(p.setdefault('friends', []))}\n"
        f"Входящих заявок: {len(p.setdefault('friend_requests', []))}\n"
        "Добавляй игроков по Vanilla ID или управляй своим списком.",
        social_keyboard(), "menu"
    )
    await callback.answer()


@dp.callback_query(F.data == "social:add")
async def social_add_start(callback: CallbackQuery):
    social_input[callback.from_user.id] = "friend_add"
    await callback.message.answer("Отправь Vanilla ID игрока (например, VB-123456).")
    await callback.answer()


@dp.callback_query(F.data == "social:friends")
async def social_friends(callback: CallbackQuery):
    p = get_player(callback.from_user)
    friends = p.setdefault("friends", [])
    lines = ["👥 <b>ТВОИ ДРУЗЬЯ</b>", ""]
    rows = []
    for uid in friends[:30]:
        target = social_player(uid)
        if target:
            lines.append(f"• {html.escape(target.get('name', 'Игрок'))} · <code>{html.escape(target.get('vanilla_id', f'VB-{uid}'))}</code>")
            rows.append([InlineKeyboardButton(text=f"🚫 Заблокировать {target.get('name', 'игрок')[:25]}", callback_data=f"social:block:{uid}")])
    if not friends:
        lines.append("Пока нет друзей. Добавь игрока по Vanilla ID.")
    rows.append([InlineKeyboardButton(text="➕ Добавить друга", callback_data="social:add")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="social")])
    await replace_screen(callback.message, "\n".join(lines), kb(rows), "menu")
    await callback.answer()


@dp.callback_query(F.data == "social:requests")
async def social_requests(callback: CallbackQuery):
    p = get_player(callback.from_user)
    requests = p.setdefault("friend_requests", [])
    lines = ["📨 <b>ЗАЯВКИ В ДРУЗЬЯ</b>", ""]
    rows = []
    for uid in requests[:20]:
        target = social_player(uid)
        if target:
            lines.append(f"• {html.escape(target.get('name', 'Игрок'))} · {html.escape(target.get('vanilla_id', f'VB-{uid}'))}")
            rows.append([InlineKeyboardButton(text=f"✅ Принять · {target.get('name', 'Игрок')[:20]}", callback_data=f"social:accept:{uid}"),
                         InlineKeyboardButton(text="❌", callback_data=f"social:decline:{uid}")])
    if not requests:
        lines.append("Новых заявок нет.")
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="social")])
    await replace_screen(callback.message, "\n".join(lines), kb(rows), "menu")
    await callback.answer()


@dp.callback_query(F.data.startswith("social:accept:"))
async def social_accept(callback: CallbackQuery):
    uid = int(callback.data.rsplit(":", 1)[1])
    p = get_player(callback.from_user)
    other = social_player(uid)
    if not other or uid not in p.setdefault("friend_requests", []) or is_blocked(callback.from_user.id, uid):
        await callback.answer("Заявка недоступна.", show_alert=True); return
    p["friend_requests"].remove(uid)
    if uid not in p.setdefault("friends", []): p["friends"].append(uid)
    if callback.from_user.id not in other.setdefault("friends", []): other["friends"].append(callback.from_user.id)
    await save_player(callback.from_user.id); await save_player(uid)
    await social_requests(callback)
    await callback.answer("Теперь вы друзья!")


@dp.callback_query(F.data.startswith("social:decline:"))
async def social_decline(callback: CallbackQuery):
    uid = int(callback.data.rsplit(":", 1)[1])
    p = get_player(callback.from_user)
    if uid in p.setdefault("friend_requests", []): p["friend_requests"].remove(uid)
    await save_player(callback.from_user.id)
    await social_requests(callback)
    await callback.answer("Заявка отклонена.")


@dp.callback_query(F.data.startswith("social:block:"))
async def social_block(callback: CallbackQuery):
    uid = int(callback.data.rsplit(":", 1)[1])
    if uid == callback.from_user.id:
        await callback.answer("Нельзя заблокировать себя.", show_alert=True); return
    p = get_player(callback.from_user)
    p.setdefault("blocked_users", [])
    if uid not in p["blocked_users"]: p["blocked_users"].append(uid)
    p.setdefault("friends", [])
    if uid in p["friends"]: p["friends"].remove(uid)
    other = social_player(uid)
    if other:
        if callback.from_user.id in other.setdefault("friends", []): other["friends"].remove(callback.from_user.id)
        if callback.from_user.id in other.setdefault("friend_requests", []): other["friend_requests"].remove(callback.from_user.id)
        if uid in p.setdefault("friend_requests", []): p["friend_requests"].remove(uid)
        await save_player(uid)
    await save_player(callback.from_user.id)
    await replace_screen(callback.message, "🚫 Игрок заблокирован. Он не сможет отправлять тебе заявки и приглашения.", social_keyboard(), "menu")
    await callback.answer("Добавлен в чёрный список.")


@dp.callback_query(F.data == "social:blocked")
async def social_blocked(callback: CallbackQuery):
    p = get_player(callback.from_user)
    rows = []
    lines = ["🚫 <b>ЧЁРНЫЙ СПИСОК</b>", ""]
    for uid in p.setdefault("blocked_users", [])[:30]:
        target = social_player(uid)
        name = target.get("name", "Игрок") if target else f"Игрок {uid}"
        lines.append(f"• {html.escape(name)}")
        rows.append([InlineKeyboardButton(text=f"Разблокировать {name[:22]}", callback_data=f"social:unblock:{uid}")])
    if not p["blocked_users"]: lines.append("Список пуст.")
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="social")])
    await replace_screen(callback.message, "\n".join(lines), kb(rows), "menu")
    await callback.answer()


@dp.callback_query(F.data.startswith("social:unblock:"))
async def social_unblock(callback: CallbackQuery):
    uid = int(callback.data.rsplit(":", 1)[1])
    p = get_player(callback.from_user)
    if uid in p.setdefault("blocked_users", []): p["blocked_users"].remove(uid)
    await save_player(callback.from_user.id)
    await social_blocked(callback)
    await callback.answer("Игрок разблокирован.")


def locate_clan(uid):
    p = social_player(uid) or {}
    clan_id = p.get("clan_id")
    if not clan_id: return None, None
    for owner_id, owner in players.items():
        clan = owner.get("clan")
        if clan and clan.get("id") == clan_id: return int(owner_id), clan
    return None, None


def clan_home_keyboard(player):
    if player.get("clan_id"):
        return kb([
            [InlineKeyboardButton(text="📋 Состав клана", callback_data="clan:members")],
            [InlineKeyboardButton(text="⚔️ Клановая битва", callback_data="clan:battle")],
            [InlineKeyboardButton(text="🚪 Покинуть клан", callback_data="clan:leave")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="social")],
        ])
    return kb([
        [InlineKeyboardButton(text="➕ Создать клан", callback_data="clan:create")],
        [InlineKeyboardButton(text="🔎 Найти клан по ID", callback_data="clan:join")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="social")],
    ])


@dp.callback_query(F.data == "clan:home")
async def clan_home(callback: CallbackQuery):
    p = get_player(callback.from_user)
    owner_id, clan = locate_clan(callback.from_user.id)
    if clan:
        text = (f"🏰 <b>{html.escape(clan['name'])}</b>\n"
                f"ID клана: <code>{clan['id']}</code>\n"
                f"Участников: {len(clan.get('members', []))}\n"
                f"Лидер: {html.escape(players[owner_id].get('name', 'Игрок'))}")
    else:
        text = "🏰 <b>КЛАНЫ</b>\n\nСоздай собственный клан или вступи в существующий по его ID."
    await replace_screen(callback.message, text, clan_home_keyboard(p), "menu")
    await callback.answer()


@dp.callback_query(F.data == "clan:create")
async def clan_create_start(callback: CallbackQuery):
    if callback.from_user.id in players and players[callback.from_user.id].get("clan_id"):
        await callback.answer("Сначала покинь текущий клан.", show_alert=True); return
    social_input[callback.from_user.id] = "clan_create"
    await callback.message.answer("Напиши название клана (3–20 символов).")
    await callback.answer()


@dp.callback_query(F.data == "clan:join")
async def clan_join_start(callback: CallbackQuery):
    social_input[callback.from_user.id] = "clan_join"
    await callback.message.answer("Отправь ID клана, чтобы подать заявку на вступление.")
    await callback.answer()


@dp.callback_query(F.data == "clan:members")
async def clan_members(callback: CallbackQuery):
    owner_id, clan = locate_clan(callback.from_user.id)
    if not clan:
        await callback.answer("Клан не найден.", show_alert=True); return
    lines = [f"👥 <b>СОСТАВ {html.escape(clan['name'])}</b>", ""]
    for uid in clan.get("members", []):
        member = social_player(uid) or {}
        role = "👑 Лидер" if uid == owner_id else "Участник"
        lines.append(f"• {html.escape(member.get('name', 'Игрок'))} — {role}")
    rows = []
    if callback.from_user.id == owner_id:
        for applicant_id in clan.get("join_requests", [])[:10]:
            applicant = social_player(applicant_id) or {}
            lines.append(f"Заявка: {html.escape(applicant.get('name', 'Игрок'))}")
            rows.append([InlineKeyboardButton(text=f"✅ Принять {applicant.get('name', 'игрок')[:18]}", callback_data=f"clan:accept:{applicant_id}"),
                         InlineKeyboardButton(text="❌ Отклонить", callback_data=f"clan:decline:{applicant_id}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="clan:home")])
    await replace_screen(callback.message, "\n".join(lines), kb(rows), "menu")
    await callback.answer()


@dp.callback_query(F.data == "clan:leave")
async def clan_leave(callback: CallbackQuery):
    uid = callback.from_user.id
    owner_id, clan = locate_clan(uid)
    if not clan:
        await callback.answer("Ты не состоишь в клане.", show_alert=True); return
    if uid == owner_id:
        await callback.answer("Лидер не может покинуть клан. Передай лидерство или распусти клан (позже).", show_alert=True); return
    clan["members"].remove(uid)
    players[uid].pop("clan_id", None)
    await save_player(owner_id); await save_player(uid)
    await clan_home(callback)
    await callback.answer("Ты покинул клан.")


@dp.callback_query(F.data == "clan:battle")
async def clan_battle(callback: CallbackQuery):
    owner_id, clan = locate_clan(callback.from_user.id)
    if not clan:
        await callback.answer("Сначала вступи в клан.", show_alert=True); return
    p = get_player(callback.from_user)
    if p.get("clan_battle_date") == str(date.today()):
        await callback.answer("Сегодня ты уже участвовал в клановой битве.", show_alert=True); return
    p["clan_battle_date"] = str(date.today())
    p["clan_battle_points"] = p.get("clan_battle_points", 0) + max(1, p.get("wins", 0) // 5 + 1)
    clan["points"] = clan.get("points", 0) + p["clan_battle_points"]
    await save_player(callback.from_user.id); await save_player(owner_id)
    await replace_screen(callback.message,
        f"⚔️ <b>КЛАНОВАЯ БИТВА</b>\n\nТвой вклад сегодня: {p['clan_battle_points']} очк.\nОчки клана: {clan['points']}",
        back_keyboard("clan:home"), "menu")
    await callback.answer("Вклад начислен!")


@dp.message(lambda m: m.from_user is not None and m.from_user.id in social_input)
async def social_text_input(message: Message):
    uid = message.from_user.id
    action = social_input.pop(uid, None)
    value = (message.text or "").strip()
    p = get_player(message.from_user)
    if action == "friend_add":
        target_id, target = find_vanilla_id(value)
        if not target:
            await message.answer("Игрок с таким Vanilla ID не найден. Он должен хотя бы один раз запустить бота.")
            return
        if target_id == uid:
            await message.answer("Нельзя добавить самого себя."); return
        if is_blocked(uid, target_id):
            await message.answer("Нельзя отправить заявку: один из игроков заблокировал другого."); return
        if target_id in p.setdefault("friends", []):
            await message.answer("Этот игрок уже у тебя в друзьях."); return
        if uid not in target.setdefault("friend_requests", []):
            target.setdefault("friend_requests", []).append(uid)
        await save_player(target_id)
        await message.answer(f"📨 Заявка отправлена игроку {html.escape(target.get('name', 'Игрок'))}!")
    elif action == "clan_create":
        if len(value) < 3 or len(value) > 20:
            await message.answer("Название должно содержать от 3 до 20 символов."); return
        if p.get("clan_id"):
            await message.answer("Ты уже состоишь в клане."); return
        clan_id = f"CL-{uid}"
        p["clan"] = {"id": clan_id, "name": value, "members": [uid], "points": 0, "join_requests": []}
        p["clan_id"] = clan_id
        await save_player(uid)
        await message.answer(f"🏰 Клан «{html.escape(value)}» создан!\nID клана: <code>{clan_id}</code>")
    elif action == "clan_join":
        owner_id = None
        for candidate_id, candidate in players.items():
            clan = candidate.get("clan")
            if clan and clan.get("id") == value:
                owner_id = int(candidate_id); break
        if owner_id is None:
            await message.answer("Клан с таким ID не найден."); return
        if p.get("clan_id"):
            await message.answer("Сначала покинь текущий клан."); return
        clan = players[owner_id]["clan"]
        if uid not in clan.setdefault("join_requests", []):
            clan["join_requests"].append(uid)
        await save_player(owner_id)
        await message.answer("📨 Заявка в клан отправлена лидеру.")


@dp.callback_query(F.data.startswith("clan:accept:"))
async def clan_accept(callback: CallbackQuery):
    applicant_id = int(callback.data.rsplit(":", 1)[1])
    owner_id, clan = locate_clan(callback.from_user.id)
    if not clan or owner_id != callback.from_user.id or applicant_id not in clan.setdefault("join_requests", []):
        await callback.answer("Заявка недоступна.", show_alert=True); return
    applicant = social_player(applicant_id)
    if not applicant or applicant.get("clan_id"):
        clan["join_requests"].remove(applicant_id)
        await save_player(owner_id)
        await callback.answer("Игрок уже состоит в другом клане.", show_alert=True); return
    if len(clan.setdefault("members", [])) >= 30:
        await callback.answer("В клане уже 30 участников.", show_alert=True); return
    clan["join_requests"].remove(applicant_id)
    clan["members"].append(applicant_id)
    applicant["clan_id"] = clan["id"]
    await save_player(owner_id); await save_player(applicant_id)
    await replace_screen(callback.message, "Игрок принят в клан!", back_keyboard("clan:home"), "menu")
    await callback.answer("Игрок принят!")


@dp.callback_query(F.data.startswith("clan:decline:"))
async def clan_decline(callback: CallbackQuery):
    applicant_id = int(callback.data.rsplit(":", 1)[1])
    owner_id, clan = locate_clan(callback.from_user.id)
    if not clan or owner_id != callback.from_user.id:
        await callback.answer("Недостаточно прав.", show_alert=True); return
    if applicant_id in clan.setdefault("join_requests", []):
        clan["join_requests"].remove(applicant_id)
        await save_player(owner_id)
    await replace_screen(callback.message, "Заявка отклонена.", back_keyboard("clan:home"), "menu")
    await callback.answer("Заявка отклонена.")