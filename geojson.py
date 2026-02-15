from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Protocol


class RouteLike(Protocol):
    id: int
    user_id: int
    started_at: datetime
    finished_at: datetime | None


class CoordinateLike(Protocol):
    id: int
    recorded_at: datetime
    lon: float
    lat: float



def _iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")



def build_route_geojson(route: RouteLike, coordinates: Iterable[CoordinateLike]) -> dict:
    sorted_points = sorted(coordinates, key=lambda point: (point.recorded_at, point.id))

    return {
        "type": "Feature",
        "properties": {
            "route_id": route.id,
            "user_id": route.user_id,
            "started_at": _iso_utc(route.started_at),
            "finished_at": _iso_utc(route.finished_at),
        },
        "geometry": {
            "type": "LineString",
            "coordinates": [[point.lon, point.lat] for point in sorted_points],
        },
    }
