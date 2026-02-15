from repository import can_access_route



def test_route_access_allowed_for_owner() -> None:
    assert can_access_route(route_user_id=11, requester_user_id=11)



def test_route_access_denied_for_other_user() -> None:
    assert not can_access_route(route_user_id=11, requester_user_id=22)
