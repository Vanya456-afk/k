from core import *

# Подключаем все игровые обработчики после загрузки общих объектов.
import handlers


@app.get("/")
async def health():
    return {"status": "Vanilla Brawl is running"}


@app.post("/telegram")
async def telegram_webhook(request: Request):
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret, WEBHOOK_SECRET):
        raise HTTPException(status_code=403, detail="Invalid secret")
    data = await request.json()
    try:
        update = Update.model_validate(data, context={"bot": bot})
        await dp.feed_update(bot, update)
    except Exception:
        # Возвращаем Telegram успешный HTTP-ответ, чтобы он не зацикливал
        # повторную доставку одного и того же обновления.
        logger.exception("Ошибка обработки Telegram update")
    return {"ok": True}


@app.on_event("startup")
async def startup():
    webhook_url = f"{BASE_URL.rstrip('/')}/telegram"
    await bot.set_webhook(url=webhook_url, secret_token=WEBHOOK_SECRET)
    logger.info("Vanilla Brawl webhook установлен: %s", webhook_url)


@app.on_event("shutdown")
async def shutdown():
    await bot.delete_webhook()
    await bot.session.close()
    logger.info("Vanilla Brawl остановлен.")
