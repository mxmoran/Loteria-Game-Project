import os
import sqlite3

from flask import Flask, render_template, session, send_from_directory
from sqlalchemy import event
from sqlalchemy.engine import Engine

from extensions import db
from models import User, Card, Room, RoomPlayer, Game, GamePlayer, BoardCard
from auth import Login, Register, Logout, login_required
from player_profile import Profile, UploadAvatar
from rooms import Party, CreateParty, Lobby, JoinParty, LobbyState, SetReady, LeaveParty
from game import (
    StartGame,
    GameView,
    GameState,
    MarkCard,
    ClaimLoteria,
    AbandonGame,
    RematchGame
)
from blitz import (
    BlitzMenu,
    CreateBlitzParty,
    JoinBlitzParty
)

app = Flask(__name__)

# Configure the application's secret key.
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "loteria-development-key"
)

# Configure the database.
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///loteria.db"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Configure profile picture uploads.
# Configure persistent profile picture storage.
app.config["UPLOAD_FOLDER"] = os.environ.get(
    "UPLOAD_FOLDER",
    os.path.join(
        app.static_folder,
        "images",
        "avatars",
        "uploads"
    )
)

# Limit the entire incoming request to 6 MB.
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024

# Create the upload directory if it does not exist.
os.makedirs(
    app.config["UPLOAD_FOLDER"],
    exist_ok=True
)

# Serve uploaded profile pictures from persistent storage.
@app.route("/static/images/avatars/uploads/<filename>")
def serve_avatar(filename):
    if os.path.isfile(
        os.path.join(app.config["UPLOAD_FOLDER"], filename)
    ):
        return send_from_directory(
            app.config["UPLOAD_FOLDER"],
            filename
        )

    # Display the default avatar if the uploaded image is missing.
    return send_from_directory(
        os.path.join(app.static_folder, "images", "avatars"),
        "default.png"
    )


# Improve SQLite concurrency for simultaneous player polling and actions.
@event.listens_for(Engine, "connect")
def configure_sqlite_connection(dbapi_connection, connection_record):

    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA busy_timeout=5000;")
        try:
            cursor.execute("PRAGMA journal_mode=WAL;")
        except sqlite3.OperationalError:
            pass
        cursor.close()


# Connect SQLAlchemy to the Flask application.
db.init_app(app)


# Register authentication routes.
app.add_url_rule(
    "/",
    endpoint="Login",
    view_func=Login,
    methods=["GET", "POST"]
)

app.add_url_rule(
    "/register",
    endpoint="Register",
    view_func=Register,
    methods=["GET", "POST"]
)

app.add_url_rule(
    "/logout",
    endpoint="Logout",
    view_func=Logout,
    methods=["POST"]
)

# Register profile routes.
app.add_url_rule(
    "/profile",
    endpoint="Profile",
    view_func=Profile,
    methods=["GET"]
)

app.add_url_rule(
    "/profile/avatar",
    endpoint="UploadAvatar",
    view_func=UploadAvatar,
    methods=["POST"]
)

# Register multiplayer party routes.
app.add_url_rule(
    "/party",
    endpoint="Party",
    view_func=Party,
    methods=["GET"]
)

app.add_url_rule(
    "/party/create",
    endpoint="CreateParty",
    view_func=CreateParty,
    methods=["POST"]
)

app.add_url_rule(
    "/party/join",
    endpoint="JoinParty",
    view_func=JoinParty,
    methods=["POST"]
)

app.add_url_rule(
    "/party/<room_code>",
    endpoint="Lobby",
    view_func=Lobby,
    methods=["GET"]
)

app.add_url_rule(
    "/api/party/<room_code>/state",
    endpoint="LobbyState",
    view_func=LobbyState,
    methods=["GET"]
)

app.add_url_rule(
    "/api/party/<room_code>/ready",
    endpoint="SetReady",
    view_func=SetReady,
    methods=["POST"]
)

app.add_url_rule(
    "/api/party/<room_code>/leave",
    endpoint="LeaveParty",
    view_func=LeaveParty,
    methods=["POST"]
)

# Register Step 6 core Loteria game routes.
app.add_url_rule(
    "/api/party/<room_code>/start",
    endpoint="StartGame",
    view_func=StartGame,
    methods=["POST"]
)

app.add_url_rule(
    "/game/<int:game_id>",
    endpoint="GameView",
    view_func=GameView,
    methods=["GET"]
)

app.add_url_rule(
    "/api/game/<int:game_id>/state",
    endpoint="GameState",
    view_func=GameState,
    methods=["GET"]
)

app.add_url_rule(
    "/api/game/<int:game_id>/mark",
    endpoint="MarkCard",
    view_func=MarkCard,
    methods=["POST"]
)

app.add_url_rule(
    "/api/game/<int:game_id>/loteria",
    endpoint="ClaimLoteria",
    view_func=ClaimLoteria,
    methods=["POST"]
)

app.add_url_rule(
    "/api/game/<int:game_id>/abandon",
    endpoint="AbandonGame",
    view_func=AbandonGame,
    methods=["POST"]
)

app.add_url_rule(
    "/api/game/<int:game_id>/rematch",
    endpoint="RematchGame",
    view_func=RematchGame,
    methods=["POST"]
)

# Register Blitz Party routes.
app.add_url_rule(
    "/blitz",
    endpoint="BlitzMenu",
    view_func=BlitzMenu,
    methods=["GET"]
)

app.add_url_rule(
    "/blitz/create",
    endpoint="CreateBlitzParty",
    view_func=CreateBlitzParty,
    methods=["POST"]
)

app.add_url_rule(
    "/blitz/join",
    endpoint="JoinBlitzParty",
    view_func=JoinBlitzParty,
    methods=["POST"]
)


# Displays the authenticated player's main menu.
@app.route("/menu")
@login_required
def Menu():

    user_id = session["user_id"]
    active_membership = RoomPlayer.query.join(Room).filter(
        RoomPlayer.user_id == user_id,
        Room.status.in_(["waiting", "playing"])
    ).first()

    active_room = active_membership.room if active_membership else None
    active_game = None

    if active_room and active_room.status == "playing":
        active_game = Game.query.filter_by(
            room_id=active_room.id,
            status="playing"
        ).order_by(Game.id.desc()).first()

    return render_template(
        "Menu.html",
        username=session["username"],
        active_room=active_room,
        active_game=active_game
    )


if __name__ == "__main__":

    # Create database tables if they do not exist.
    with app.app_context():
        db.create_all()

    app.run(
    host="0.0.0.0",
    port=int(os.environ.get("PORT", 8080)),
    debug=False
)
