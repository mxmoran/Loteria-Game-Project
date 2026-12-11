import os
from uuid import uuid4
from io import BytesIO

from flask import render_template, session, request, redirect, url_for, flash, current_app
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import User, Game, GamePlayer
from auth import login_required

# Calculates a player's lifetime gameplay statistics.
def get_player_statistics(user_id):

    # Retrieve the player's completed game records.
    completed_games = GamePlayer.query.join(Game).filter(
        GamePlayer.user_id == user_id,
        GamePlayer.is_ai == False,
        Game.status == "finished",
        GamePlayer.result.in_(["win", "loss", "draw"])
    )

    # Count completed games.
    games_played = completed_games.count()

    # Count victories.
    wins = completed_games.filter(
        GamePlayer.result == "win"
    ).count()

    # Count defeats.
    losses = completed_games.filter(
        GamePlayer.result == "loss"
    ).count()

    # Count draws.
    draws = completed_games.filter(
        GamePlayer.result == "draw"
    ).count()

    # Calculate the player's win percentage.
    if games_played > 0:
        win_rate = round((wins / games_played) * 100, 2)
    else:
        win_rate = 0

    return {
        "games_played": games_played,
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "win_rate": win_rate
    }

# Displays the authenticated player's profile.
@login_required
def Profile():

    # Retrieve the authenticated player.
    user = db.session.get(User, session["user_id"])

    # Calculate the player's lifetime statistics.
    statistics = get_player_statistics(user.id)

    # Display the player's profile and statistics.
    return render_template(
        "Profile.html",
        user=user,
        statistics=statistics
    )

# Handles custom player profile picture uploads.
@login_required
def UploadAvatar():

    user = db.session.get(User, session["user_id"])

    # Retrieve the uploaded file.
    uploaded_file = request.files.get("avatar")

    if not uploaded_file or not uploaded_file.filename:

        flash("Please select an image.", "error")

        return redirect(url_for("Profile"))

    # Read and validate the file size.
    max_size = 5 * 1024 * 1024

    image_data = uploaded_file.read(max_size + 1)

    if len(image_data) > max_size:

        flash("Image must be smaller than 5 MB.", "error")

        return redirect(url_for("Profile"))

    # Validate and process the actual image.
    try:

        with Image.open(BytesIO(image_data)) as image:

            # Check the actual image format.
            if image.format not in {"PNG", "JPEG", "WEBP"}:

                flash(
                    "Only PNG, JPEG, and WebP images are allowed.",
                    "error"
                )

                return redirect(url_for("Profile"))

            # Reject excessively large image dimensions.
            if image.width * image.height > 16000000:

                flash("Image dimensions are too large.", "error")

                return redirect(url_for("Profile"))

            # Correct image orientation.
            image = ImageOps.exif_transpose(image)

            # Convert to a standard image format.
            image = image.convert("RGBA")

            # Resize and crop the image.
            image = ImageOps.fit(image, (256, 256))

            # Remove embedded image metadata.
            image.info.clear()

    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        ValueError
    ):

        flash("Invalid or corrupted image file.", "error")

        return redirect(url_for("Profile"))

    # Generate a unique filename.
    filename = f"{uuid4().hex}.png"

    upload_folder = current_app.config["UPLOAD_FOLDER"]

    file_path = os.path.join(upload_folder, filename)

    # Remember the player's previous avatar.
    old_avatar = user.avatar

    try:

        # Save the processed image.
        image.save(file_path, format="PNG")

        # Update the database record.
        user.avatar = f"images/avatars/uploads/{filename}"

        db.session.commit()

    except (OSError, SQLAlchemyError):

        db.session.rollback()

        # Remove the new file if saving failed.
        if os.path.isfile(file_path):
            try:
                os.remove(file_path)
            except OSError:
                current_app.logger.warning(
                    "Unable to remove failed avatar upload."
                )

        flash("Unable to save profile picture.", "error")

        return redirect(url_for("Profile"))

    # Remove the previous custom avatar.
    if old_avatar.startswith("images/avatars/uploads/"):

        old_filename = os.path.basename(old_avatar)

        old_file_path = os.path.join(
            upload_folder,
            old_filename
        )

        if os.path.isfile(old_file_path):

            try:
                os.remove(old_file_path)
            except OSError:
                current_app.logger.warning(
                    "Unable to remove previous avatar."
                )

    flash("Profile picture updated successfully!", "success")

    return redirect(url_for("Profile"))