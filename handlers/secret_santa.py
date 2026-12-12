# Тайный Санта Vanilla Brawl. Состояние события хранится в PostgreSQL.
from core import *
from aiogram.filters import Command
import asyncio

ADMIN_ID = 7844240869
_santa_lock = asyncio.Lock()

GIFT_OPTIONS = {
    "coins_250": {"label": "250 монет", "kind": "coins", "amount": 250, "icon": "🪙"},
    "coins_500": {"label": "500 монет", "kind": "coins", "amount": 500, "icon": "🪙"},
    "gems_10": {"label": "10 гемов", "kind": "gems", "amount": 10, "icon": "💎"},
    "gems_25": {"label": "25 гемов", "kind": "gems", "amount": 25, "icon": "💎"},
    "pp_50": {"label": "50 очков силы", "kind": "power_points", "amount": 50, "icon": "💪"},
    "pp_100": {"label": "100 очков силы", "kind": "power_points", "amount": 100, "icon": "💪"},
    "box_small": {"label": "Малый ящик", "kind": "box", "box": "small", "icon": "🎁"},
    "box_big": {"label": "Большой ящик", "kind": "box", "box": "big", "icon": "🎁"},
    "box_mega": {"label": "Мегаящик", "kind": "box", "box": "mega", "icon": "🎁"},
    "box_omega": {"label": "Омегаящик", "kind": "box", "box": "omega", "icon": "🎁"},
    "drop_rare": {"label": "Редкий старр-дроп", "kind": "drop", "drop": "rare", "icon": "🌟"},
    "drop_super": {"label": "Сверхредкий старр-дроп", "kind": "drop", "drop": "super", "icon": "🌟"},
    "drop_epic": {"label": "Эпический старр-дроп", "kind": "drop", "drop": "epic", "icon": "🌟"},
    "drop_mythic": {"label": "Мифический старр-дроп", "kind": "drop", "drop": "mythic", "icon": "🌟"},
    "drop_legendary": {"label": "Легендарный старр-дроп", "kind": "drop", "drop": "legendary", "icon": "🌟"},
    "skin_shark_colt": {"label": "Скин «Акула Кольт»", "kind": "skin", "skin": "shark_colt", "brawler": "colt", "icon": "🎨"},
    "skin_witch_shelly": {"label": "Скин «Колдунья Шелли»", "kind": "skin", "skin": "witch_shelly", "brawler": "shelly", "icon": "🎨"},
    "skin_harpy_melodie": {"label": "Скин «Гарпия Мелоди»", "kind": "skin", "skin": "harpy_melodie", "brawler": "melody", "icon": "🎨"},
    "skin_ghost_draco": {"label": "Скин «Призрачный Всадник Драко»", "kind": "skin", "skin": "ghost_rider_draco", "brawler": "draco", "icon": "🎨"},
    "title_vanilla": {"label": "Титул «Тайный Санта»", "kind": "title", "title": "Тайный Санта", "icon": "🏷"},
}

DEFAULT_STATE = {
    "status": "closed",
    "participants": [],
    "assignments": {},
    "sent": {},
}

async def load_santa():
    if db_pool is None:
        return None
    async with db_pool.acquire() as conn:
        raw = await conn.fetchval("SELECT data FROM secret_santa WHERE id = 1")
    if not raw:
        return {"status": "closed", "participants": [], "assignments": {}, "sent": {}}
    if isinstance(raw, str):
        raw = json.loads(raw)
    return raw

async def save_santa(state):
    if db_pool is None:
        raise RuntimeError("PostgreSQL не подключён")
    payload = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    async with db_pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO secret_santa (id, data, updated_at) VALUES (1, $1::jsonb, NOW()) "
            "ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, updated_at = NOW()",
            payload
        )

def santa_admin_keyboard(status):
    rows = []
    if status == "closed":
        rows.append([InlineKeyboardButton(text="🟢 Открыть регистрацию", callback_data="santa:open")])
    elif status == "open":
        rows.append([InlineKeyboardButton(text="🔒 Закрыть регистрацию", callback_data="santa:close")])
        rows.append([InlineKeyboardButton(text="🎲 Провести распределение", callback_data="santa:draw")])
    elif status == "ready":
        rows.append([InlineKeyboardButton(text="🎲 Провести распределение", callback_data="santa:draw")])
    elif status == "drawn":
        rows.append([InlineKeyboardButton(text="🏁 Завершить событие", callback_data="santa:finish")])
    return kb(rows)

def santa_user_keyboard():
    return kb([[InlineKeyboardButton(text="🎅 Участвовать", callback_data="santa:join")]])

def gift_keyboard():
    rows = []
    for key, gift in GIFT_OPTIONS.items():
        rows.append([InlineKeyboardButton(text=f"{gift['icon']} {gift['label']}", callback_data=f"santa:gift:{key}")])
    return kb(rows)

async def santa_admin_screen(message):
    state = await load_santa()
    if state is None:
        await message.answer("❌ Тайный Санта требует подключённую PostgreSQL. Добавь DATABASE_URL в Render.")
        return
    await message.answer(
        "🎅 <b>УПРАВЛЕНИЕ ТАЙНЫМ САНТОЙ</b>\n\n"
        f"Статус: <b>{state['status']}</b>\n"
        f"Участников: <b>{len(state['participants'])}</b>\n"
        f"Подарков отправлено: <b>{len(state['sent'])}</b>",
        reply_markup=santa_admin_keyboard(state["status"])
    )

@dp.message(Command("santa"))
async def santa_command(message: Message):
    if message.chat.type != "private":
        await message.answer("Открой личный чат с ботом и напиши /santa.")
        return
    state = await load_santa()
    if state is None:
        await message.answer("❌ Событие пока недоступно: не подключена PostgreSQL.")
        return
    p = get_player(message.from_user)
    if message.from_user.id == ADMIN_ID:
        await santa_admin_screen(message)
        return
    if state["status"] == "closed":
        await message.answer("🎅 Сейчас регистрация в Тайного Санту закрыта.")
    elif state["status"] == "open":
        joined = message.from_user.id in state["participants"]
        await message.answer(
            "🎅 <b>ТАЙНЫЙ САНТА VANILLA BRAWL</b>\n\n"
            "Участвуй в обмене подарками со всеми игроками бота! Каждый участник получит один бесплатный подарок для отправки. Бойцов в подарках нет.\n\n"
            + ("✅ Ты уже участвуешь!" if joined else "Нажми кнопку, чтобы присоединиться."),
            reply_markup=None if joined else santa_user_keyboard()
        )
    elif state["status"] == "ready":
        await message.answer("🎅 Регистрация закрыта. Скоро будет проведено распределение!")
    else:
        await message.answer("🎅 Распределение уже проведено. Проверь сообщения от бота!")

@dp.callback_query(F.data == "santa:screen")
async def santa_screen(callback: CallbackQuery):
    if callback.message.chat.type != "private":
        await callback.answer("Открой личный чат с ботом, чтобы участвовать.", show_alert=True)
        return
    state = await load_santa()
    if state is None:
        await callback.answer("Тайный Санта пока недоступен: не подключена PostgreSQL.", show_alert=True)
        return
    if callback.from_user.id == ADMIN_ID:
        await santa_admin_screen(callback.message)
        await callback.answer()
        return
    uid = callback.from_user.id
    if state["status"] == "open":
        if uid in state["participants"]:
            text_value = "🎅 Ты уже зарегистрирован! Жди закрытия регистрации и распределения."
            markup = None
        else:
            text_value = "🎅 <b>ТАЙНЫЙ САНТА VANILLA BRAWL</b>\n\nКаждый участник получает один бесплатный подарок для отправки случайному игроку. Монеты и гемы тратить не нужно. Бойцов в подарках нет."
            markup = santa_user_keyboard()
    elif state["status"] == "ready":
        text_value = "🔒 Регистрация закрыта. Скоро будет распределение!"
        markup = None
    elif state["status"] == "drawn":
        text_value = "🎁 Распределение проведено! Проверь личные сообщения от бота."
        markup = None
    else:
        text_value = "🎅 Регистрация в Тайного Санту пока не открыта."
        markup = None
    await callback.message.answer(text_value, reply_markup=markup)
    await callback.answer()

@dp.callback_query(F.data == "santa:join")
async def santa_join(callback: CallbackQuery):
    if callback.message.chat.type != "private":
        await callback.answer("Участвовать можно только в личном чате с ботом.", show_alert=True)
        return
    async with _santa_lock:
        state = await load_santa()
        if state is None or state["status"] != "open":
            await callback.answer("Регистрация сейчас закрыта.", show_alert=True)
            return
        uid = callback.from_user.id
        if uid in state["participants"]:
            await callback.answer("Ты уже участвуешь!")
            return
        state["participants"].append(uid)
        await save_santa(state)
    get_player(callback.from_user)
    await save_player(uid)
    await callback.message.edit_text("🎅 Ты зарегистрирован в Тайном Санте! Когда распределение будет готово, бот пришлёт имя игрока, которому ты отправишь бесплатный подарок.")
    await callback.answer("Ты участвуешь!")

@dp.callback_query(F.data.in_({"santa:open", "santa:close", "santa:draw", "santa:finish"}))
async def santa_admin_actions(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Нет доступа.", show_alert=True)
        return
    action = callback.data.split(":", 1)[1]
    async with _santa_lock:
        state = await load_santa()
        if state is None:
            await callback.answer("PostgreSQL не подключена.", show_alert=True)
            return
        if action == "open":
            if state["status"] != "closed":
                await callback.answer("Сначала заверши текущее событие.", show_alert=True); return
            state = {"status": "open", "participants": [], "assignments": {}, "sent": {}}
            await save_santa(state)
            result = "🟢 Регистрация открыта! Игроки могут написать /santa."
        elif action == "close":
            if state["status"] != "open":
                await callback.answer("Регистрация не открыта.", show_alert=True); return
            state["status"] = "ready"
            await save_santa(state)
            result = "🔒 Регистрация закрыта. Теперь можно провести распределение."
        elif action == "draw":
            if state["status"] != "ready" or len(state["participants"]) < 2:
                await callback.answer("Нужно минимум 2 участника и открытая регистрация.", show_alert=True); return
            ids = list(state["participants"])
            recipients = ids[:]
            for _ in range(100):
                random.shuffle(recipients)
                if all(a != b for a, b in zip(ids, recipients)):
                    break
            else:
                await callback.answer("Не удалось распределить участников.", show_alert=True); return
            state["assignments"] = {str(sender): recipient for sender, recipient in zip(ids, recipients)}
            state["status"] = "drawn"
            await save_santa(state)
            result = f"🎲 Распределение завершено! Участников: {len(ids)}. Каждому отправлено задание."
            assignments = dict(state["assignments"])
        elif action == "finish":
            if state["status"] != "drawn":
                await callback.answer("Событие ещё не проведено.", show_alert=True); return
            state = {"status": "closed", "participants": [], "assignments": {}, "sent": {}}
            await save_santa(state)
            result = "🏁 Событие завершено. Можно открыть новую регистрацию."
            assignments = {}
        else:
            await callback.answer("Неизвестная команда.", show_alert=True); return
    if action == "draw":
        for sender_text, recipient_id in assignments.items():
            sender_id = int(sender_text)
            recipient = players.get(int(recipient_id), {})
            recipient_name = html.escape(recipient.get("name", "Игрок"))
            try:
                await bot.send_message(
                    sender_id,
                    "🎅 <b>ТВОЙ ТАЙНЫЙ САНТА!</b>\n\n"
                    f"Тебе выпал игрок: <b>{recipient_name}</b>.\n"
                    "Выбери один бесплатный подарок — твои ресурсы не тратятся:",
                    reply_markup=gift_keyboard()
                )
            except Exception:
                logger.exception("Не удалось отправить задание Тайного Санты пользователю %s", sender_id)
    await callback.message.answer(result, reply_markup=santa_admin_keyboard((await load_santa())["status"]))
    await callback.answer("Готово!")

@dp.callback_query(F.data.startswith("santa:gift:"))
async def santa_send_gift(callback: CallbackQuery):
    if callback.message.chat.type != "private":
        await callback.answer("Подарки можно отправлять только в личном чате.", show_alert=True)
        return
    gift_key = callback.data.rsplit(":", 1)[1]
    gift = GIFT_OPTIONS.get(gift_key)
    if not gift:
        await callback.answer("Подарок не найден.", show_alert=True); return
    async with _santa_lock:
        state = await load_santa()
        uid = callback.from_user.id
        recipient_id = (state or {}).get("assignments", {}).get(str(uid))
        if not recipient_id or state.get("status") != "drawn":
            await callback.answer("У тебя нет активного задания Тайного Санты.", show_alert=True); return
        if str(uid) in state.get("sent", {}):
            await callback.answer("Ты уже отправил подарок.", show_alert=True); return
        recipient_id = int(recipient_id)
        recipient = players.get(recipient_id)
        if recipient is None:
            await callback.answer("Профиль получателя не найден. Напиши администратору.", show_alert=True); return
        label = gift["label"]
        if gift["kind"] in ("coins", "gems", "power_points"):
            field = gift["kind"]
            recipient[field] = int(recipient.get(field, 0)) + gift["amount"]
        elif gift["kind"] in ("box", "drop"):
            config = BOXES[gift["box"]] if gift["kind"] == "box" else STAR_DROPS[gift["drop"]]
            coins = random.randint(*config["coins"])
            pp = random.randint(*config["pp"])
            recipient["coins"] = int(recipient.get("coins", 0)) + coins
            recipient["power_points"] = int(recipient.get("power_points", 0)) + pp
            label += f" (внутри: +{coins} монет и +{pp} очков силы)"
        elif gift["kind"] == "skin":
            skins = recipient.setdefault("shop_skins", [])
            if gift["skin"] in skins:
                recipient["gems"] = int(recipient.get("gems", 0)) + 50
                label += " (скин уже был, вместо него +50 гемов)"
            else:
                skins.append(gift["skin"])
        elif gift["kind"] == "title":
            titles = recipient.setdefault("titles", ["Новичок"])
            if gift["title"] not in titles:
                titles.append(gift["title"])
            else:
                recipient["gems"] = int(recipient.get("gems", 0)) + 25
                label += " (титул уже был, вместо него +25 гемов)"
        await save_player(recipient_id)
        state.setdefault("sent", {})[str(uid)] = {"recipient": recipient_id, "gift": gift_key}
        await save_santa(state)
    try:
        await bot.send_message(
            recipient_id,
            "🎁 <b>ТЕБЕ ПРИШЁЛ ПОДАРОК!</b>\n\n"
            f"Твой Тайный Санта отправил: <b>{html.escape(label)}</b>.\n"
            "🎅 Отправитель останется в секрете!"
        )
    except Exception:
        logger.exception("Не удалось уведомить получателя Тайного Санты %s", recipient_id)
    await callback.message.edit_text(f"🎉 Подарок отправлен игроку!\n\n🎁 {html.escape(label)}\n\nТвоё имя останется в тайне.")
    await callback.answer("Подарок отправлен!")
