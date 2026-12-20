# Обработчики Vanilla Brawl: main.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


@dp.message(CommandStart())
async def start(message: Message):
    if not message.from_user:
        return
    is_new_player = message.from_user.id not in players
    player = get_player(message.from_user)
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and parts[1].startswith("ref_"):
        try:
            referrer_id = int(parts[1][4:])
        except ValueError:
            referrer_id = 0
        uid = message.from_user.id
        if referrer_id and referrer_id != uid and not player.get("referred_by"):
            referrer = players.get(referrer_id)
            if referrer:
                player["referred_by"] = referrer_id
                player["coins"] = player.get("coins", 0) + 300
                player["gems"] = player.get("gems", 0) + 5
                referrer["referral_count"] = referrer.get("referral_count", 0) + 1
                referrer["coins"] = referrer.get("coins", 0) + 500
                referrer["gems"] = referrer.get("gems", 0) + 10
                await save_player(uid)
                await save_player(referrer_id)
                await message.answer("🎉 Ты пришёл по приглашению! Получено: 300 монет и 5 гемов.")
                try:
                    await bot.send_message(referrer_id, f"🎉 По твоей ссылке пришёл новый игрок! +500 монет и 10 гемов. Всего приглашено: {referrer['referral_count']}.")
                except Exception:
                    pass

    if is_new_player:
        welcome_keyboard = kb([
            [InlineKeyboardButton(text="🎮 Сыграть первый бой", callback_data="play")],
            [InlineKeyboardButton(text="🎁 Посмотреть ящики", callback_data="boxes")],
            [InlineKeyboardButton(text="😇😈 Сезонное событие", callback_data="events")],
            [InlineKeyboardButton(text="➡️ Открыть главное меню", callback_data="menu")],
        ])
        await send_screen(
            message.chat.id,
            "⭐ <b>ДОБРО ПОЖАЛОВАТЬ В VANILLA BRAWL!</b>\n\n"
            "Это твоя первая игра. Начни с любого из трёх шагов:\n\n"
            "🎮 <b>Сыграй бой</b> — выбери режим и попробуй сражение.\n"
            "🎁 <b>Открой ящик</b> — потрать монеты и получи награды.\n"
            "😇😈 <b>Загляни в событие</b> — выбери сторону Ангелов или Демонов.\n\n"
            "У тебя уже есть стартовые монеты и гемы. Приятной игры!",
            welcome_keyboard,
            image=None,
            owner_id=message.from_user.id
        )
        return

    await show_main_menu(message.chat.id, message.from_user)


@dp.callback_query(F.data == "help")
async def help_screen(callback: CallbackQuery):
    text = (
        "❓ <b>ПОМОЩЬ — VANILLA BRAWL</b>\n\n"
        "Добро пожаловать! Вот как пользоваться ботом:\n\n"
        "🎮 <b>Игра</b> — нажми «Играть», выбери режим и сражайся. "
        "За бои можно получать кубки, монеты и прогресс Vanilla Pass.\n\n"
        "🥊 <b>Бойцы</b> — смотри свою коллекцию, выбирай бойца и проверяй его уровень и мастерство. "
        "Улучшения повышают характеристики.\n\n"
        "👤 <b>Профиль</b> — здесь отображаются твоя статистика, титул и Vanilla ID. "
        "Там же можно выбрать доступный титул.\n\n"
        "🛒 <b>Магазин</b> — покупай ящики, Старр-дропы, скины и спецпредложения за игровую валюту. "
        "В разделе «Акции дня» появляются ежедневные предложения, а «Ежедневные награды» позволяют забрать подарок.\n\n"
        "🎁 <b>Ящики</b> — открывай ящики и получай награды.\n\n"
        "🎟 <b>Vanilla Pass</b> — выполняй задания, зарабатывай XP и забирай награды сезона.\n\n"
        "🌟 <b>Путь к славе</b> — получай награды за достижение порогов кубков.\n\n"
        "🏆 <b>Списки лидеров</b> — сравнивай свои результаты с другими игроками.\n\n"
        "🎯 <b>Достижения</b> — выполняй игровые цели и забирай награды.\n\n"
        "🎟 <b>Промокоды</b> — активируй действующие промокоды.\n\n"
        "💡 <b>Совет:</b> используй кнопки под сообщениями для перехода между разделами. "
        "В группах игровые меню принадлежат тому, кто их открыл.\n\n"
        "Если меню устарело после перезапуска бота, отправь /start."
    )
    await replace_screen(callback.message, text, back_keyboard("menu"), "menu")
    await callback.answer()


@dp.callback_query(F.data == "menu")
async def menu(callback: CallbackQuery):
    await safe_delete(callback.message)
    await show_main_menu(callback.message.chat.id, callback.from_user)
    await callback.answer()


# ------------------------- ИГРА -----------------------------


@dp.callback_query(F.data == "play")
async def play(callback: CallbackQuery):
    uid = callback.from_user.id
    # Если прошлый бой не завершён, возвращаем игрока в него,
    # а не предлагаем начать второй бой поверх первого.
    if uid in battles:
        await replace_screen(
            callback.message,
            "⚔️ <b>У ТЕБЯ УЖЕ ИДЁТ БОЙ!</b>\n\n"
            + battle_text(battles[uid])
            + "\n\nПродолжай сражение или нажми «Сдаться», чтобы начать заново.",
            battle_keyboard(), None
        )
        await callback.answer("Вернул тебя в активный бой.")
        return

    await replace_screen(
        callback.message,
        "🎮 <b>ВЫБОР РЕЖИМА</b>\n\nВыбери режим, в котором хочешь сразиться!",
        mode_keyboard(), "mode_select"
    )
    await callback.answer()


# ------------------------- ПРОФИЛЬ -------------------------


@dp.callback_query(F.data == "referrals")
async def referrals_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{callback.from_user.id}"
    await replace_screen(callback.message,
        "🎁 <b>РЕФЕРАЛЬНАЯ СИСТЕМА</b>\n\n"
        f"Твоя ссылка:\n<code>{link}</code>\n\n"
        f"Приглашено игроков: <b>{p.get('referral_count', 0)}</b>\n"
        "Награда за нового игрока: тебе — 500 монет и 10 гемов, другу — 300 монет и 5 гемов. "
        "Награда начисляется один раз после первого запуска бота по твоей ссылке.",
        kb([[InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")]]), "menu")
    await callback.answer()


@dp.message(F.text == "/invite")
async def invite_command(message: Message):
    """Быстрый доступ к уже существующей реферальной системе."""
    if not message.from_user:
        return
    p = get_player(message.from_user)
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{message.from_user.id}"
    await message.answer(
        "🎁 <b>ПРИГЛАСИ ДРУГА В VANILLA BRAWL</b>\\n\\n"
        f"Твоя персональная ссылка:\\n<code>{link}</code>\\n\\n"
        "Когда новый игрок впервые запустит бота по этой ссылке, "
        "он получит 300 монет и 5 гемов, а ты — 500 монет и 10 гемов.\\n\\n"
        f"👥 Уже приглашено: <b>{p.get('referral_count', 0)}</b>"
    )
