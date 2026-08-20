from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from functools import wraps
from extensions import db
from models import User, Trek, Booking
from datetime import date
from werkzeug.security import generate_password_hash, check_password_hash

user_bp = Blueprint("user", __name__, template_folder="../../templates/user")

def user_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "user":
            abort(403)
        return f(*args, **kwargs)
    return decorated

@user_bp.route("/dashboard")
@login_required
@user_required
def dashboard():
    open_treks = Trek.query.filter_by(status="Open")\
                           .order_by(Trek.start_date.asc())\
                           .limit(6).all()

    my_bookings = Booking.query.filter_by(user_id=current_user.id, status="Booked")\
                               .order_by(Booking.booking_date.desc())\
                               .limit(5).all()

    total_booked     = Booking.query.filter_by(user_id=current_user.id, status="Booked").count()
    total_completed  = Booking.query.filter_by(user_id=current_user.id, status="Completed").count()

    return render_template(
        "user/dashboard.html",
        open_treks=open_treks,
        my_bookings=my_bookings,
        total_booked=total_booked,
        total_completed=total_completed,
    )

@user_bp.route("/treks")
@login_required
@user_required
def browse_treks():
    q          = request.args.get("q", "").strip()
    difficulty = request.args.get("difficulty", "")
    location   = request.args.get("location", "")

    query = Trek.query.filter_by(status="Open")

    if q:
        query = query.filter(
            Trek.name.ilike(f"%{q}%") | Trek.location.ilike(f"%{q}%")
        )
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
    if location:
        query = query.filter(Trek.location.ilike(f"%{location}%"))

    treks = query.order_by(Trek.start_date.asc()).all()

    all_locations = [row[0] for row in
                     db.session.query(Trek.location).filter_by(status="Open").distinct().all()]

    return render_template(
        "user/browse_treks.html",
        treks=treks,
        q=q,
        difficulty=difficulty,
        location=location,
        all_locations=all_locations,
    )


@user_bp.route("/treks/<int:trek_id>")
@login_required
@user_required
def trek_detail(trek_id):
    trek = Trek.query.get_or_404(trek_id)

    if trek.status not in ("Open", "Closed", "Completed"):
        flash("This trek is not available for booking.", "warning")
        return redirect(url_for("user.browse_treks"))

    existing_booking = Booking.query.filter_by(
        user_id=current_user.id, trek_id=trek_id, status="Booked"
    ).first()

    return render_template(
        "user/trek_detail.html",
        trek=trek,
        existing_booking=existing_booking,
    )

@user_bp.route("/treks/<int:trek_id>/book", methods=["POST"])
@login_required
@user_required
def book_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)

    if current_user.is_blacklisted():
        flash("Your account is suspended. You cannot make bookings.", "danger")
        return redirect(url_for("user.trek_detail", trek_id=trek_id))

    if trek.status != "Open":
        flash("This trek is not open for booking.", "danger")
        return redirect(url_for("user.trek_detail", trek_id=trek_id))

    if trek.available_slots <= 0:
        flash("Sorry, this trek is fully booked.", "danger")
        return redirect(url_for("user.trek_detail", trek_id=trek_id))

    existing = Booking.query.filter_by(
        user_id=current_user.id, trek_id=trek_id, status="Booked"
    ).first()
    if existing:
        flash("You already have an active booking for this trek.", "warning")
        return redirect(url_for("user.trek_detail", trek_id=trek_id))

    booking = Booking(
        user_id=current_user.id,
        trek_id=trek_id,
        status="Booked",
    )
    trek.available_slots -= 1
    db.session.add(booking)
    db.session.commit()

    flash(f'Successfully booked "{trek.name}"! See you on the trail.', "success")
    return redirect(url_for("user.my_bookings"))

@user_bp.route("/bookings")
@login_required
@user_required
def my_bookings():
    bookings = Booking.query.filter_by(user_id=current_user.id, status="Booked")\
                            .order_by(Booking.booking_date.desc()).all()
    return render_template("user/my_bookings.html", bookings=bookings, today=date.today())

@user_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
@user_required
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user.id:
        abort(403)

    if booking.status != "Booked":
        flash("This booking cannot be cancelled.", "warning")
        return redirect(url_for("user.my_bookings"))

    if date.today() >= booking.trek.start_date:
        flash("Cancellations are not allowed after the trek start date.", "danger")
        return redirect(url_for("user.my_bookings"))

    booking.status = "Cancelled"
    booking.trek.available_slots += 1
    db.session.commit()

    flash(f'Booking for "{booking.trek.name}" has been cancelled. Slot restored.', "info")
    return redirect(url_for("user.my_bookings"))

@user_bp.route("/history")
@login_required
@user_required
def history():
    past_bookings = Booking.query.filter(
        Booking.user_id == current_user.id,
        Booking.status.in_(["Completed", "Cancelled"])
    ).order_by(Booking.booking_date.desc()).all()

    return render_template("user/history.html", bookings=past_bookings)

@user_bp.route("/profile", methods=["GET", "POST"])
@login_required
@user_required
def profile():
    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "update_profile":
            name  = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()

            if not name:
                flash("Name is required.", "danger")
            else:
                current_user.name  = name
                current_user.phone = phone
                db.session.commit()
                flash("Profile updated successfully.", "success")

        elif action == "change_password":
            current_pw  = request.form.get("current_password", "")
            new_pw      = request.form.get("new_password", "")
            confirm_pw  = request.form.get("confirm_new_password", "")

            if not check_password_hash(current_user.password_hash, current_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                current_user.password_hash = generate_password_hash(new_pw)
                db.session.commit()
                flash("Password changed successfully.", "success")

        return redirect(url_for("user.profile"))

    return render_template("user/profile.html")