import os
from flask import Flask, render_template, session, redirect, url_for
from extensions import db
from models import User, Card, Room, RoomPlayer, Game, GamePlayer, BoardCard
from auth import Login, Register, Logout, login_required
from player_profile import Profile, UploadAvatar
from rooms import Party, CreateParty, Lobby, JoinParty, LobbyState, SetReady, LeaveParty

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
app.config["UPLOAD_FOLDER"] = os.path.join(
    app.static_folder,
    "images",
    "avatars",
    "uploads"
)

# Limit the entire incoming request to 6 MB.
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024

# Create the upload directory if it does not exist.
os.makedirs(
    app.config["UPLOAD_FOLDER"],
    exist_ok=True
)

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

# Register the logout route.
app.add_url_rule(
    "/logout",
    endpoint="Logout",
    view_func=Logout,
    methods=["POST"]
)

# Register the player profile route.
app.add_url_rule(
    "/profile",
    endpoint="Profile",
    view_func=Profile,
    methods=["GET"]
)

# Register the player profile route.
app.add_url_rule(
    "/profile",
    endpoint="Profile",
    view_func=Profile,
    methods=["GET"]
)

# Register the profile picture upload route.
app.add_url_rule(
    "/profile/avatar",
    endpoint="UploadAvatar",
    view_func=UploadAvatar,
    methods=["POST"]
)

# Register the multiplayer party menu route.
app.add_url_rule(
    "/party",
    endpoint="Party",
    view_func=Party,
    methods=["GET"]
)

# Creates a new multiplayer party.
app.add_url_rule(
    "/party/create",
    endpoint="CreateParty",
    view_func=CreateParty,
    methods=["POST"]
)

# Displays a multiplayer party lobby.
app.add_url_rule(
    "/party/<room_code>",
    endpoint="Lobby",
    view_func=Lobby,
    methods=["GET"]
)

# Allows players to join an existing party.
app.add_url_rule(
    "/party/join",
    endpoint="JoinParty",
    view_func=JoinParty,
    methods=["POST"]
)

# Returns the current multiplayer lobby state.
app.add_url_rule(
    "/api/party/<room_code>/state",
    endpoint="LobbyState",
    view_func=LobbyState,
    methods=["GET"]
)

# Updates a player's readiness.
app.add_url_rule(
    "/api/party/<room_code>/ready",
    endpoint="SetReady",
    view_func=SetReady,
    methods=["POST"]
)

# Allows a player to leave a multiplayer party.
app.add_url_rule(
    "/api/party/<room_code>/leave",
    endpoint="LeaveParty",
    view_func=LeaveParty,
    methods=["POST"]
)

# Displays the authenticated player's main menu.
@app.route("/menu")
@login_required
def Menu():

    return render_template(
        "Menu.html",
        username=session["username"]
    )

if __name__ == "__main__":

    # Create database tables if they do not exist.
    with app.app_context():
        db.create_all()

    app.run(debug=True)