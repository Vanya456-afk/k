# Обработчики Vanilla Brawl: main.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


@dp.message(CommandStart())
async def start(message: Message):
    if not message.from_user:
        return
    get_player(message.from_user)
    await show_main_menu(message.chat.id, message.from_user)


@dp.message()
async def other_messages(message: Message):
    # В группах не перехватываем обычную переписку участников.
    if message.chat.type != "private":
        return
    try:
        await message.answer("Используй кнопки меню. Для начала напиши /start.")
    except TelegramBadRequest as error:
        # Например, Telegram уже не находит чат для старого/недоступного обновления.
        logger.warning(
            "Не удалось ответить на сообщение: chat_id=%s error=%s",
            message.chat.id,
            error
        )




@dp.callback_query(F.data == "help")
async def help_screen(callback: CallbackQuery):
    text = (
        "❓ <b>ПОМОЩЬ — VANILLA BRAWL</b>\\n\\n"
        "Добро пожаловать! Вот как пользоваться ботом:\\n\\n"
        "🎮 <b>Игра</b> — нажми «Играть», выбери режим и сражайся. "
        "За бои можно получать кубки, монеты и прогресс Vanilla Pass.\\n\\n"
        "🥊 <b>Бойцы</b> — смотри свою коллекцию, выбирай бойца и проверяй его уровень и мастерство. "
        "Улучшения повышают характеристики.\\n\\n"
        "👤 <b>Профиль</b> — здесь отображаются твоя статистика, титул и Vanilla ID. "
        "Там же можно выбрать доступный титул.\\n\\n"
        "🛒 <b>Магазин</b> — покупай ящики, Старр-дропы, скины и спецпредложения за игровую валюту. "
        "В разделе «Акции дня» появляются ежедневные предложения, а «Ежедневные награды» позволяют забрать подарок.\\n\\n"
        "🎁 <b>Ящики</b> — открывай ящики и получай награды.\\n\\n"
        "🎟 <b>Vanilla Pass</b> — выполняй задания, зарабатывай XP и забирай награды сезона.\\n\\n"
        "🌟 <b>Путь к славе</b> — получай награды за достижение порогов кубков.\\n\\n"
        "🏆 <b>Списки лидеров</b> — сравнивай свои результаты с другими игроками.\\n\\n"
        "🎯 <b>Достижения</b> — выполняй игровые цели и забирай награды.\\n\\n"
        "🎟 <b>Промокоды</b> — активируй действующие промокоды.\\n\\n"
        "💡 <b>Совет:</b> используй кнопки под сообщениями для перехода между разделами. "
        "В группах игровые меню принадлежат тому, кто их открыл.\\n\\n"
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
        mode_keyboard(), "menu"
    )
    await callback.answer()


# ------------------------- ПРОФИЛЬ -------------------------
