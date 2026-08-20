from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from werkzeug.security import generate_password_hash, check_password_hash
from models import User

auth_bp = Blueprint("auth", __name__, template_folder="../../templates/auth")

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "")

        if not email or not password or not role:
            flash("All fields are required.", "danger")
            return render_template("auth/login.html")

        user = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password_hash, password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html")

        if user.role != role:
            flash("Selected role does not match your account.", "danger")
            return render_template("auth/login.html")

        login_user(user)

        if user.is_blacklisted():
            flash("Your account has been suspended. Please contact the administrator.", "warning")

        if user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        elif user.role == "staff":
            if user.is_pending():
                flash("Your registration is pending admin approval. You will be notified once approved.", "info")
                return redirect(url_for("auth.pending"))
            return redirect(url_for("staff.dashboard"))
        else:
            return redirect(url_for("user.dashboard"))

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "")
        phone = request.form.get("phone", "").strip()

        if not name or not email or not password or not confirm_password or not role:
            flash("All fields are required.", "danger")
            return render_template("auth/register.html")

        if role not in ("staff", "user"):
            flash("Invalid role selected.", "danger")
            return render_template("auth/register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("auth/register.html")

        existing = User.query.filter_by(email=email).first()
        if existing:
            flash("An account with that email already exists.", "danger")
            return render_template("auth/register.html")

        status = "pending" if role == "staff" else "active"

        new_user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role=role,
            phone=phone,
            status=status,
        )
        db.session.add(new_user)
        db.session.commit()

        if role == "staff":
            flash("Registration successful! Your account is pending admin approval.", "info")
        else:
            flash("Registration successful! You can now log in.", "success")

        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


@auth_bp.route("/pending")
@login_required
def pending():
    """Shown to staff whose registration is still pending approval."""
    if current_user.role != "staff" or current_user.status != "pending":
        return redirect(url_for("home"))
    return render_template("auth/pending.html")
