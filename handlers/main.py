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
