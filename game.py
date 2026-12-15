import os
from datetime import datetime, timezone

from flask import (
    render_template,
    session,
    request,
    jsonify,
    url_for,
    abort,
    current_app
)
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models import User, Card, Room, RoomPlayer, Game, GamePlayer, BoardCard
from auth import login_required
from game_engine import (
    DRAW_INTERVAL,
    MIN_PARTY_PLAYERS,
    generate_deck,
    generate_board,
    normalize_datetime,
    get_draw_count,
    get_drawn_cards,
    is_deck_exhausted,
    get_winning_pattern,
    can_mark_card
)


# Verifies session authentication for JSON API routes.
def get_authenticated_api_user():

    user_id = session.get("user_id")

    if user_id is None:
        return None, (jsonify(error="Authentication required."), 401)

    user = db.session.get(User, user_id)

    if user is None:
        session.clear()
        return None, (jsonify(error="Authentication required."), 401)

    return user, None


# Creates a Game, its GamePlayers, and randomized 4x4 boards for a room.
def create_game_for_room(room, draw_interval=DRAW_INTERVAL, now=None):

    if now is None:
        now = datetime.now(timezone.utc)
    else:
        now = normalize_datetime(now)

    deck = generate_deck()

    game = Game(
        room_id=room.id,
        status="playing",
        deck=deck,
        draw_interval=draw_interval,
        started_at=now
    )
    db.session.add(game)
    db.session.flush()

    room_players = RoomPlayer.query.filter_by(
        room_id=room.id
    ).order_by(
        RoomPlayer.joined_at,
        RoomPlayer.id
    ).all()

    for rp in room_players:
        gp = GamePlayer(
            game_id=game.id,
            user_id=rp.user_id,
            is_ai=False,
            result="pending"
        )
        db.session.add(gp)
        db.session.flush()

        board_card_ids = generate_board(deck)
        for position, card_id in enumerate(board_card_ids):
            db.session.add(
                BoardCard(
                    game_player_id=gp.id,
                    card_id=card_id,
                    position=position,
                    is_marked=False
                )
            )

    return game


# Resets Party and Blitz rooms for rematches once a game ends.
def finalize_room_after_game(room):

    if room.mode in ["party", "blitz"]:
        room_players = RoomPlayer.query.filter_by(room_id=room.id).all()

        if not room_players:
            room.status = "closed"
        else:
            room.status = "waiting"
            for rp in room_players:
                rp.is_ready = (rp.user_id == room.host_id)
    else:
        room.status = "closed"
        RoomPlayer.query.filter_by(room_id=room.id).delete(
            synchronize_session=False
        )


# Ends the game in a draw if all 54 cards + grace window expired without a winner.
def check_and_finalize_draw(game, now=None):

    if game.status != "playing":
        return False

    if now is None:
        now = datetime.now(timezone.utc)
    else:
        now = normalize_datetime(now)

    if not is_deck_exhausted(game, now):
        return False

    updated_rows = (
        Game.query.filter(
            Game.id == game.id,
            Game.status == "playing"
        ).update(
            {
                "status": "finished",
                "ended_at": now
            },
            synchronize_session=False
        )
    )

    if updated_rows == 0:
        db.session.rollback()
        db.session.refresh(game)
        return True

    for gp in game.players:
        if gp.result == "pending":
            gp.result = "draw"

    finalize_room_after_game(game.room)
    db.session.commit()
    db.session.refresh(game)
    return True


# Builds the full JSON snapshot of a game for an authenticated participant.
def serialize_game_state(game, current_gp, now=None):

    if now is None:
        now = datetime.now(timezone.utc)
    else:
        now = normalize_datetime(now)

    room = game.room
    drawn_ids = get_drawn_cards(game, now)

    if drawn_ids:
        cards_by_id = {
            c.id: c for c in Card.query.filter(Card.id.in_(drawn_ids)).all()
        }
    else:
        cards_by_id = {}

    drawn_cards = []
    for cid in drawn_ids:
        card = cards_by_id.get(cid)
        if card:
            drawn_cards.append({
                "id": card.id,
                "name": card.name,
                "image_url": url_for("static", filename=card.image_path)
            })

    current_card = drawn_cards[-1] if drawn_cards else None

    board = [
        {
            "position": bc.position,
            "card_id": bc.card_id,
            "name": bc.card.name,
            "image_url": url_for("static", filename=bc.card.image_path),
            "is_marked": bc.is_marked
        }
        for bc in current_gp.board_cards
    ]

    ordered_players = sorted(game.players, key=lambda p: p.id)
    player_list = []
    winner_info = None

    for gp in ordered_players:
        marked_positions = [
            bc.position for bc in gp.board_cards if bc.is_marked
        ]

        player_entry = {
            "game_player_id": gp.id,
            "user_id": gp.user_id,
            "username": gp.user.username,
            "avatar_url": url_for("static", filename=gp.user.avatar),
            "is_host": gp.user_id == room.host_id,
            "result": gp.result,
            "marked_count": len(marked_positions)
        }
        player_list.append(player_entry)

        if game.status == "finished" and gp.result == "win":
            winner_info = {
                "game_player_id": gp.id,
                "user_id": gp.user_id,
                "username": gp.user.username,
                "winning_pattern": get_winning_pattern(marked_positions)
            }

    return {
        "game_id": game.id,
        "room_code": room.room_code,
        "mode": room.mode,
        "room_status": room.status,
        "status": game.status,
        "is_host": room.host_id == current_gp.user_id,
        "current_user_id": current_gp.user_id,
        "draw_interval": game.draw_interval,
        "started_at": (
            normalize_datetime(game.started_at).isoformat()
            if game.started_at
            else None
        ),
        "ended_at": (
            normalize_datetime(game.ended_at).isoformat()
            if game.ended_at
            else None
        ),
        "draw_count": get_draw_count(game, now),
        "total_cards": len(game.deck),
        "current_card": current_card,
        "drawn_cards": drawn_cards,
        "board": board,
        "players": player_list,
        "my_result": current_gp.result,
        "winner": winner_info,
        "lobby_url": (
            url_for("Lobby", room_code=room.room_code)
            if room.mode in ["party", "blitz"]
            else None
        ),
        "menu_url": url_for("Menu")
    }


# Starts a Party or Blitz game (host only, >= 2 players, all players ready).
def StartGame(room_code):

    user, auth_error = get_authenticated_api_user()
    if auth_error:
        return auth_error

    try:

        # Accepts both party and blitz rooms.
        room = Room.query.filter(
            Room.room_code == room_code.upper(),
            Room.mode.in_(["party", "blitz"])
        ).first()

        if room is None:
            return jsonify(error="Party not found."), 404

        membership = RoomPlayer.query.filter_by(
            room_id=room.id,
            user_id=user.id
        ).first()

        if membership is None:
            return jsonify(error="You do not belong to this party."), 403

        if room.host_id != user.id:
            return jsonify(error="Only the host can start the game."), 403

        if room.status != "waiting":
            return jsonify(error="Game cannot be started right now."), 409

        room_players = RoomPlayer.query.filter_by(
            room_id=room.id
        ).order_by(
            RoomPlayer.joined_at,
            RoomPlayer.id
        ).all()

        if len(room_players) < MIN_PARTY_PLAYERS:
            return jsonify(
                error="At least 2 players are required to start a game."
            ), 400

        if not all(rp.is_ready for rp in room_players):
            return jsonify(
                error="All players must be ready before starting."
            ), 400

        updated_rows = (
            Room.query.filter(
                Room.id == room.id,
                Room.status == "waiting"
            ).update(
                {"status": "playing"},
                synchronize_session=False
            )
        )

        if updated_rows == 0:
            db.session.rollback()
            return jsonify(error="Game has already started."), 409

        # Use 1.0 second draw speed for Blitz mode, 2.0s for regular Party mode.
        speed = 1.0 if room.mode == "blitz" else DRAW_INTERVAL
        game = create_game_for_room(room, draw_interval=speed)
        db.session.commit()

        return jsonify({
            "message": "Game started successfully.",
            "game_id": game.id,
            "game_url": url_for("GameView", game_id=game.id)
        }), 201

    except (SQLAlchemyError, ValueError):
        db.session.rollback()
        return jsonify(error="Unable to start game."), 500


# Displays the active or finished Loteria game page.
@login_required
def GameView(game_id):

    user_id = session["user_id"]
    user = db.session.get(User, user_id)

    game = db.session.get(Game, game_id)
    if game is None:
        abort(404)

    membership = GamePlayer.query.filter_by(
        game_id=game.id,
        user_id=user_id,
        is_ai=False
    ).first()

    if membership is None:
        abort(403)

    return render_template(
        "Game.html",
        game=game,
        room=game.room,
        user=user,
        is_host=(game.room.host_id == user_id),
        state_url=url_for("GameState", game_id=game.id),
        mark_url=url_for("MarkCard", game_id=game.id),
        loteria_url=url_for("ClaimLoteria", game_id=game.id),
        abandon_url=url_for("AbandonGame", game_id=game.id),
        rematch_url=url_for("RematchGame", game_id=game.id),
        lobby_url=(
            url_for("Lobby", room_code=game.room.room_code)
            if game.room.mode in ["party", "blitz"]
            else None
        ),
        menu_url=url_for("Menu"),
        login_url=url_for("Login")
    )


# Returns synchronized game state (drawn cards, player board, opponents, results).
def GameState(game_id):

    user, auth_error = get_authenticated_api_user()
    if auth_error:
        return auth_error

    try:
        game = db.session.get(Game, game_id)
        if game is None:
            return jsonify(error="Game not found."), 404

        current_gp = GamePlayer.query.filter_by(
            game_id=game.id,
            user_id=user.id,
            is_ai=False
        ).first()

        if current_gp is None:
            return jsonify(error="You do not belong to this game."), 403

        now = datetime.now(timezone.utc)

        if game.status == "playing":
            check_and_finalize_draw(game, now)

        payload = serialize_game_state(game, current_gp, now)
        response = jsonify(payload)
        response.headers["Cache-Control"] = "no-store"
        return response, 200

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify(error="Unable to retrieve game state."), 500


# Marks a previously drawn card on the authenticated player's 4x4 board.
def MarkCard(game_id):

    user, auth_error = get_authenticated_api_user()
    if auth_error:
        return auth_error

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="A valid JSON payload is required."), 400

    card_id = data.get("card_id")
    if not isinstance(card_id, int) or isinstance(card_id, bool):
        return jsonify(error="A valid integer card_id is required."), 400

    try:
        game = db.session.get(Game, game_id)
        if game is None:
            return jsonify(error="Game not found."), 404

        current_gp = GamePlayer.query.filter_by(
            game_id=game.id,
            user_id=user.id,
            is_ai=False
        ).first()

        if current_gp is None:
            return jsonify(error="You do not belong to this game."), 403

        if current_gp.result != "pending":
            return jsonify(error="You are no longer active in this game."), 409

        now = datetime.now(timezone.utc)

        if game.status == "playing":
            check_and_finalize_draw(game, now)

        if game.status != "playing":
            return jsonify(error="This game has already ended."), 409

        board_card = BoardCard.query.filter_by(
            game_player_id=current_gp.id,
            card_id=card_id
        ).first()

        if board_card is None:
            return jsonify(error="That card is not on your board."), 400

        if not can_mark_card(game, card_id, now):
            return jsonify(error="This card has not been drawn yet."), 400

        if not board_card.is_marked:
            board_card.is_marked = True
            db.session.commit()

        return jsonify({
            "message": "Card marked successfully.",
            "card_id": card_id,
            "position": board_card.position,
            "is_marked": True
        }), 200

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify(error="Unable to mark card."), 500


# Validates a manual Loteria victory claim and atomically finishes the game.
def ClaimLoteria(game_id):

    user, auth_error = get_authenticated_api_user()
    if auth_error:
        return auth_error

    try:
        game = db.session.get(Game, game_id)
        if game is None:
            return jsonify(error="Game not found."), 404

        current_gp = GamePlayer.query.filter_by(
            game_id=game.id,
            user_id=user.id,
            is_ai=False
        ).first()

        if current_gp is None:
            return jsonify(error="You do not belong to this game."), 403

        if current_gp.result != "pending":
            return jsonify(error="You cannot claim victory in this game."), 409

        now = datetime.now(timezone.utc)

        if game.status == "playing":
            check_and_finalize_draw(game, now)

        if game.status != "playing":
            return jsonify(error="This game has already ended."), 409

        marked_cards = [
            bc for bc in current_gp.board_cards
            if bc.is_marked and can_mark_card(game, bc.card_id, now)
        ]
        marked_positions = [bc.position for bc in marked_cards]
        winning_pattern = get_winning_pattern(marked_positions)

        if winning_pattern is None:
            return jsonify(
                error="Not Loteria yet! You do not have a completed board."
            ), 400

        updated_rows = (
            Game.query.filter(
                Game.id == game.id,
                Game.status == "playing"
            ).update(
                {
                    "status": "finished",
                    "ended_at": now
                },
                synchronize_session=False
            )
        )

        if updated_rows == 0:
            db.session.rollback()
            return jsonify(
                error="Another player has already claimed Loteria!"
            ), 409

        for gp in game.players:
            if gp.id == current_gp.id:
                gp.result = "win"
            elif gp.result == "pending":
                gp.result = "loss"

        finalize_room_after_game(game.room)
        db.session.commit()

        return jsonify({
            "message": "Loteria! You won the game!",
            "winning_pattern": winning_pattern,
            "result": "win"
        }), 200

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify(error="Unable to validate Loteria claim."), 500


# Allows an active player to forfeit and exit an ongoing game cleanly.
def AbandonGame(game_id):

    user, auth_error = get_authenticated_api_user()
    if auth_error:
        return auth_error

    try:
        game = db.session.get(Game, game_id)
        if game is None:
            return jsonify(error="Game not found."), 404

        current_gp = GamePlayer.query.filter_by(
            game_id=game.id,
            user_id=user.id,
            is_ai=False
        ).first()

        if current_gp is None:
            return jsonify(error="You do not belong to this game."), 403

        if game.status != "playing" or current_gp.result != "pending":
            return jsonify(error="You cannot abandon a finished game."), 409

        now = datetime.now(timezone.utc)
        room = game.room

        current_gp.result = "abandoned"

        # Remove the departing player from the room and reassign host if needed.
        membership = RoomPlayer.query.filter_by(
            room_id=room.id,
            user_id=user.id
        ).first()

        if membership is not None:
            was_host = (room.host_id == user.id)
            db.session.delete(membership)
            db.session.flush()

            if was_host:
                remaining_rp = RoomPlayer.query.filter_by(
                    room_id=room.id
                ).order_by(
                    RoomPlayer.joined_at,
                    RoomPlayer.id
                ).first()
                if remaining_rp is not None:
                    room.host_id = remaining_rp.user_id

        pending_players = [
            gp for gp in game.players
            if gp.result == "pending" and gp.id != current_gp.id
        ]

        if len(pending_players) <= 1:
            updated_rows = (
                Game.query.filter(
                    Game.id == game.id,
                    Game.status == "playing"
                ).update(
                    {
                        "status": "finished",
                        "ended_at": now
                    },
                    synchronize_session=False
                )
            )
            if updated_rows == 1:
                if len(pending_players) == 1:
                    pending_players[0].result = "win"
                finalize_room_after_game(room)

        db.session.commit()

        return jsonify({
            "message": "You left the game.",
            "redirect_url": url_for("Menu")
        }), 200

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify(error="Unable to abandon game."), 500


# Handles post-game rematch / return across Party and Blitz modes.
def RematchGame(game_id):

    user, auth_error = get_authenticated_api_user()
    if auth_error:
        return auth_error

    try:
        game = db.session.get(Game, game_id)
        if game is None:
            return jsonify(error="Game not found."), 404

        current_gp = GamePlayer.query.filter_by(
            game_id=game.id,
            user_id=user.id,
            is_ai=False
        ).first()

        if current_gp is None:
            return jsonify(error="You do not belong to this game."), 403

        if game.status != "finished":
            return jsonify(
                error="Rematches are only available after the game finishes."
            ), 409

        room = game.room

        if room.mode in ["party", "blitz"]:
            membership = RoomPlayer.query.filter_by(
                room_id=room.id,
                user_id=user.id
            ).first()

            if membership is None:
                return jsonify(error="You are no longer in this party."), 403

            return jsonify({
                "mode": room.mode,
                "room_code": room.room_code,
                "redirect_url": url_for("Lobby", room_code=room.room_code)
            }), 200

        return jsonify(error="Unsupported game mode."), 400

    except (SQLAlchemyError, ValueError):
        db.session.rollback()
        return jsonify(error="Unable to start rematch."), 500