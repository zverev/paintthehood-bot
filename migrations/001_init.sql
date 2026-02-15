CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    telegram_user_id BIGINT NOT NULL UNIQUE,
    telegram_username TEXT NULL,
    first_name TEXT NULL,
    last_name TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS routes (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ NULL,
    title TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ NULL,
    CONSTRAINT ck_routes_status CHECK (status IN ('active', 'finished', 'cancelled'))
);

CREATE INDEX IF NOT EXISTS ix_routes_user_status ON routes(user_id, status);
CREATE INDEX IF NOT EXISTS ix_routes_started_at ON routes(started_at);
CREATE UNIQUE INDEX IF NOT EXISTS uq_routes_one_active_per_user
    ON routes(user_id)
    WHERE status = 'active' AND deleted_at IS NULL;

CREATE TABLE IF NOT EXISTS coordinates (
    id BIGSERIAL PRIMARY KEY,
    route_id BIGINT NOT NULL REFERENCES routes(id) ON DELETE CASCADE,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    telegram_chat_id BIGINT NOT NULL,
    telegram_message_id BIGINT NOT NULL,
    telegram_edit_date TIMESTAMPTZ NULL,
    CONSTRAINT uq_coordinates_tg_update
        UNIQUE (route_id, telegram_chat_id, telegram_message_id, telegram_edit_date)
);

CREATE INDEX IF NOT EXISTS ix_coordinates_route_recorded_at
    ON coordinates(route_id, recorded_at);
