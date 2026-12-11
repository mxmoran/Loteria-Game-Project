from uuid import uuid4
from datetime import datetime, timezone

from app import app
from extensions import db
from models import User, Room, Game, GamePlayer
from player_profile import get_player_statistics


def test_player_statistics():

    with app.app_context():

        try:

            # Create a temporary player.
            user = User(
                username=f"ProfileTest_{uuid4().hex[:8]}"
            )

            user.set_password("ProfileTest123")

            db.session.add(user)
            db.session.flush()

            # Test 1: Default avatar.
            assert user.avatar == "images/avatars/default.png"

            print("PASS: Default avatar assigned.")

            # Test 2: New player statistics.
            statistics = get_player_statistics(user.id)

            assert statistics["games_played"] == 0
            assert statistics["wins"] == 0
            assert statistics["losses"] == 0
            assert statistics["draws"] == 0
            assert statistics["win_rate"] == 0

            print("PASS: New player statistics.")

            # Create a temporary multiplayer room.
            room = Room(
                room_code=uuid4().hex[:6].upper(),
                host_id=user.id,
                mode="party",
                status="waiting",
                max_players=4
            )

            db.session.add(room)
            db.session.flush()

            # Simulate different game outcomes.
            test_results = [
                ("win", "finished"),
                ("win", "finished"),
                ("win", "finished"),
                ("loss", "finished"),
                ("loss", "finished"),
                ("draw", "finished"),
                ("pending", "playing"),
                ("abandoned", "finished")
            ]

            for result, status in test_results:

                game = Game(
                    room_id=room.id,
                    status=status,
                    deck=list(range(1, 55)),
                    draw_interval=2.0,
                    started_at=datetime.now(timezone.utc),
                    ended_at=(
                        datetime.now(timezone.utc)
                        if status == "finished"
                        else None
                    )
                )

                db.session.add(game)
                db.session.flush()

                game_player = GamePlayer(
                    game_id=game.id,
                    user_id=user.id,
                    is_ai=False,
                    result=result
                )

                db.session.add(game_player)

            db.session.flush()

            # Retrieve calculated statistics.
            statistics = get_player_statistics(user.id)

            # Test 3: Completed games.
            assert statistics["games_played"] == 6

            print("PASS: Completed games counted correctly.")

            # Test 4: Wins.
            assert statistics["wins"] == 3

            print("PASS: Wins counted correctly.")

            # Test 5: Losses.
            assert statistics["losses"] == 2

            print("PASS: Losses counted correctly.")

            # Test 6: Draws.
            assert statistics["draws"] == 1

            print("PASS: Draws counted correctly.")

            # Test 7: Win percentage.
            assert statistics["win_rate"] == 50.0

            print("PASS: Win percentage calculated correctly.")

            # Test 8: Excluded games.
            assert statistics["games_played"] == (
                statistics["wins"]
                + statistics["losses"]
                + statistics["draws"]
            )

            print("PASS: Pending and abandoned games excluded.")

            print("\nFinal test statistics:")
            print(statistics)

            print("\nAll profile statistics tests passed!")

        finally:

            # Undo all temporary database changes.
            db.session.rollback()

            print("Temporary test records rolled back.")


if __name__ == "__main__":

    test_player_statistics()