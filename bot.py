import json
import logging
from datetime import datetime, timezone

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, KeyboardButton, Message, ReplyKeyboardMarkup
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from config import load_settings
from db import session_scope
from geojson import build_route_geojson
from repository import (
    get_active_route,
    get_route_for_user,
    list_route_coordinates,
    list_routes_for_user,
    save_coordinate_if_needed,
    soft_delete_route,
    start_route,
    stop_active_route,
    upsert_user,
)

settings = load_settings()
WEBHOOK_FULL_URL = f"{settings.webhook_url}{settings.webhook_path}"

logger = logging.getLogger(__name__)
router = Router()

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Начать маршрут"), KeyboardButton(text="Остановить маршрут")],
        [KeyboardButton(text="Мои маршруты")],
    ],
    resize_keyboard=True,
)


def _format_dt(value: datetime | None) -> str:
    if value is None:
        return "-"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    value = value.astimezone(timezone.utc)
    return value.strftime("%Y-%m-%d %H:%M:%S UTC")

def _parse_route_id(command: CommandObject | None) -> int | None:
    if command is None or not command.args:
        return None

    first_arg = command.args.strip().split()[0]
    if not first_arg.isdigit():
        return None
    return int(first_arg)

async def _register_user(message: Message) -> int | None:
    if message.from_user is None:
        return None

    with session_scope() as session:
        user = upsert_user(
            session=session,
            telegram_user_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name,
        )
        return user.id

async def _handle_track_start(message: Message) -> None:
    user_id = await _register_user(message)
    if user_id is None:
        return

    try:
        with session_scope() as session:
            route, existing = start_route(session, user_id)
    except Exception:
        logger.exception("track_start_failed user_id=%s", user_id)
        await message.answer("Ошибка при старте маршрута. Попробуй позже.")
        return

    if existing is not None:
        await message.answer(
            f"У тебя уже идёт маршрут: {existing.id}. Останови его через /track_stop",
            reply_markup=MAIN_KEYBOARD,
        )
        return

    if route is None:
        await message.answer("Не удалось создать маршрут. Попробуй ещё раз.")
        return

    logger.info("track_started user_id=%s route_id=%s", user_id, route.id)
    await message.answer(
        "Маршрут начат. Отправь live location в этот чат.",
        reply_markup=MAIN_KEYBOARD,
    )

async def _handle_track_stop(message: Message) -> None:
    user_id = await _register_user(message)
    if user_id is None:
        return

    try:
        with session_scope() as session:
            route = stop_active_route(session, user_id)
    except Exception:
        logger.exception("track_stop_failed user_id=%s", user_id)
        await message.answer("Ошибка при остановке маршрута. Попробуй позже.")
        return

    if route is None:
        await message.answer("У тебя нет активного маршрута.", reply_markup=MAIN_KEYBOARD)
        return

    logger.info("track_stopped user_id=%s route_id=%s", user_id, route.id)
    await message.answer(
        f"Маршрут остановлен. ID: {route.id}",
        reply_markup=MAIN_KEYBOARD,
    )


@router.message(Command("start"))
async def command_start(message: Message) -> None:
    await _register_user(message)
    await message.answer(
        "Я бот для трекинга маршрутов.\n\n"
        "1) Нажми /track_start\n"
        "2) В Telegram: Скрепка -> Геопозиция -> Транслировать геопозицию\n"
        "3) Останови маршрут командой /track_stop\n\n"
        "Команды:\n"
        "/track_start\n"
        "/track_stop\n"
        "/routes\n"
        "/route &lt;id&gt;\n"
        "/route_delete &lt;id&gt;",
        reply_markup=MAIN_KEYBOARD,
    )


@router.message(Command("track_start"))
async def command_track_start(message: Message) -> None:
    await _handle_track_start(message)


@router.message(F.text == "Начать маршрут")
async def button_track_start(message: Message) -> None:
    await _handle_track_start(message)


@router.message(Command("track_stop"))
async def command_track_stop(message: Message) -> None:
    await _handle_track_stop(message)


@router.message(F.text == "Остановить маршрут")
async def button_track_stop(message: Message) -> None:
    await _handle_track_stop(message)


@router.message(Command("routes"))
async def command_routes(message: Message) -> None:
    user_id = await _register_user(message)
    if user_id is None:
        return

    with session_scope() as session:
        routes = list_routes_for_user(session, user_id, settings.routes_list_limit)

    if not routes:
        await message.answer("Маршрутов пока нет.", reply_markup=MAIN_KEYBOARD)
        return

    lines = ["Твои последние маршруты:"]
    for route in routes:
        lines.append(
            (
                f"ID: {route.id} | status: {route.status} | "
                f"started: {_format_dt(route.started_at)} | "
                f"finished: {_format_dt(route.finished_at)} | "
                f"points: {route.points_count}"
            )
        )

    await message.answer("\n".join(lines), reply_markup=MAIN_KEYBOARD)


@router.message(F.text == "Мои маршруты")
async def button_routes(message: Message) -> None:
    await command_routes(message)


@router.message(Command("route"))
async def command_route(message: Message, command: CommandObject) -> None:
    route_id = _parse_route_id(command)
    if route_id is None:
        await message.answer("Используй формат: /route &lt;id&gt;")
        return

    user_id = await _register_user(message)
    if user_id is None:
        return

    with session_scope() as session:
        route = get_route_for_user(session, user_id, route_id)
        points = list_route_coordinates(session, route.id) if route is not None else []

    if route is None:
        await message.answer("Маршрут не найден или у тебя нет доступа.")
        return

    geojson_payload = build_route_geojson(route, points)
    payload_bytes = json.dumps(geojson_payload, ensure_ascii=False, indent=2).encode("utf-8")

    file = BufferedInputFile(payload_bytes, filename=f"route_{route.id}.geojson")
    await message.answer_document(file)

    if len(points) < 2:
        await message.answer("Недостаточно точек для линии (нужно 2+).")


@router.message(Command("route_delete"))
async def command_route_delete(message: Message, command: CommandObject) -> None:
    route_id = _parse_route_id(command)
    if route_id is None:
        await message.answer("Используй формат: /route_delete &lt;id&gt;")
        return

    user_id = await _register_user(message)
    if user_id is None:
        return

    with session_scope() as session:
        deleted = soft_delete_route(session, user_id, route_id)

    if not deleted:
        await message.answer("Маршрут не найден или у тебя нет доступа.")
        return

    await message.answer(f"Маршрут {route_id} удалён.")

async def _handle_location_event(message: Message) -> None:
    if message.location is None or message.from_user is None:
        return

    user_id = await _register_user(message)
    if user_id is None:
        return

    try:
        with session_scope() as session:
            active_route = get_active_route(session, user_id)
            if active_route is None:
                should_warn = message.edit_date is None
            else:
                should_warn = False
                recorded_at = message.edit_date or message.date or datetime.now(timezone.utc)
                result = save_coordinate_if_needed(
                    session=session,
                    route_id=active_route.id,
                    lat=message.location.latitude,
                    lon=message.location.longitude,
                    recorded_at=recorded_at,
                    chat_id=message.chat.id,
                    message_id=message.message_id,
                    edit_date=message.edit_date,
                    min_interval_seconds=settings.min_interval_seconds,
                    precision=settings.coord_precision,
                )
    except Exception:
        logger.exception("point_save_failed user_id=%s", user_id)
        return

    if active_route is None:
        if should_warn:
            await message.answer("Сначала начни маршрут: /track_start")
        return

    if result.saved:
        logger.info(
            "point_saved route_id=%s coordinate_id=%s", active_route.id, result.coordinate_id
        )
    else:
        logger.info("point_skipped route_id=%s reason=%s", active_route.id, result.reason)


@router.message(F.location)
async def handle_location(message: Message) -> None:
    await _handle_location_event(message)


@router.edited_message(F.location)
async def handle_location_update(message: Message) -> None:
    await _handle_location_event(message)


async def on_startup(bot: Bot) -> None:
    await bot.set_webhook(
        url=WEBHOOK_FULL_URL,
        secret_token=settings.webhook_secret,
        drop_pending_updates=True,
    )


async def on_shutdown(bot: Bot) -> None:
    await bot.delete_webhook(drop_pending_updates=True)

def main() -> None:
    logging.basicConfig(level=logging.INFO)

    dp = Dispatcher()
    dp.include_router(router)
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    app = web.Application()

    webhook_requests_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=settings.webhook_secret,
    )
    webhook_requests_handler.register(app, path=settings.webhook_path)
    setup_application(app, dp, bot=bot)

    web.run_app(app, host=settings.webhook_host, port=settings.webhook_port)


if __name__ == "__main__":
    main()
