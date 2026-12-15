import secrets
import string
from flask import render_template, session, redirect, url_for, flash, abort, request, jsonify
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import User, Room, RoomPlayer, Game
from auth import login_required


# Generates a unique six-character room code.
def generate_room_code():

    characters = string.ascii_uppercase + string.digits

    while True:

        room_code = "".join(
            secrets.choice(characters)
            for _ in range(6)
        )

        # Check whether the room code already exists.
        existing_room = Room.query.filter_by(
            room_code=room_code
        ).first()

        if existing_room is None:

            return room_code


# Resolves the redirect target for an existing active room membership.
def _redirect_for_existing_room(room):

    if room.status == "playing":
        active_game = Game.query.filter_by(
            room_id=room.id,
            status="playing"
        ).order_by(Game.id.desc()).first()

        if active_game is not None:
            return redirect(url_for("GameView", game_id=active_game.id))

    return redirect(url_for("Lobby", room_code=room.room_code))


# Displays the multiplayer party menu.
@login_required
def Party():

    # Retrieve the authenticated player.
    user = db.session.get(User, session["user_id"])

    # Display the party menu.
    return render_template(
        "Party.html",
        user=user
    )


# Creates a private multiplayer party.
@login_required
def CreateParty():

    user_id = session["user_id"]

    # Check whether the player is already in an active room.
    existing_membership = RoomPlayer.query.join(Room).filter(
        RoomPlayer.user_id == user_id,
        Room.status.in_(["waiting", "playing"])
    ).first()

    if existing_membership:

        flash(
            "You are already in an active party.",
            "error"
        )

        return _redirect_for_existing_room(existing_membership.room)

    try:

        # Generate a unique room code.
        room_code = generate_room_code()

        # Create the multiplayer room.
        room = Room(
            room_code=room_code,
            host_id=user_id,
            mode="party",
            status="waiting",
            max_players=10
        )

        db.session.add(room)

        # Generate the room's database ID.
        db.session.flush()

        # Add the host as the first room member.
        host_player = RoomPlayer(
            room_id=room.id,
            user_id=user_id,
            is_ready=True
        )

        db.session.add(host_player)

        # Save both records.
        db.session.commit()

        flash("Party created successfully!", "success")

        return redirect(
            url_for("Lobby", room_code=room_code)
        )

    except SQLAlchemyError:

        db.session.rollback()

        flash(
            "Unable to create party. Please try again.",
            "error"
        )

        return redirect(url_for("Party"))


# Displays a multiplayer party lobby.
@login_required
def Lobby(room_code):

    user_id = session["user_id"]

    # Retrieve the requested room (accepts both party and blitz).
    room = Room.query.filter(
        Room.room_code == room_code.upper(),
        Room.mode.in_(["party", "blitz"])
    ).first()

    if room is None:

        abort(404)

    # Verify that the player belongs to the room.
    membership = RoomPlayer.query.filter_by(
        room_id=room.id,
        user_id=user_id
    ).first()

    if membership is None:

        abort(403)

    # Redirect automatically if a game is already running.
    if room.status == "playing":
        active_game = Game.query.filter_by(
            room_id=room.id,
            status="playing"
        ).order_by(Game.id.desc()).first()

        if active_game is not None:
            return redirect(url_for("GameView", game_id=active_game.id))

    # Retrieve all players in the room.
    players = RoomPlayer.query.filter_by(
        room_id=room.id
    ).order_by(
        RoomPlayer.joined_at
    ).all()

    # Determine whether the current player is the host.
    is_host = room.host_id == user_id

    return render_template(
        "Lobby.html",
        room=room,
        players=players,
        is_host=is_host
    )


# Allows a player to join an existing multiplayer party.
@login_required
def JoinParty():

    user_id = session["user_id"]

    # Retrieve and normalize the submitted room code.
    room_code = request.form.get(
        "room_code", ""
    ).strip().upper()

    # Validate the room code format.
    characters = string.ascii_uppercase + string.digits

    if len(room_code) != 6 or any(
        character not in characters
        for character in room_code
    ):

        flash("Please enter a valid room code.", "error")

        return redirect(url_for("Party"))

    try:

        # Find the requested multiplayer party.
        room = Room.query.filter_by(
            room_code=room_code,
            mode="party"
        ).first()

        if room is None:

            flash("Party not found.", "error")

            return redirect(url_for("Party"))

        # Check whether the player already belongs to
        # an active room.
        existing_membership = RoomPlayer.query.join(Room).filter(
            RoomPlayer.user_id == user_id,
            Room.status.in_(["waiting", "playing"])
        ).first()

        if existing_membership:

            if existing_membership.room_id != room.id:

                flash(
                    "You are already in another active party.",
                    "error"
                )

            return _redirect_for_existing_room(existing_membership.room)

        # Prevent joining rooms that are not waiting.
        if room.status != "waiting":

            flash(
                "This party is no longer accepting players.",
                "error"
            )

            return redirect(url_for("Party"))

        # Count the current players.
        player_count = RoomPlayer.query.filter_by(
            room_id=room.id
        ).count()

        # Prevent exceeding the room capacity.
        if player_count >= room.max_players:

            flash("This party is full.", "error")

            return redirect(url_for("Party"))

        # Add the player to the party.
        new_player = RoomPlayer(
            room_id=room.id,
            user_id=user_id,
            is_ready=False
        )

        db.session.add(new_player)

        db.session.commit()

        flash("You successfully joined the party!", "success")

        return redirect(
            url_for("Lobby", room_code=room_code)
        )

    except SQLAlchemyError:

        db.session.rollback()

        flash(
            "Unable to join party. Please try again.",
            "error"
        )

        return redirect(url_for("Party"))


# Returns the current multiplayer lobby state.
def LobbyState(room_code):

    # Verify authentication.
    user_id = session.get("user_id")

    if user_id is None:

        return jsonify(
            error="Authentication required."
        ), 401

    try:

        user = db.session.get(User, user_id)

        if user is None:

            session.clear()

            return jsonify(
                error="Authentication required."
            ), 401

        # Retrieve the requested room (accepts both party and blitz).
        room = Room.query.filter(
            Room.room_code == room_code.upper(),
            Room.mode.in_(["party", "blitz"])
        ).first()

        if room is None:

            return jsonify(
                error="Party not found."
            ), 404

        # Verify that the player belongs to the room.
        membership = RoomPlayer.query.filter_by(
            room_id=room.id,
            user_id=user_id
        ).first()

        if membership is None:

            return jsonify(
                error="You do not belong to this party."
            ), 403

        # Retrieve all participating players.
        players = RoomPlayer.query.filter_by(
            room_id=room.id
        ).order_by(
            RoomPlayer.joined_at,
            RoomPlayer.id
        ).all()

        # Convert player information into JSON data.
        player_list = []

        for player in players:

            player_list.append({
                "user_id": player.user_id,
                "username": player.user.username,
                "avatar_url": url_for(
                    "static",
                    filename=player.user.avatar
                ),
                "is_host": player.user_id == room.host_id,
                "is_ready": player.is_ready
            })

        # Determine whether every player is ready.
        all_ready = all(
            player.is_ready for player in players
        )

        # Determine whether the party meets the
        # requirements to start a game.
        can_start = (
            room.status == "waiting"
            and len(players) >= 2
            and all_ready
        )

        active_game = None
        if room.status == "playing":
            active_game = Game.query.filter_by(
                room_id=room.id,
                status="playing"
            ).order_by(Game.id.desc()).first()

        # Return the current room state.
        response = jsonify({
            "room_code": room.room_code,
            "mode": room.mode,
            "status": room.status,
            "host_id": room.host_id,
            "current_user_id": user_id,
            "max_players": room.max_players,
            "player_count": len(players),
            "players": player_list,
            "all_ready": all_ready,
            "can_start": can_start,
            "game_id": active_game.id if active_game else None,
            "game_url": (
                url_for("GameView", game_id=active_game.id)
                if active_game
                else None
            )
        })

        # Prevent browsers from caching old lobby states.
        response.headers["Cache-Control"] = "no-store"

        return response, 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify(
            error="Unable to retrieve lobby state."
        ), 500


# Updates the authenticated player's readiness.
def SetReady(room_code):

    user_id = session.get("user_id")

    # Verify authentication.
    if user_id is None:

        return jsonify(
            error="Authentication required."
        ), 401

    # Retrieve the submitted JSON data.
    data = request.get_json(silent=True)

    # Validate the readiness value.
    if not isinstance(data, dict) or not isinstance(
        data.get("is_ready"), bool
    ):

        return jsonify(
            error="A valid readiness value is required."
        ), 400

    try:

        user = db.session.get(User, user_id)

        if user is None:

            session.clear()

            return jsonify(
                error="Authentication required."
            ), 401

        # Retrieve the requested room (accepts both party and blitz).
        room = Room.query.filter(
            Room.room_code == room_code.upper(),
            Room.mode.in_(["party", "blitz"])
        ).first()

        if room is None:

            return jsonify(
                error="Party not found."
            ), 404

        # Verify room membership.
        membership = RoomPlayer.query.filter_by(
            room_id=room.id,
            user_id=user_id
        ).first()

        if membership is None:

            return jsonify(
                error="You do not belong to this party."
            ), 403

        # Readiness cannot change during gameplay.
        if room.status != "waiting":

            return jsonify(
                error="Readiness cannot be changed right now."
            ), 409

        # The host is always ready.
        if room.host_id == user_id:

            return jsonify(
                error="The host is automatically ready."
            ), 403

        # Update the player's readiness.
        membership.is_ready = data["is_ready"]

        db.session.commit()

        return jsonify({
            "message": "Readiness updated successfully.",
            "is_ready": membership.is_ready
        }), 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify(
            error="Unable to update readiness."
        ), 500


# Allows an authenticated player to leave a party.
def LeaveParty(room_code):

    user_id = session.get("user_id")

    # Verify authentication.
    if user_id is None:

        return jsonify(
            error="Authentication required."
        ), 401

    try:

        user = db.session.get(User, user_id)

        if user is None:

            session.clear()

            return jsonify(
                error="Authentication required."
            ), 401

        # Retrieve the requested room (accepts both party and blitz).
        room = Room.query.filter(
            Room.room_code == room_code.upper(),
            Room.mode.in_(["party", "blitz"])
        ).first()

        if room is None:

            return jsonify(
                error="Party not found."
            ), 404

        # Verify that the player belongs to the room.
        membership = RoomPlayer.query.filter_by(
            room_id=room.id,
            user_id=user_id
        ).first()

        if membership is None:

            return jsonify(
                error="You do not belong to this party."
            ), 403

        # Prevent leaving during an active game.
        if room.status == "playing":

            return jsonify(
                error="You cannot leave during an active game."
            ), 409

        # Determine whether the departing player is the host.
        was_host = room.host_id == user_id

        # Remove the player's membership.
        db.session.delete(membership)

        db.session.flush()

        # Retrieve the remaining players.
        remaining_players = RoomPlayer.query.filter_by(
            room_id=room.id
        ).order_by(
            RoomPlayer.joined_at,
            RoomPlayer.id
        ).all()

        # Close the room if nobody remains.
        if not remaining_players:

            room.status = "closed"

        # Transfer ownership if the host left.
        elif was_host:

            new_host = remaining_players[0]

            room.host_id = new_host.user_id

            new_host.is_ready = True

        # Save all changes.
        db.session.commit()

        target_url = url_for("BlitzMenu") if room.mode == "blitz" else url_for("Party")

        return jsonify({
            "message": "You successfully left the party.",
            "redirect_url": target_url
        }), 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify(
            error="Unable to leave the party."
        ), 500