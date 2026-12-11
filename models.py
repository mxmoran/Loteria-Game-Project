from datetime import datetime, timezone
from extensions import db
from werkzeug.security import generate_password_hash, check_password_hash


# Stores registered player accounts.
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(50), unique=True, nullable=False
    )

    password_hash = db.Column(
        db.String(255), nullable=False
    )

    avatar = db.Column(
        db.String(255),
        nullable=False,
        default="images/avatars/default.png"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Hash the player's password before storing it.
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    # Verify the player's password during login.
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    # Stores the 54 traditional Loteria cards.
class Card(db.Model):
    __tablename__ = "cards"

    id = db.Column(
        db.Integer, primary_key=True, autoincrement=False
    )

    name = db.Column(
        db.String(50), unique=True, nullable=False
    )

    image_path = db.Column(
        db.String(255), nullable=False
    )
# Stores multiplayer and single-player game rooms.
class Room(db.Model):
    __tablename__ = "rooms"

    id = db.Column(db.Integer, primary_key=True)

    room_code = db.Column(
        db.String(6), unique=True, nullable=False
    )

    host_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    mode = db.Column(
        db.String(20),
        nullable=False,
        default="party"
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="waiting"
    )

    max_players = db.Column(
        db.Integer,
        nullable=False,
        default=4
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Relationship to the room's host.
    host = db.relationship("User")

    # Relationship to all players in the room.
    players = db.relationship(
        "RoomPlayer",
        back_populates="room",
        cascade="all, delete-orphan"
    )

# Connects registered users to game rooms.
class RoomPlayer(db.Model):
    __tablename__ = "room_players"

    id = db.Column(db.Integer, primary_key=True)

    room_id = db.Column(
        db.Integer,
        db.ForeignKey("rooms.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    is_ready = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    joined_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Relationship to the associated room.
    room = db.relationship(
        "Room",
        back_populates="players"
    )

    # Relationship to the associated user.
    user = db.relationship("User")

    # Prevent the same user from joining a room twice.
    __table_args__ = (
        db.UniqueConstraint(
            "room_id",
            "user_id",
            name="unique_room_player"
        ),
    )

# Stores an individual round of Loteria.
class Game(db.Model):
    __tablename__ = "games"

    id = db.Column(db.Integer, primary_key=True)

    room_id = db.Column(
        db.Integer,
        db.ForeignKey("rooms.id"),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="waiting"
    )

    # Stores the shuffled sequence of 54 card IDs.
    deck = db.Column(
        db.JSON,
        nullable=False
    )

    # Time between called cards, in seconds.
    draw_interval = db.Column(
        db.Float,
        nullable=False,
        default=2.0
    )

    started_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    ended_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Relationship to the associated room.
    room = db.relationship(
        "Room",
        backref="games"
    )

    # Relationship to all participants in the game.
    players = db.relationship(
        "GamePlayer",
        back_populates="game",
        cascade="all, delete-orphan"
    )

# Stores participants and their individual game results.
class GamePlayer(db.Model):
    __tablename__ = "game_players"

    id = db.Column(db.Integer, primary_key=True)

    game_id = db.Column(
        db.Integer,
        db.ForeignKey("games.id"),
        nullable=False
    )

    # AI opponents do not require registered accounts.
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    is_ai = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    result = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )

    # Relationship to the associated game.
    game = db.relationship(
        "Game",
        back_populates="players"
    )

    # Relationship to the registered user.
    user = db.relationship("User")

    # Relationship to the player's individual board.
    board_cards = db.relationship(
        "BoardCard",
        back_populates="game_player",
        cascade="all, delete-orphan",
        order_by="BoardCard.position"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "game_id",
            "user_id",
            name="unique_game_player"
        ),

        db.CheckConstraint(
            "(is_ai AND user_id IS NULL) OR "
            "(NOT is_ai AND user_id IS NOT NULL)",
            name="valid_game_player_type"
        ),
    )

# Stores individual cards on a player's Loteria board.
class BoardCard(db.Model):
    __tablename__ = "board_cards"

    id = db.Column(db.Integer, primary_key=True)

    game_player_id = db.Column(
        db.Integer,
        db.ForeignKey("game_players.id"),
        nullable=False
    )

    card_id = db.Column(
        db.Integer,
        db.ForeignKey("cards.id"),
        nullable=False
    )

    position = db.Column(
        db.Integer,
        nullable=False
    )

    is_marked = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    # Relationship to the participant.
    game_player = db.relationship(
        "GamePlayer",
        back_populates="board_cards"
    )

    # Relationship to the original Loteria card.
    card = db.relationship("Card")

    __table_args__ = (
        # Prevent two cards from occupying the same position.
        db.UniqueConstraint(
            "game_player_id",
            "position",
            name="unique_board_position"
        ),

        # Prevent duplicate cards on the same board.
        db.UniqueConstraint(
            "game_player_id",
            "card_id",
            name="unique_board_card"
        ),

        # Ensure the position belongs to a 4x4 board.
        db.CheckConstraint(
            "position >= 0 AND position <= 15",
            name="valid_board_position"
        ),
    )