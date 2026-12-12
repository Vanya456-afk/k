# Обработчики Vanilla Brawl: common.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


@dp.message()
async def other_messages(message: Message):
    # Подключён после features.py, поэтому не перехватывает ввод промокодов.
    if message.chat.type != "private":
        return
    try:
        await message.answer("Используй кнопки меню. Для начала напиши /start.")
    except TelegramBadRequest as error:
        logger.warning(
            "Не удалось ответить на сообщение: chat_id=%s error=%s",
            message.chat.id,
            error
        )


@dp.callback_query()
async def unknown_callback(callback: CallbackQuery):
    logger.warning(
        "UNMATCHED BUTTON: user=%s callback_data=%r",
        callback.from_user.id,
        callback.data
    )
    await callback.answer(
        "Эта кнопка пока не подключена. Напиши /start.",
        show_alert=True
    )
