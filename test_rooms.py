from uuid import uuid4

from app import app
from extensions import db
from models import User, Room, RoomPlayer


TEST_PREFIX = f"RoomTest_{uuid4().hex[:8]}"

test_user_ids = []
test_room_codes = []


# Creates a temporary authenticated test player.
def create_test_player(number):

    username = f"{TEST_PREFIX}_{number}"

    with app.app_context():

        user = User(username=username)

        user.set_password("RoomTest123")

        db.session.add(user)
        db.session.commit()

        user_id = user.id

        test_user_ids.append(user_id)

    client = app.test_client()

    with client.session_transaction() as session:

        session["user_id"] = user_id
        session["username"] = username

    return client, user_id


# Removes temporary testing records.
def cleanup():

    with app.app_context():

        rooms = Room.query.filter(
            Room.host_id.in_(test_user_ids)
        ).all()

        for room in rooms:

            db.session.delete(room)

        db.session.flush()

        for user_id in test_user_ids:

            user = db.session.get(User, user_id)

            if user:

                db.session.delete(user)

        db.session.commit()

        print("\nTemporary test records removed.")


def run_tests():

    host, host_id = create_test_player(1)
    guest, guest_id = create_test_player(2)
    guest2, guest2_id = create_test_player(3)
    guest3, guest3_id = create_test_player(4)
    outsider, outsider_id = create_test_player(5)

    anonymous = app.test_client()

    # TEST 1: Create a multiplayer party.
    response = host.post("/party/create")

    assert response.status_code == 302

    with app.app_context():

        room = Room.query.filter_by(
            host_id=host_id,
            status="waiting"
        ).one()

        room_code = room.room_code

        test_room_codes.append(room_code)

        assert room.max_players == 4

    state_url = f"/api/party/{room_code}/state"
    ready_url = f"/api/party/{room_code}/ready"
    leave_url = f"/api/party/{room_code}/leave"

    print("PASS 1: Party creation")


    # TEST 2: Verify automatic host readiness.
    state = host.get(state_url).get_json()

    assert state["player_count"] == 1
    assert state["players"][0]["is_host"] is True
    assert state["players"][0]["is_ready"] is True
    assert state["can_start"] is False

    print("PASS 2: Host membership and readiness")


    # TEST 3: Reject unauthenticated API requests.
    assert anonymous.get(state_url).status_code == 401

    assert anonymous.post(
        ready_url,
        json={"is_ready": True}
    ).status_code == 401

    assert anonymous.post(
        leave_url
    ).status_code == 401

    print("PASS 3: Authentication protection")


    # TEST 4: Reject nonmember API requests.
    assert outsider.get(state_url).status_code == 403

    assert outsider.post(
        ready_url,
        json={"is_ready": True}
    ).status_code == 403

    assert outsider.post(
        leave_url
    ).status_code == 403

    print("PASS 4: Membership authorization")


    # TEST 5: Join an existing party.
    response = guest.post(
        "/party/join",
        data={"room_code": room_code}
    )

    assert response.status_code == 302

    state = host.get(state_url).get_json()

    assert state["player_count"] == 2

    print("PASS 5: Joining a party")


    # TEST 6: Prevent duplicate membership.
    guest.post(
        "/party/join",
        data={"room_code": room_code}
    )

    state = host.get(state_url).get_json()

    assert state["player_count"] == 2

    print("PASS 6: Duplicate membership prevention")


    # TEST 7: Prevent duplicate party creation.
    guest.post("/party/create")

    with app.app_context():

        memberships = RoomPlayer.query.filter_by(
            user_id=guest_id
        ).count()

        assert memberships == 1

        assert Room.query.filter_by(
            host_id=guest_id
        ).count() == 0

    print("PASS 7: Duplicate party prevention")


    # TEST 8: Validate readiness requests.
    response = guest.post(
        ready_url,
        json={"is_ready": "true"}
    )

    assert response.status_code == 400

    response = host.post(
        ready_url,
        json={"is_ready": False}
    )

    assert response.status_code == 403

    print("PASS 8: Readiness validation")


    # TEST 9: Update guest readiness.
    response = guest.post(
        ready_url,
        json={"is_ready": True}
    )

    assert response.status_code == 200

    state = host.get(state_url).get_json()

    assert state["all_ready"] is True
    assert state["can_start"] is True

    print("PASS 9: Readiness and game start conditions")


    # TEST 10: Unready a player.
    response = guest.post(
        ready_url,
        json={"is_ready": False}
    )

    assert response.status_code == 200

    state = host.get(state_url).get_json()

    assert state["all_ready"] is False
    assert state["can_start"] is False

    print("PASS 10: Unready functionality")


    # TEST 11: Enforce room capacity.
    for client in [guest2, guest3]:

        client.post(
            "/party/join",
            data={"room_code": room_code}
        )

    state = host.get(state_url).get_json()

    assert state["player_count"] == 4

    response = outsider.post(
        "/party/join",
        data={"room_code": room_code},
        follow_redirects=True
    )

    assert b"This party is full." in response.data

    state = host.get(state_url).get_json()

    assert state["player_count"] == 4

    print("PASS 11: Room capacity enforcement")


    # TEST 12: Prevent joining an active game.
    assert guest3.post(leave_url).status_code == 200

    with app.app_context():

        room = Room.query.filter_by(
            room_code=room_code
        ).one()

        room.status = "playing"

        db.session.commit()

    response = outsider.post(
        "/party/join",
        data={"room_code": room_code},
        follow_redirects=True
    )

    assert b"This party is no longer accepting players." in response.data

    assert outsider.get(state_url).status_code == 403

    assert guest.post(
        ready_url,
        json={"is_ready": True}
    ).status_code == 409

    assert guest.post(leave_url).status_code == 409

    with app.app_context():

        room = Room.query.filter_by(
            room_code=room_code
        ).one()

        room.status = "waiting"

        db.session.commit()

    print("PASS 12: Active game protection")


    # TEST 13: Guest departure.
    response = guest2.post(leave_url)

    assert response.status_code == 200

    state = host.get(state_url).get_json()

    assert state["player_count"] == 2

    assert guest2.get(state_url).status_code == 403

    print("PASS 13: Guest departure")


    # TEST 14: Host reassignment.
    response = host.post(leave_url)

    assert response.status_code == 200

    state = guest.get(state_url).get_json()

    assert state["host_id"] == guest_id
    assert state["player_count"] == 1
    assert state["players"][0]["is_host"] is True
    assert state["players"][0]["is_ready"] is True
    assert state["can_start"] is False

    print("PASS 14: Automatic host reassignment")


    # TEST 15: Close an empty room.
    response = guest.post(leave_url)

    assert response.status_code == 200

    with app.app_context():

        room = Room.query.filter_by(
            room_code=room_code
        ).one()

        assert room.status == "closed"

        assert RoomPlayer.query.filter_by(
            room_id=room.id
        ).count() == 0

    print("PASS 15: Empty room closure")


    # TEST 16: Prevent joining closed rooms.
    response = outsider.post(
        "/party/join",
        data={"room_code": room_code},
        follow_redirects=True
    )

    assert b"This party is no longer accepting players." in response.data

    assert outsider.get(state_url).status_code == 403

    print("PASS 16: Closed room protection")


    print("\nAll 16 multiplayer tests passed!")


if __name__ == "__main__":

    try:

        run_tests()

    finally:

        cleanup()