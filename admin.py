import os
import sqlite3
from aiogram import F, Router
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

# Читаем ADMIN_ID из переменных окружения
ADMIN_ID = int(os.getenv("ADMIN_ID", "7844240869"))

admin_router = Router()

# Пресеты турниров, которые запускает админ
ADMIN_TOURNAMENTS = {
    "brawl_cup": {
        "title": "🏆 Бравл Кап",
        "fee": 500,
        "prize": 3000,
        "fans": 200,
        "desc": "Быстрый динамичный турнир! Успейте подать заявку!"
    },
    "world_finals": {
        "title": "🌍 МИРОВЫЕ ФИНАЛЫ",
        "fee": 5000,
        "prize": 35000,
        "fans": 2500,
        "desc": "Главный турнир года! На кону звание сильнейшей команды мира и огромный призовой фонд!"
    }
}

def get_admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚡ Запустить Бравл Кап", callback_data="start_t:brawl_cup")],
        [InlineKeyboardButton(text="🌍 Запустить Мировые Финалы", callback_data="start_t:world_finals")]
    ])

@admin_router.message(F.text == "/admin")
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ У вас нет прав администратора.")
        return
    
    await message.answer(
        "🛠 **Панель Организатора Турниров**\n\nВыбери турнир для запуска:",
        reply_markup=get_admin_kb(),
        parse_mode="Markdown"
    )

@admin_router.callback_query(F.data.startswith("start_t:"))
async def launch_tournament_event(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return

    t_key = call.data.split(":")[1]
    t_info = ADMIN_TOURNAMENTS[t_key]

    conn = sqlite3.connect('esports_tycoon.db')
    cursor = conn.cursor()

    # Получаем список всех пользователей для анонса
    cursor.execute('SELECT user_id FROM teams')
    users = cursor.fetchall()
    conn.close()

    announcement = (
        f"🚨 **ОБЪЯВЛЕН ТУРНИР: {t_info['title']}!** 🚨\n\n"
        f"📝 {t_info['desc']}\n\n"
        f"💰 **Взнос за участие:** `${t_info['fee']:,}`\n"
        f"🏆 **Главный приз:** `${t_info['prize']:,}`\n"
        f"📣 **Прирост фанатов:** `+{t_info['fans']:,}`\n\n"
        f"Заходите в раздел **«🏆 Турниры»** прямо сейчас, чтобы зарегистрировать команду!"
    )

    count = 0
    for u in users:
        try:
            await call.bot.send_message(chat_id=u[0], text=announcement, parse_mode="Markdown")
            count += 1
        except Exception:
            pass  # Если игрок заблокировал бота

    await call.message.edit_text(
        f"✅ **Турнир {t_info['title']} успешно запущен!**\nАнонс отправлен в {count} команд(ы)."
    )
