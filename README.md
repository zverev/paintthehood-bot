# paintthehood-bot

Telegram-бот для трекинга маршрутов через `live location` с хранением координат в PostgreSQL и выдачей маршрута в формате GeoJSON `LineString`.

## Что умеет

- `/start` - регистрация пользователя и инструкция
- `/track_start` - старт маршрута (`active`)
- `/track_stop` - остановка активного маршрута (`finished`)
- `/routes` - последние маршруты пользователя
- `/route <id>` - отдача маршрута как `route_<id>.geojson`
- `/route_delete <id>` - мягкое удаление маршрута (`deleted_at`)
- Принимает `message.location` и `edited_message.location` (live updates)
- Дедупликация точек:
  - не сохраняет совпадающие координаты (с округлением)
  - не сохраняет точки чаще `MIN_INTERVAL_SECONDS`

## Требования

- Python 3.13+
- PostgreSQL 16+
- `uv` (рекомендуется)

## Переменные окружения

Скопируйте `.env.example` в `.env` и заполните:

- `BOT_TOKEN` - токен Telegram-бота
- `WEBHOOK_URL` - публичный HTTPS URL
- `WEBHOOK_PATH` - путь webhook (например `/webhook`)
- `WEBHOOK_HOST` - локальный хост для запуска сервера
- `WEBHOOK_PORT` - локальный порт
- `WEBHOOK_SECRET` - секрет webhook
- `PG_URL` - DSN PostgreSQL для Python/SQLAlchemy (`postgresql+psycopg2://...`)
- `PG_URL_PSQL` - DSN PostgreSQL для `psql`/миграций (`postgresql://...`)
- `MIN_INTERVAL_SECONDS` - минимальный интервал между точками
- `COORD_PRECISION` - точность округления координат
- `ROUTES_LIST_LIMIT` - размер выдачи команды `/routes`

## Локальный запуск

1. Поднять PostgreSQL:

```bash
make postgres-run
```

2. Применить SQL-миграцию:

```bash
make db-init
```

3. Проверить подключение и схему:

```bash
uv run --env-file .env python check_postgres.py
```

4. Запустить бота:

```bash
uv run --env-file .env python bot.py
```

## Docker

Собрать образ:

```bash
make bot-image-build
```

Запустить контейнер бота:

```bash
make bot-run-docker
```

Логи/остановка/удаление контейнера:

```bash
make bot-logs-docker
make bot-stop-docker
make bot-rm-docker
```

## SQL миграции

- `migrations/001_init.sql` - создание таблиц `users`, `routes`, `coordinates`, индексов и ограничений.

## Тесты

```bash
uv run pytest
```

Покрыто минимум:
- сборка GeoJSON из точек
- базовая проверка прав доступа к маршруту
