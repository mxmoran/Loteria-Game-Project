from flask import render_template, request, redirect, url_for, session, flash

from extensions import db
from models import User
from sqlalchemy.exc import SQLAlchemyError
from functools import wraps

# Restricts routes to authenticated players.
def login_required(function):

    @wraps(function)
    def decorated_function(*args, **kwargs):

        # Check whether the player is authenticated.
        if "user_id" not in session:

            flash("Please log in to continue.", "error")

            return redirect(url_for("Login"))

        # Verify that the account still exists.
        user = db.session.get(User, session["user_id"])

        if user is None or user.username != session.get("username"):

            session.clear()

            flash("Please log in again.", "error")

            return redirect(url_for("Login"))

        return function(*args, **kwargs)

    return decorated_function

# Display the login page.
# Handles player login.
def Login():

    if request.method == "POST":

        # Retrieve submitted credentials.
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        # Validate required fields.
        if not username or not password:
            flash("Please enter your username and password.", "error")
            return render_template("Login.html")

        try:

            # Search for the registered player.
            user = User.query.filter_by(
                username=username
            ).first()

            # Verify the player's credentials.
            if user and user.check_password(password):

                # Clear any previous session information.
                session.clear()

                # Establish the player's session.
                session["user_id"] = user.id
                session["username"] = user.username

                return redirect(url_for("Menu"))

            else:

                flash("Invalid username or password.", "error")

        except SQLAlchemyError:

            db.session.rollback()

            flash("Unable to log in. Please try again.", "error")

    return render_template("Login.html")


# Display the registration page.
# Handles player account registration.
def Register():

    if request.method == "POST":

        # Retrieve submitted account information.
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Validate required fields.
        if not username or not password or not confirm_password:
            flash("Please complete all fields.", "error")
            return render_template("Register.html")

        # Validate username length.
        if len(username) < 3 or len(username) > 50:
            flash("Username must be between 3 and 50 characters.", "error")
            return render_template("Register.html")

        # Validate password length.
        if len(password) < 8 or len(password) > 128:
            flash("Password must be between 8 and 128 characters.", "error")
            return render_template("Register.html")

        # Verify that both passwords match.
        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("Register.html")

        try:

            # Check whether the username already exists.
            existing_user = User.query.filter_by(
                username=username
            ).first()

            if existing_user:
                flash("Username already exists.", "error")
                return render_template("Register.html")

            # Create a new player account.
            new_user = User(username=username)

            # Securely hash the password.
            new_user.set_password(password)

            # Save the account to the database.
            db.session.add(new_user)
            db.session.commit()

            flash("Account created successfully! Please log in.", "success")

            return redirect(url_for("Login"))

        except SQLAlchemyError:

            db.session.rollback()

            flash("Unable to create account. Please try again.", "error")

            return render_template("Register.html")

    return render_template("Register.html")

# Logs the player out of their account.
def Logout():

    # Remove all session information.
    session.clear()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("Login"))
