# Обработчики Vanilla Brawl: vanilla_pass.
# Общие объекты и функции импортируются из bot.py после их объявления.
from core import *


@dp.callback_query(F.data == "vpass")
async def vpass_open(callback: CallbackQuery):
    p = get_player(callback.from_user)
    xp = p.get("pass_xp", 0)
    level = pass_level(p)
    text = (
        "🎟 <b>VANILLA PASS</b>\n🎄 Сезон 1 — «Рождественский праздник»\n\n"
        f"⭐ Опыт: <b>{xp} XP</b>\n🏅 Уровень: <b>{level}/50</b>\n"
        f"🎲 Бонусные уровни: <b>{pass_bonus_level(p)}</b>\n"
        f"💎 Vanilla Plus: {'активен' if p.get('pass_plus') else 'не куплен'}\n\n"
        "Опыт начисляется только за выполнение квестов, а не за сами бои.\n"
        f"До следующего уровня: {PASS_LEVEL_XP - xp % PASS_LEVEL_XP} XP."
    )
    await replace_screen(callback.message, text, pass_keyboard(p), "vanilla_pass")
    await callback.answer()


@dp.callback_query(F.data == "vpass:quests")
async def vpass_quests(callback: CallbackQuery):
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
        "50 уровень: бесплатная дорожка — Осьминог Фэнг или альтернативная награда; Plus — эксклюзивный скин «Корсар Кольт».",
        "После 50 уровня доступны бонусные уровни."
    ])
    text = "\n".join(track_lines)
    await replace_screen(callback.message, text, pass_rewards_keyboard(p), None)
    await callback.answer()


@dp.callback_query(F.data == "vpass:buy")
async def vpass_buy(callback: CallbackQuery):
    if callback.message.chat.type != "private":
        await callback.answer("Оплата Vanilla Plus доступна только в личном чате с ботом.", show_alert=True)
        return
    p = get_player(callback.from_user)
    if p.get("pass_plus"):
        await callback.answer("Vanilla Plus уже активен.", show_alert=True)
        return
    try:
        await bot.send_invoice(
            chat_id=callback.from_user.id,
            title="Vanilla Plus — сезон 1",
            description="Платная дорожка Vanilla Pass и доступ к наградам Vanilla Plus.",
            payload=f"vanilla_plus:{callback.from_user.id}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="Vanilla Plus", amount=PASS_PRICE_STARS)],
        )
        await callback.answer("Счёт на 50 Stars отправлен в личные сообщения.")
    except Exception:
        logger.exception("Не удалось создать счёт Vanilla Plus для %s", callback.from_user.id)
        await callback.answer("Не удалось создать счёт. Попробуй позже.", show_alert=True)


@dp.pre_checkout_query()
async def vpass_precheckout(query: PreCheckoutQuery):
    p = players.get(query.from_user.id, {})
    if p.get("pass_plus"):
        await query.answer(ok=False, error_message="Vanilla Plus уже активен на твоём аккаунте.")
        return
    if (query.invoice_payload != f"vanilla_plus:{query.from_user.id}"
            or query.currency != "XTR" or query.total_amount != PASS_PRICE_STARS):
        await query.answer(ok=False, error_message="Счёт не прошёл проверку. Не оплачивай его.")
        return
    await query.answer(ok=True)


@dp.message(F.successful_payment)
async def vpass_payment(message: Message):
    payment = message.successful_payment
    expected_payload = f"vanilla_plus:{message.from_user.id}"
    if (message.chat.type != "private"
            or payment.invoice_payload != expected_payload
            or payment.currency != "XTR"
            or payment.total_amount != PASS_PRICE_STARS):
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
    p = get_player(callback.from_user)
    if pass_level(p) < 25 or "25free" in p["pass_rewards"]:
        await callback.answer("Награда недоступна или уже получена.", show_alert=True); return
    p["omega_boxes"] = p.get("omega_boxes", 0) + 1
    p["pass_rewards"].append("25free")
    await replace_screen(callback.message, "🎁 Ты получил Омегаящик!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


@dp.callback_query(F.data == "vpass:claim25plus")
async def vpass_claim25plus(callback: CallbackQuery):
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
    p = get_player(callback.from_user)
    if pass_level(p) < 50 or "50free" in p["pass_rewards"]:
        await callback.answer("Награда недоступна или уже получена.", show_alert=True); return
    if "fang" not in p["owned"]:
        p["owned"].append("fang"); p["levels"].setdefault("fang", 1)
        reward = "Осьминог Фэнг"
    elif "witch_shelly" not in p.get("pass_skins", []):
        p.setdefault("pass_skins", []).append("witch_shelly")
        reward = "эксклюзивный скин «Колдунья Шелли»"
    else:
        legendary = [k for k, b in BRAWLERS.items() if b.get("rarity") == "Легендарный" and k not in p["owned"]]
        if legendary:
            key = legendary[0]; p["owned"].append(key); p["levels"].setdefault(key, 1)
            reward = BRAWLERS[key]["name"]
        else:
            p["coins"] += 5000
            reward = "5000 монет"
    p["pass_rewards"].append("50free")
    await replace_screen(callback.message, f"🏆 Получена награда 50 уровня: {reward}!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


@dp.callback_query(F.data == "vpass:claim50plus")
async def vpass_claim50plus(callback: CallbackQuery):
    p = get_player(callback.from_user)
    if pass_level(p) < 50 or not p.get("pass_plus") or "50plus" in p["pass_rewards"]:
        await callback.answer("Награда недоступна.", show_alert=True); return
    p.setdefault("pass_skins", []).append("corsair_colt")
    p["pass_rewards"].append("50plus")
    await replace_screen(callback.message, "🏴‍☠️ Получен эксклюзивный скин «Корсар Кольт»!", pass_rewards_keyboard(p), None)
    await callback.answer("Получено!")


@dp.callback_query(F.data == "vpass:bonus")
async def vpass_bonus(callback: CallbackQuery):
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
