import string
from flask import render_template, session, redirect, url_for, flash, request
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import User, Room, RoomPlayer
from auth import login_required
from rooms import generate_room_code, _redirect_for_existing_room


# Displays the Blitz party menu.
@login_required
def BlitzMenu():

    # Retrieve the authenticated player.
    user = db.session.get(User, session["user_id"])

    # Display the blitz party menu.
    return render_template(
        "Blitz.html",
        user=user
    )


# Creates a private blitz multiplayer party.
@login_required
def CreateBlitzParty():

    user_id = session["user_id"]

    # Check whether the player is already in an active room.
    existing_membership = RoomPlayer.query.join(Room).filter(
        RoomPlayer.user_id == user_id,
        Room.status.in_(["waiting", "playing"])
    ).first()

    if existing_membership:

        flash(
            "You are already in an active room.",
            "error"
        )

        return _redirect_for_existing_room(existing_membership.room)

    try:

        # Generate a unique room code.
        room_code = generate_room_code()

        # Create the blitz room.
        room = Room(
            room_code=room_code,
            host_id=user_id,
            mode="blitz",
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

        flash("Blitz party created successfully!", "success")

        return redirect(
            url_for("Lobby", room_code=room_code)
        )

    except SQLAlchemyError:

        db.session.rollback()

        flash(
            "Unable to create Blitz party. Please try again.",
            "error"
        )

        return redirect(url_for("BlitzMenu"))


# Allows a player to join an existing blitz multiplayer party.
@login_required
def JoinBlitzParty():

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

        return redirect(url_for("BlitzMenu"))

    try:

        # Find the requested blitz party.
        room = Room.query.filter_by(
            room_code=room_code,
            mode="blitz"
        ).first()

        if room is None:

            flash("Blitz party not found.", "error")

            return redirect(url_for("BlitzMenu"))

        # Check whether the player already belongs to an active room.
        existing_membership = RoomPlayer.query.join(Room).filter(
            RoomPlayer.user_id == user_id,
            Room.status.in_(["waiting", "playing"])
        ).first()

        if existing_membership:

            if existing_membership.room_id != room.id:

                flash(
                    "You are already in another active room.",
                    "error"
                )

            return _redirect_for_existing_room(existing_membership.room)

        # Prevent joining rooms that are not waiting.
        if room.status != "waiting":

            flash(
                "This Blitz party is no longer accepting players.",
                "error"
            )

            return redirect(url_for("BlitzMenu"))

        # Count the current players.
        player_count = RoomPlayer.query.filter_by(
            room_id=room.id
        ).count()

        # Prevent exceeding the room capacity.
        if player_count >= room.max_players:

            flash("This Blitz party is full.", "error")

            return redirect(url_for("BlitzMenu"))

        # Add the player to the blitz party.
        new_player = RoomPlayer(
            room_id=room.id,
            user_id=user_id,
            is_ready=False
        )

        db.session.add(new_player)

        db.session.commit()

        flash("You successfully joined the Blitz party!", "success")

        return redirect(
            url_for("Lobby", room_code=room_code)
        )

    except SQLAlchemyError:

        db.session.rollback()

        flash(
            "Unable to join Blitz party. Please try again.",
            "error"
        )

        return redirect(url_for("BlitzMenu"))