# Обработчики Vanilla Brawl: vanilla_pass.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


@dp.callback_query(F.data == "vpass")
async def vpass_open(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await replace_screen(
            callback.message,
            "🎟 <b>VANILLA PASS</b>\n\n"
            "Новый сезон Vanilla Pass начнётся <b>19 декабря 2026 года</b>.\n"
            "А пока уже доступна «Битва Ангелов и Демонов»!",
            kb([
                [InlineKeyboardButton(text="😇😈 Открыть событие", callback_data="events")],
                [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu")]
            ]),
            "vanilla_pass"
        )
        await callback.answer("Vanilla Pass начнётся 19 декабря.")
        return
    p = get_player(callback.from_user)
    xp = p.get("pass_xp", 0)
    level = pass_level(p)
    text = (
        "🎟 <b>VANILLA PASS</b>\n😇😈 Сезон 2 — «Битва Ангелов и Демонов»\n\n"
        f"⭐ Опыт: <b>{xp} XP</b>\n🏅 Уровень: <b>{level}/70</b>\n"
        f"🎲 Бонусные уровни: <b>{pass_bonus_level(p)}</b>\n"
        f"💎 Vanilla Plus: {'активен' if p.get('pass_plus') else 'не куплен'}\n\n"
        "Опыт начисляется только за выполнение квестов, а не за сами бои.\n"
        f"До следующего уровня: {PASS_LEVEL_XP - xp % PASS_LEVEL_XP} XP."
    )
    await replace_screen(callback.message, text, pass_keyboard(p), "vanilla_pass")
    await callback.answer()


@dp.callback_query(F.data == "vpass:quests")
async def vpass_quests(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    d, s = p["pass_daily"], p["pass_season"]
    done = p["pass_done"]
    text = (
        "📋 <b>КВЕСТЫ VANILLA PASS</b>\n\n"
        f"Ежедневные:\n• Сыграть 3 боя — {min(d['battles'], 3)}/3 {'✅' if 'daily:battles' in done else ''}\n"
        f"• Победить 2 раза — {min(d['wins'], 2)}/2 {'✅' if 'daily:wins' in done else ''}\n\n"
        f"Сезонные:\n• Одержать 20 побед — {min(s['wins'], 20)}/20 {'✅' if 'season:wins' in done else ''}\n"
        f"• Открыть 5 ящиков — {min(s['boxes'], 5)}/5 {'✅' if 'season:boxes' in done else ''}\n\n"
        f"Твой опыт: <b>{p['pass_xp']} XP</b>\nXP начисляется автоматически после выполнения задания."
    )
    await replace_screen(callback.message, text, back_keyboard("vpass"), None)
    await callback.answer()


@dp.callback_query(F.data == "vpass:rewards")
async def vpass_rewards(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    track_lines = ["🎁 <b>НАГРАДЫ VANILLA PASS</b>", "", "Бесплатная дорожка и награды Vanilla Plus:"]
    for milestone, tracks in PASS_TRACK_REWARDS.items():
        free_label = tracks["free"][2]
        plus_label = tracks["plus"][2]
        status = "✅" if pass_level(p) >= milestone else "🔒"
        track_lines.append(f"{status} Уровень {milestone}: 🎁 {free_label} · ⭐ {plus_label}")
    track_lines.extend([
        "",
        "25 уровень: бесплатная дорожка — Омегаящик; Plus — Кольт.",
        "50 уровень: бесплатная дорожка — Ларри и Лори; Plus — эксклюзивный скин «Корсар Кольт».",
        "70 уровень: три расцветки скина «Ангелы Ларри и Лори». После 70 уровня доступны бонусные уровни."
    ])
    text = "\n".join(track_lines)
    await replace_screen(callback.message, text, pass_rewards_keyboard(p), None)
    await callback.answer()


@dp.callback_query(F.data == "vpass:buy")
async def vpass_buy(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    if callback.message.chat.type != "private":
        await callback.answer("Оплата Vanilla Plus доступна только в личном чате с ботом.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if p.get("pass_plus"):
        await callback.answer("Vanilla Plus уже активен.", show_alert=True)
        return
    price = 25 if vip_active(p) else PASS_PRICE_STARS
    try:
        await bot.send_invoice(
            chat_id=callback.from_user.id,
            title="Vanilla Plus — сезон 1",
            description="Платная дорожка Vanilla Pass и доступ к наградам Vanilla Plus.",
            payload=f"vanilla_plus:{callback.from_user.id}:{price}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="Vanilla Plus", amount=price)],
        )
        await callback.answer(f"Счёт на {price} Stars отправлен в личные сообщения.")
    except Exception:
        logger.exception("Не удалось создать счёт Vanilla Plus для %s", callback.from_user.id)
        await callback.answer("Не удалось создать счёт. Попробуй позже.", show_alert=True)


@dp.pre_checkout_query()
async def vpass_precheckout(query: PreCheckoutQuery):
    payload = query.invoice_payload.split(":")
    if payload and payload[0] == "vanilla_vip":
        valid = (
            len(payload) == 4 and payload[1] == str(query.from_user.id)
            and payload[2].isdigit() and payload[3].isdigit()
            and query.currency == "XTR" and int(payload[3]) == query.total_amount
            and int(payload[2]) in (30, 90, 180, 365)
            and int(payload[3]) == {30: 25, 90: 75, 180: 125, 365: 175}[int(payload[2])]
        )
        await query.answer(ok=valid, error_message=None if valid else "Счёт Vanilla VIP не прошёл проверку.")
        return
    p = players.get(query.from_user.id, {})
    if p.get("pass_plus"):
        await query.answer(ok=False, error_message="Vanilla Plus уже активен на твоём аккаунте.")
        return
    try:
        invoice_price = int(payload[2]) if len(payload) == 3 else -1
    except ValueError:
        invoice_price = -1
    discount_valid = invoice_price == 25 and vip_active(p)
    regular_valid = invoice_price == PASS_PRICE_STARS
    if (len(payload) != 3 or payload[0] != "vanilla_plus"
            or payload[1] != str(query.from_user.id) or not (discount_valid or regular_valid)
            or query.currency != "XTR" or query.total_amount != invoice_price):
        await query.answer(ok=False, error_message="Счёт не прошёл проверку. Не оплачивай его.")
        return
    await query.answer(ok=True)


@dp.message(F.successful_payment)
async def vpass_payment(message: Message):
    payment = message.successful_payment
    if message.chat.type != "private":
        await message.answer("⚠️ Покупки доступны только в личном чате с ботом.")
        return
    payload = payment.invoice_payload.split(":")
    if payload and payload[0] == "vanilla_vip":
        valid = (
            len(payload) == 4 and payload[1] == str(message.from_user.id)
            and payload[2].isdigit() and payload[3].isdigit()
            and payment.currency == "XTR" and int(payload[3]) == payment.total_amount
            and int(payload[2]) in (30, 90, 180, 365)
            and int(payload[3]) == {30: 25, 90: 75, 180: 125, 365: 175}[int(payload[2])]
        )
        if not valid:
            await message.answer("⚠️ Платёж VIP получен, но не прошёл проверку. Напиши администратору.")
            return
        p = get_player(message.from_user)
        charge_id = payment.telegram_payment_charge_id
        processed = p.setdefault("vip_payment_charge_ids", [])
        if charge_id in processed:
            await message.answer("✅ Этот VIP-платёж уже обработан.")
            return
        days = int(payload[2])
        current_expiry = date.today()
        if vip_active(p):
            try:
                current_expiry = max(current_expiry, date.fromisoformat(p["vanilla_vip_until"]))
            except (KeyError, ValueError):
                pass
        expiry = current_expiry + timedelta(days=days)
        processed.append(charge_id)
        p["vanilla_vip_until"] = expiry.isoformat()
        p["vanilla_vip"] = True
        if "Участник Вип" not in p.setdefault("titles", ["Новичок"]):
            p["titles"].append("Участник Вип")
        p["title"] = "Участник Вип"
        if "kit" not in p.setdefault("owned", []):
            p["owned"].append("kit")
        p.setdefault("levels", {}).setdefault("kit", 1)
        p.setdefault("skins", {}).setdefault("kit", ["classic"])
        if "hacker" not in p["skins"]["kit"]:
            p["skins"]["kit"].append("hacker")
        p.setdefault("equipped_skins", {})["kit"] = "hacker"
        await save_player(message.from_user.id)
        await message.answer(
            "🎉 <b>VANILLA VIP АКТИВИРОВАН!</b>\n\n"
            f"Срок: {days} дней\nДействует до: <b>{expiry.isoformat()}</b>\n"
            "🏷 Титул «Участник Вип»\n🐱 Кит и скин «Взломщик Кит» открыты!\n"
            "🏆 Х2 кубки · 🎟 Х2 опыта Vanilla Pass · 💎 100 гемов каждую неделю."
        )
        return

    expected_prefix = f"vanilla_plus:{message.from_user.id}:"
    payload_ok = payment.invoice_payload.startswith(expected_prefix)
    try:
        charged_price = int(payment.invoice_payload.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        charged_price = -1
    p = get_player(message.from_user)
    if (not payload_ok or charged_price not in (25, PASS_PRICE_STARS)
            or charged_price != payment.total_amount or payment.currency != "XTR"):
        logger.error(
            "Vanilla Plus payment validation failed: user=%s payload=%s currency=%s amount=%s",
            message.from_user.id, payment.invoice_payload, payment.currency, payment.total_amount
        )
        await message.answer("⚠️ Платёж получен, но не прошёл проверку. Напиши администратору; не оплачивай повторно.")
        return

    p = get_player(message.from_user)
    charge_id = payment.telegram_payment_charge_id
    processed = p.setdefault("pass_payment_charge_ids", [])
    if charge_id in processed:
        await message.answer("✅ Этот платёж уже обработан. Vanilla Plus остаётся активен.")
        return

    if p.get("pass_plus"):
        # Защита от повторной оплаты по двум разным счетам.
        try:
            await bot.refund_star_payment(
                user_id=message.from_user.id,
                telegram_payment_charge_id=charge_id
            )
            await message.answer("⚠️ Vanilla Plus уже был активен. Повторный платёж автоматически возвращён.")
        except Exception:
            logger.exception("Не удалось вернуть повторный платёж Stars пользователю %s", message.from_user.id)
            await message.answer("⚠️ Vanilla Plus уже активен, но автоматический возврат не удался. Напиши администратору.")
        return

    processed.append(charge_id)
    p["pass_plus"] = True
    await save_player(message.from_user.id)
    await message.answer(
        "🎉 <b>ОПЛАТА УСПЕШНА!</b>\n\n"
        "⭐ Vanilla Plus активирован навсегда для этого сезона!\n"
        "Теперь тебе доступны награды платной дорожки Vanilla Pass."
    )


@dp.callback_query(F.data.startswith("vpass:claim:"))
async def vpass_claim_track_reward(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    parts = callback.data.split(":")
    if len(parts) != 4:
        await callback.answer("Неверная награда.", show_alert=True)
        return
    try:
        milestone = int(parts[2])
    except ValueError:
        await callback.answer("Неверный уровень.", show_alert=True)
        return
    track = parts[3]
    reward = PASS_TRACK_REWARDS.get(milestone, {}).get(track)
    if reward is None or track not in ("free", "plus"):
        await callback.answer("Награда не найдена.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if pass_level(p) < milestone:
        await callback.answer(f"Сначала достигни {milestone}-го уровня.", show_alert=True)
        return
    if track == "plus" and not p.get("pass_plus"):
        await callback.answer("Эта награда доступна только с Vanilla Plus.", show_alert=True)
        return
    claim_id = f"{milestone}:{track}"
    claimed = p.setdefault("pass_track_claimed", [])
    if claim_id in claimed:
        await callback.answer("Эта награда уже получена.", show_alert=True)
        return
    kind, amount, label = reward
    pass_give(p, kind, amount)
    claimed.append(claim_id)
    await replace_screen(
        callback.message,
        f"🎉 <b>НАГРАДА ПОЛУЧЕНА!</b>\n\nУровень: <b>{milestone}</b>\nНаграда: <b>{label}</b>",
        pass_rewards_keyboard(p), None
    )
    await callback.answer("Награда получена!")


@dp.callback_query(F.data == "vpass:claim25free")
async def vpass_claim25free(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if pass_level(p) < 25 or "25free" in p["pass_rewards"]:
        await callback.answer("Награда недоступна или уже получена.", show_alert=True); return
    p["omega_boxes"] = p.get("omega_boxes", 0) + 1
    p["pass_rewards"].append("25free")
    await replace_screen(callback.message, "🎁 Ты получил Омегаящик!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


@dp.callback_query(F.data == "vpass:claim25plus")
async def vpass_claim25plus(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if pass_level(p) < 25 or not p.get("pass_plus") or "25plus" in p["pass_rewards"]:
        await callback.answer("Награда недоступна.", show_alert=True); return
    if "colt" not in p["owned"]:
        p["owned"].append("colt")
        p["levels"]["colt"] = 1
    p["pass_rewards"].append("25plus")
    await replace_screen(callback.message, "🥊 Кольт добавлен в коллекцию!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


@dp.callback_query(F.data == "vpass:claim50free")
async def vpass_claim50free(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if pass_level(p) < 50 or "50free" in p["pass_rewards"]:
        await callback.answer("Награда недоступна или уже получена.", show_alert=True); return
    if "larry_lawrie" not in p["owned"]:
        p["owned"].append("larry_lawrie")
        p.setdefault("levels", {}).setdefault("larry_lawrie", 1)
        reward = "Ларри и Лори"
    else:
        p["coins"] += 1500
        reward = "1500 монет (Ларри и Лори уже открыты)"
    p["pass_rewards"].append("50free")
    await replace_screen(callback.message, f"🏆 Получена награда 50 уровня: {reward}!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


@dp.callback_query(F.data == "vpass:claim50plus")
async def vpass_claim50plus(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if pass_level(p) < 50 or not p.get("pass_plus") or "50plus" in p["pass_rewards"]:
        await callback.answer("Награда недоступна.", show_alert=True); return
    p.setdefault("pass_skins", []).append("corsair_colt")
    p["pass_rewards"].append("50plus")
    await replace_screen(callback.message, "🏴‍☠️ Получен эксклюзивный скин «Корсар Кольт»!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


@dp.callback_query(F.data == "vpass:claim70")
async def vpass_claim70(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if pass_level(p) < 70:
        await callback.answer("Сначала достигни 70-го уровня.", show_alert=True)
        return
    if "70angels" in p.setdefault("pass_rewards", []):
        await callback.answer("Награда уже получена.", show_alert=True)
        return
    skins = p.setdefault("shop_skins", [])
    for skin_id in ("angels_larry_lawrie", "radiant_angels_larry_lawrie", "dark_angels_larry_lawrie"):
        if skin_id not in skins:
            skins.append(skin_id)
    p.setdefault("equipped_skins", {})["larry_lawrie"] = "angels_larry_lawrie"
    p["pass_rewards"].append("70angels")
    await save_player(callback.from_user.id)
    await replace_screen(
        callback.message,
        "😇 <b>АНГЕЛЬСКАЯ НАГРАДА ПОЛУЧЕНА!</b>\n\n"
        "Ларри и Лори получили три облика:\n"
        "• Ангелы Ларри и Лори\n"
        "• Сияющие Ангелы Ларри и Лори\n"
        "• Тёмные Ангелы Ларри и Лори",
        pass_rewards_keyboard(p), None
    )
    await callback.answer("Все три расцветки получены!")


@dp.callback_query(F.data == "vpass:bonus")
async def vpass_bonus(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    number = len(p.get("pass_bonus_claimed", [])) + 1
    if pass_bonus_level(p) < number:
        await callback.answer("Сначала заработай опыт для бонусного уровня.", show_alert=True); return
    rarity = random.choices(["обычная", "необычная", "редкая"], weights=[50, 35, 15])[0]
    reward = random.choice(BONUS_REWARDS[rarity])
    p["pass_bonus_pending"] = {"number": number, "rarity": rarity, "reward": reward}
    name_a, _, _, name_b, _, _, price = reward
    label_b = f"🎁 {name_b} — бесплатно с Plus" if p.get("pass_plus") else f"💎 {name_b} — {price} гемов"
    rows = [
        [InlineKeyboardButton(text=f"🎁 {name_a}", callback_data="vpass:bonus:free")],
        [InlineKeyboardButton(text=label_b, callback_data="vpass:bonus:paid")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="vpass:rewards")],
    ]
    await replace_screen(callback.message, f"🎲 <b>БОНУСНЫЙ УРОВЕНЬ {number}</b>\nРедкость: <b>{rarity}</b>\n\nВыбери только одну награду:", kb(rows), None)
    await callback.answer()


@dp.callback_query(F.data.in_({"vpass:bonus:free", "vpass:bonus:paid"}))
async def vpass_bonus_choose(callback: CallbackQuery):
    if date.today() < date(2026, 12, 19):
        await callback.answer("Новый Vanilla Pass начнётся 19 декабря.", show_alert=True)
        return
    p = get_player(callback.from_user)
    pending = p.get("pass_bonus_pending")
    if not pending:
        await callback.answer("Открой бонусный уровень заново.", show_alert=True); return
    name_a, item_a, amount_a, name_b, item_b, amount_b, price = pending["reward"]
    paid = callback.data.endswith(":paid")
    if paid and not p.get("pass_plus"):
        if p["gems"] < price:
            await callback.answer(f"Не хватает {price} гемов.", show_alert=True); return
        p["gems"] -= price
    if paid and item_b == "epic_brawler":
        available = [k for k, b in BRAWLERS.items() if b.get("rarity") == "Эпический" and k not in p["owned"]]
        if available:
            key = available[0]; p["owned"].append(key); p["levels"].setdefault(key, 1)
            result = BRAWLERS[key]["name"]
        else:
            p["coins"] += 1000; result = "1000 монет (эпические бойцы уже открыты)"
    elif paid:
        pass_give(p, item_b, amount_b); result = name_b
    else:
        pass_give(p, item_a, amount_a); result = name_a
    p.setdefault("pass_bonus_claimed", []).append(pending["number"])
    p.pop("pass_bonus_pending", None)
    await replace_screen(callback.message, f"🎉 Получена награда: {result}!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


# ---------------------- НЕИЗВЕСТНЫЕ КНОПКИ -------------------
