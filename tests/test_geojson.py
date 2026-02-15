from dataclasses import dataclass
from datetime import datetime, timezone

from geojson import build_route_geojson


@dataclass
class FakeRoute:
    id: int
    user_id: int
    started_at: datetime
    finished_at: datetime | None


@dataclass
class FakeCoordinate:
    id: int
    recorded_at: datetime
    lon: float
    lat: float



def test_build_route_geojson_lon_lat_and_ordering() -> None:
    route = FakeRoute(
        id=123,
        user_id=45,
        started_at=datetime(2026, 2, 15, 10, 0, tzinfo=timezone.utc),
        finished_at=None,
    )

    points = [
        FakeCoordinate(
            id=2,
            recorded_at=datetime(2026, 2, 15, 10, 0, 2, tzinfo=timezone.utc),
            lon=37.6180,
            lat=55.7562,
        ),
        FakeCoordinate(
            id=1,
            recorded_at=datetime(2026, 2, 15, 10, 0, 1, tzinfo=timezone.utc),
            lon=37.6173,
            lat=55.7558,
        ),
    ]

    payload = build_route_geojson(route, points)

    assert payload["type"] == "Feature"
    assert payload["geometry"]["type"] == "LineString"
    assert payload["geometry"]["coordinates"] == [
        [37.6173, 55.7558],
        [37.6180, 55.7562],
    ]
    assert payload["properties"]["route_id"] == 123
    assert payload["properties"]["user_id"] == 45



def test_build_route_geojson_handles_short_route() -> None:
    route = FakeRoute(
        id=1,
        user_id=7,
        started_at=datetime(2026, 2, 15, 10, 0, tzinfo=timezone.utc),
        finished_at=None,
    )

    payload = build_route_geojson(route, [])

    assert payload["geometry"]["coordinates"] == []
