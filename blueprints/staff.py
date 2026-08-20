from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from extensions import db
from functools import wraps
from models import User, Trek, Booking

staff_bp = Blueprint("staff", __name__, template_folder="../../templates/staff")

def staff_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "staff":
            abort(403)
        if current_user.status == "pending":
            return redirect(url_for("auth.pending"))
        return f(*args, **kwargs)
    return decorated

@staff_bp.route("/dashboard")
@login_required
@staff_required
def dashboard():
    assigned_treks = Trek.query.filter_by(assigned_staff_id=current_user.id).all()

    total_participants = 0
    open_treks = 0
    for trek in assigned_treks:
        total_participants += Booking.query.filter_by(trek_id=trek.id, status="Booked").count()
        if trek.status == "Open":
            open_treks += 1

    return render_template(
        "staff/dashboard.html",
        assigned_treks=assigned_treks,
        total_participants=total_participants,
        open_treks=open_treks,
    )

@staff_bp.route("/treks")
@login_required
@staff_required
def my_treks():
    assigned_treks = Trek.query.filter_by(assigned_staff_id=current_user.id)\
                               .order_by(Trek.start_date.asc()).all()
    return render_template("staff/my_treks.html", treks=assigned_treks)

@staff_bp.route("/treks/<int:trek_id>", methods=["GET", "POST"])
@login_required
@staff_required
def trek_detail(trek_id):
    trek = Trek.query.get_or_404(trek_id)

    if trek.assigned_staff_id != current_user.id:
        abort(403)

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_slots":
            try:
                new_slots = int(request.form.get("available_slots", 0))
                if new_slots < 0:
                    flash("Available slots cannot be negative.", "danger")
                elif new_slots > trek.total_slots:
                    flash(f"Available slots cannot exceed total slots ({trek.total_slots}).", "danger")
                else:
                    trek.available_slots = new_slots
                    db.session.commit()
                    flash("Available slots updated.", "success")
            except (ValueError, TypeError):
                flash("Invalid slot value.", "danger")

        elif action == "update_status":
            new_status = request.form.get("status")
            allowed_transitions = {
                "Approved": ["Open"],
                "Open":     ["Closed"],
                "Closed":   ["Completed"],
            }
            if new_status in allowed_transitions.get(trek.status, []):
                trek.status = new_status
                if new_status == "Completed":
                    for b in trek.bookings:
                        if b.status == "Booked":
                            b.status = "Completed"
                db.session.commit()
                flash(f'Trek status updated to "{new_status}".', "success")
            else:
                flash("Invalid status transition.", "danger")

        return redirect(url_for("staff.trek_detail", trek_id=trek_id))

    bookings = Booking.query.filter_by(trek_id=trek_id)\
                            .order_by(Booking.booking_date.desc()).all()
    active_bookings = [b for b in bookings if b.status == "Booked"]

    return render_template(
        "staff/trek_detail.html",
        trek=trek,
        bookings=bookings,
        active_bookings=active_bookings,
    )

@staff_bp.route("/treks/<int:trek_id>/participants")
@login_required
@staff_required
def participants(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    if trek.assigned_staff_id != current_user.id:
        abort(403)
    bookings = Booking.query.filter_by(trek_id=trek_id)\
                            .order_by(Booking.booking_date.asc()).all()
    return render_template("staff/participants.html", trek=trek, bookings=bookings)

@staff_bp.route("/profile", methods=["GET", "POST"])
@login_required
@staff_required
def profile():
    if request.method == "POST":
        name  = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()

        if not name:
            flash("Name is required.", "danger")
        else:
            current_user.name  = name
            current_user.phone = phone
            db.session.commit()
            flash("Profile updated successfully.", "success")
        return redirect(url_for("staff.profile"))

    return render_template("staff/profile.html")
