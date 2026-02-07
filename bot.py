import asyncio
import logging
import os
from typing import Dict

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Message
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application


def _get_env_str(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None or not value.strip():
        raise RuntimeError(f"{name} is required")
    return value


BOT_TOKEN = _get_env_str("BOT_TOKEN")
WEBHOOK_URL = _get_env_str("WEBHOOK_URL")
WEBHOOK_PATH = os.environ.get("WEBHOOK_PATH", "/webhook")
WEBHOOK_HOST = os.environ.get("WEBHOOK_HOST", "127.0.0.1")
WEBHOOK_PORT = int(os.environ.get("WEBHOOK_PORT", "8080"))
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "change_me")

WEBHOOK_URL = WEBHOOK_URL.rstrip("/")
if not WEBHOOK_PATH.startswith("/"):
    WEBHOOK_PATH = f"/{WEBHOOK_PATH}"
WEBHOOK_FULL_URL = f"{WEBHOOK_URL}{WEBHOOK_PATH}"

router = Router()
location_tasks: Dict[int, asyncio.Task] = {}


async def print_location_loop(chat_id: int, latitude: float, longitude: float) -> None:
    while True:
        print(f"chat={chat_id} lat={latitude} lon={longitude}")
        await asyncio.sleep(1)


@router.message(F.location)
async def handle_location(message: Message) -> None:
    chat_id = message.chat.id
    location = message.location
    existing = location_tasks.pop(chat_id, None)
    if existing:
        existing.cancel()
        try:
            await existing
        except asyncio.CancelledError:
            pass
    if not location:
        return
    task = asyncio.create_task(
        print_location_loop(chat_id, location.latitude, location.longitude)
    )
    location_tasks[chat_id] = task

    await message.answer(
        "Location received. Printing coordinates once a second on the server console."
    )


@router.edited_message(F.location)
async def handle_location_update(message: Message) -> None:
    await handle_location(message)


async def on_startup(bot: Bot) -> None:
    await bot.set_webhook(
        url=WEBHOOK_FULL_URL,
        secret_token=WEBHOOK_SECRET,
        drop_pending_updates=True,
    )


async def on_shutdown(bot: Bot) -> None:
    await bot.delete_webhook(drop_pending_updates=True)
    tasks = list(location_tasks.values())
    for task in tasks:
        task.cancel()
    for task in tasks:
        try:
            await task
        except asyncio.CancelledError:
            pass


def main() -> None:
    logging.basicConfig(level=logging.INFO)

    dp = Dispatcher()
    dp.include_router(router)
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    app = web.Application()

    webhook_requests_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=WEBHOOK_SECRET,
    )
    webhook_requests_handler.register(app, path=WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)

    web.run_app(app, host=WEBHOOK_HOST, port=WEBHOOK_PORT)


if __name__ == "__main__":
    main()
