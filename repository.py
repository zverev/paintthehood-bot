from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Coordinate, Route, User


@dataclass(frozen=True)
class PointSaveResult:
    saved: bool
    reason: str
    coordinate_id: int | None = None


@dataclass(frozen=True)
class RouteListItem:
    id: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    points_count: int



def _to_utc(value: datetime | int | float) -> datetime:
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)



def upsert_user(
    session: Session,
    telegram_user_id: int,
    username: str | None,
    first_name: str | None,
    last_name: str | None,
) -> User:
    user = session.scalar(select(User).where(User.telegram_user_id == telegram_user_id))
    if user is None:
        user = User(
            telegram_user_id=telegram_user_id,
            telegram_username=username,
            first_name=first_name,
            last_name=last_name,
        )
        session.add(user)
        session.flush()
        return user

    user.telegram_username = username
    user.first_name = first_name
    user.last_name = last_name
    session.flush()
    return user



def get_active_route(session: Session, user_id: int) -> Route | None:
    return session.scalar(
        select(Route)
        .where(
            Route.user_id == user_id,
            Route.status == "active",
            Route.deleted_at.is_(None),
        )
        .order_by(desc(Route.started_at), desc(Route.id))
        .limit(1)
    )



def start_route(session: Session, user_id: int) -> tuple[Route | None, Route | None]:
    existing = get_active_route(session, user_id)
    if existing is not None:
        return None, existing

    route = Route(user_id=user_id, status="active")
    session.add(route)

    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        existing = get_active_route(session, user_id)
        return None, existing

    return route, None



def stop_active_route(session: Session, user_id: int) -> Route | None:
    route = get_active_route(session, user_id)
    if route is None:
        return None

    now = datetime.now(timezone.utc)
    route.status = "finished"
    route.finished_at = now
    session.flush()
    return route



def list_routes_for_user(session: Session, user_id: int, limit: int) -> list[RouteListItem]:
    rows = session.execute(
        select(
            Route.id,
            Route.status,
            Route.started_at,
            Route.finished_at,
            func.count(Coordinate.id).label("points_count"),
        )
        .outerjoin(Coordinate, Coordinate.route_id == Route.id)
        .where(Route.user_id == user_id, Route.deleted_at.is_(None))
        .group_by(Route.id)
        .order_by(desc(Route.started_at), desc(Route.id))
        .limit(limit)
    ).all()

    return [
        RouteListItem(
            id=row.id,
            status=row.status,
            started_at=row.started_at,
            finished_at=row.finished_at,
            points_count=row.points_count,
        )
        for row in rows
    ]



def can_access_route(route_user_id: int, requester_user_id: int) -> bool:
    return route_user_id == requester_user_id



def get_route_for_user(session: Session, user_id: int, route_id: int) -> Route | None:
    route = session.scalar(select(Route).where(Route.id == route_id, Route.deleted_at.is_(None)))
    if route is None:
        return None
    if not can_access_route(route.user_id, user_id):
        return None
    return route



def list_route_coordinates(session: Session, route_id: int) -> list[Coordinate]:
    return list(
        session.scalars(
            select(Coordinate)
            .where(Coordinate.route_id == route_id)
            .order_by(Coordinate.recorded_at.asc(), Coordinate.id.asc())
        )
    )



def soft_delete_route(session: Session, user_id: int, route_id: int) -> bool:
    route = get_route_for_user(session, user_id, route_id)
    if route is None:
        return False

    now = datetime.now(timezone.utc)
    route.deleted_at = now
    if route.status == "active":
        route.status = "cancelled"
        route.finished_at = now

    session.flush()
    return True



def _same_source_update(
    session: Session,
    route_id: int,
    chat_id: int,
    message_id: int,
    edit_date: datetime | None,
) -> bool:
    edit_condition = (
        Coordinate.telegram_edit_date.is_(None)
        if edit_date is None
        else Coordinate.telegram_edit_date == edit_date
    )

    existing = session.scalar(
        select(Coordinate.id)
        .where(
            Coordinate.route_id == route_id,
            Coordinate.telegram_chat_id == chat_id,
            Coordinate.telegram_message_id == message_id,
            edit_condition,
        )
        .limit(1)
    )
    return existing is not None



def save_coordinate_if_needed(
    session: Session,
    route_id: int,
    lat: float,
    lon: float,
    recorded_at: datetime | int | float,
    chat_id: int,
    message_id: int,
    edit_date: datetime | int | float | None,
    min_interval_seconds: int,
    precision: int,
) -> PointSaveResult:
    recorded_at = _to_utc(recorded_at)
    edit_date_utc = _to_utc(edit_date) if edit_date else None
    rounded_lat = round(lat, precision)
    rounded_lon = round(lon, precision)

    if _same_source_update(
        session=session,
        route_id=route_id,
        chat_id=chat_id,
        message_id=message_id,
        edit_date=edit_date_utc,
    ):
        return PointSaveResult(saved=False, reason="duplicate_update")

    last_point = session.scalar(
        select(Coordinate)
        .where(Coordinate.route_id == route_id)
        .order_by(desc(Coordinate.recorded_at), desc(Coordinate.id))
        .limit(1)
    )

    if last_point is not None:
        if round(last_point.lat, precision) == rounded_lat and round(last_point.lon, precision) == rounded_lon:
            return PointSaveResult(saved=False, reason="same_coordinates")

        interval = recorded_at - _to_utc(last_point.recorded_at)
        if interval < timedelta(seconds=min_interval_seconds):
            return PointSaveResult(saved=False, reason="min_interval")

    point = Coordinate(
        route_id=route_id,
        lat=rounded_lat,
        lon=rounded_lon,
        recorded_at=recorded_at,
        telegram_chat_id=chat_id,
        telegram_message_id=message_id,
        telegram_edit_date=edit_date_utc,
    )
    session.add(point)
    session.flush()

    return PointSaveResult(saved=True, reason="saved", coordinate_id=point.id)
