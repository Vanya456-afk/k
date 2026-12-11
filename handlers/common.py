# Обработчики Vanilla Brawl: common.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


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
