from uuid import uuid4

from app import app
from extensions import db
from models import User


# Generate a unique temporary test account.
TEST_USERNAME = f"AuthTest_{uuid4().hex[:8]}"
TEST_PASSWORD = "LoteriaTest123"


def test_authentication():

    with app.test_client() as client:

        # Test 1: Unauthorized menu access.
        response = client.get("/menu")

        assert response.status_code == 302
        assert response.headers["Location"] == "/"

        print("PASS: Unauthorized access rejected.")

        # Test 2: Register a new account.
        response = client.post("/register", data={
            "username": TEST_USERNAME,
            "password": TEST_PASSWORD,
            "confirm_password": TEST_PASSWORD
        })

        assert response.status_code == 302

        with app.app_context():

            user = User.query.filter_by(
                username=TEST_USERNAME
            ).first()

            assert user is not None
            assert user.password_hash != TEST_PASSWORD
            assert user.check_password(TEST_PASSWORD)

        print("PASS: Registration and password hashing.")

        # Test 3: Reject duplicate registration.
        response = client.post("/register", data={
            "username": TEST_USERNAME,
            "password": TEST_PASSWORD,
            "confirm_password": TEST_PASSWORD
        })

        assert b"Username already exists." in response.data

        print("PASS: Duplicate registration rejected.")

        # Test 4: Reject incorrect password.
        response = client.post("/", data={
            "username": TEST_USERNAME,
            "password": "IncorrectPassword"
        })

        assert b"Invalid username or password." in response.data

        with client.session_transaction() as player_session:
            assert "user_id" not in player_session

        print("PASS: Incorrect credentials rejected.")

        # Test 5: Successful login.
        response = client.post("/", data={
            "username": TEST_USERNAME,
            "password": TEST_PASSWORD
        })

        assert response.status_code == 302
        assert response.headers["Location"] == "/menu"

        with client.session_transaction() as player_session:
            assert "user_id" in player_session
            assert player_session["username"] == TEST_USERNAME

        print("PASS: Successful login and session creation.")

        # Test 6: Authenticated menu access.
        response = client.get("/menu")

        assert response.status_code == 200
        assert TEST_USERNAME.encode() in response.data

        print("PASS: Authenticated menu access.")

        # Test 7: Logout.
        response = client.post("/logout")

        assert response.status_code == 302

        with client.session_transaction() as player_session:
            assert "user_id" not in player_session
            assert "username" not in player_session

        print("PASS: Logout and session removal.")

        # Test 8: Access after logout.
        response = client.get("/menu")

        assert response.status_code == 302
        assert response.headers["Location"] == "/"

        print("PASS: Protected access after logout.")


# Remove the temporary test account.
def cleanup():

    with app.app_context():

        user = User.query.filter_by(
            username=TEST_USERNAME
        ).first()

        if user:
            db.session.delete(user)
            db.session.commit()

        print("Temporary test account removed.")


if __name__ == "__main__":

    try:

        test_authentication()

        print("\nAll authentication tests passed!")

    finally:

        cleanup()