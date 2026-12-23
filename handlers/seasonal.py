# Предновогодний календарь и новости Vanilla Brawl.
from core import *
from datetime import datetime
from zoneinfo import ZoneInfo
import re

KYIV = ZoneInfo("Europe/Kyiv")
CALENDAR_START = date(2026, 12, 24)
CALENDAR_END = date(2026, 12, 30)

WINTER_CALENDAR = {
    24: ("750 монет", "coins", 750),
    25: ("25 гемов", "gems", 25),
    26: ("3 Мегаящика", "mega_box", 3),
    27: ("600 очков силы", "power_points", 600),
    28: ("1 Омегаящик", "omega_box", 1),
    29: ("Скин «Щелкунчик Драко»", "nutcracker_draco", 1),
    30: ("50 гемов + 2 Омегаящика", "final_bundle", 1),
}


def winter_calendar_keyboard(player, today):
    claimed = player.setdefault("winter_calendar_claimed", [])
    rows = []
    for day, (label, _, _) in WINTER_CALENDAR.items():
        if day in claimed:
            state = "✅"
        elif today.year == 2026 and today.month == 12 and today.day == day:
            state = "🎁"
        elif today < date(2026, 12, day):
            state = "🔒"
        else:
            state = "⌛"
        rows.append([InlineKeyboardButton(
            text=f"{state} {day} декабря — {label}",
            callback_data=f"winter_calendar:claim:{day}"
        )])
    rows.append([InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")])
    return kb(rows)


@dp.callback_query(F.data == "winter_calendar")
async def winter_calendar_screen(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = datetime.now(KYIV).date()
    lines = [
        "🎄 <b>ПРЕДНОВОГОДНИЙ КАЛЕНДАРЬ</b>",
        "",
        "Последняя неделя подарков: с 24 по 30 декабря.",
        "Каждый подарок можно забрать только в соответствующий день.",
        "",
    ]
    for day, (label, _, _) in WINTER_CALENDAR.items():
        mark = "✅" if day in p.setdefault("winter_calendar_claimed", []) else "🎁"
        lines.append(f"{mark} <b>{day} декабря:</b> {label}")
    if today < CALENDAR_START:
        lines.extend(["", "Первый подарок откроется 24 декабря!"])
    elif today > CALENDAR_END:
        lines.extend(["", "Календарь завершён. Спасибо за участие!"])
    await replace_screen(callback.message, "\n".join(lines), winter_calendar_keyboard(p, today), "shop")
    await callback.answer()


@dp.callback_query(F.data.startswith("winter_calendar:claim:"))
async def winter_calendar_claim(callback: CallbackQuery):
    p = get_player(callback.from_user)
    today = datetime.now(KYIV).date()
    try:
        day = int(callback.data.rsplit(":", 1)[1])
    except ValueError:
        await callback.answer("Неверный день.", show_alert=True)
        return
    if day not in WINTER_CALENDAR:
        await callback.answer("Такого дня нет в календаре.", show_alert=True)
        return
    if today != date(2026, 12, day):
        await callback.answer("Этот подарок доступен только в указанный день.", show_alert=True)
        return
    claimed = p.setdefault("winter_calendar_claimed", [])
    if day in claimed:
        await callback.answer("Подарок за этот день уже получен.", show_alert=True)
        return

    label, kind, amount = WINTER_CALENDAR[day]
    if kind == "nutcracker_draco":
        p.setdefault("shop_skins", [])
        if kind not in p["shop_skins"]:
            p["shop_skins"].append(kind)
        p.setdefault("equipped_skins", {})["draco"] = kind
    elif kind == "final_bundle":
        p["gems"] = p.get("gems", 0) + 50
        p["omega_boxes"] = p.get("omega_boxes", 0) + 2
    else:
        pass_give(p, kind, amount)
    claimed.append(day)
    await save_player(callback.from_user.id)
    await replace_screen(
        callback.message,
        f"🎉 <b>ПОДАРОК ЗА {day} ДЕКАБРЯ ПОЛУЧЕН!</b>\n\n🎁 {label}",
        winter_calendar_keyboard(p, today),
        "shop"
    )
    await callback.answer("Подарок получен!")


@dp.channel_post()
async def capture_vanilla_news(message: Message):
    channel = (message.chat.username or "").lower()
    if channel != "drowk1opilko":
        return
    body = message.text or message.caption or ""
    if "#vanillabrawl" not in body.lower():
        return
    if db_pool is None:
        logger.warning("Vanilla news not stored: DATABASE_URL is not configured.")
        return
    cleaned = re.sub(r"#vanillabrawl\\b", "", body, flags=re.IGNORECASE).strip()
    async with db_pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO vanilla_news (message_id, published_at, text) VALUES ($1, $2, $3) "
            "ON CONFLICT (message_id) DO UPDATE SET published_at = EXCLUDED.published_at, text = EXCLUDED.text",
            message.message_id, message.date, cleaned or "Новость Vanilla Brawl"
        )


@dp.callback_query(F.data == "vanilla_news")
async def vanilla_news_screen(callback: CallbackQuery):
    if db_pool is None:
        body = "Лента новостей временно недоступна: не подключено хранилище."
    else:
        async with db_pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT published_at, text FROM vanilla_news ORDER BY published_at DESC LIMIT 10"
            )
        if not rows:
            body = (
                "Пока нет новостей с хэштегом #vanillabrawl.\n\n"
                "Публикуй посты в @drowk1opilko с этим хэштегом — они появятся здесь."
            )
        else:
            parts = ["📰 <b>НОВОСТИ VANILLA BRAWL</b>", ""]
            for row in rows:
                published = row["published_at"].astimezone(KYIV).strftime("%d.%m.%Y")
                parts.extend([f"📅 <b>{published}</b>", html.escape(row["text"][:650]), ""])
            body = "\n".join(parts)
    await replace_screen(
        callback.message,
        body,
        kb([[InlineKeyboardButton(text="🔄 Обновить", callback_data="vanilla_news")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")]]),
        "menu"
    )
    await callback.answer()
