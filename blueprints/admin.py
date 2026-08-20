from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from extensions import db
from functools import wraps
from models import User, Trek, Booking
from datetime import date

admin_bp = Blueprint("admin", __name__, template_folder="../../templates/admin")

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated

@admin_bp.route("/dashboard")
@login_required
@admin_required
def dashboard():
    total_treks    = Trek.query.count()
    total_users    = User.query.filter_by(role="user").count()
    total_staff    = User.query.filter_by(role="staff").count()
    total_bookings = Booking.query.count()
    pending_staff  = User.query.filter_by(role="staff", status="pending").count()
    open_treks     = Trek.query.filter_by(status="Open").count()

    recent_bookings = (
        Booking.query
        .order_by(Booking.booking_date.desc())
        .limit(8)
        .all()
    )

    return render_template(
        "admin/dashboard.html",
        total_treks=total_treks,
        total_users=total_users,
        total_staff=total_staff,
        total_bookings=total_bookings,
        pending_staff=pending_staff,
        open_treks=open_treks,
        recent_bookings=recent_bookings,
    )

@admin_bp.route("/treks")
@login_required
@admin_required
def treks():
    q      = request.args.get("q", "").strip()
    status = request.args.get("status", "")

    query = Trek.query
    if q:
        query = query.filter(
            Trek.name.ilike(f"%{q}%") | Trek.location.ilike(f"%{q}%")
        )
    if status:
        query = query.filter_by(status=status)

    all_treks = query.order_by(Trek.created_at.desc()).all()
    statuses  = ["Pending", "Approved", "Open", "Closed", "Completed"]

    return render_template(
        "admin/treks.html",
        treks=all_treks,
        statuses=statuses,
        q=q,
        selected_status=status,
    )

@admin_bp.route("/treks/add", methods=["GET", "POST"])
@login_required
@admin_required
def trek_add():
    approved_staff = User.query.filter_by(role="staff", status="active").all()

    if request.method == "POST":
        errors = _validate_trek_form(request.form)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin/trek_form.html",
                                   trek=None, staff_list=approved_staff,
                                   form=request.form)

        trek = Trek(
            name            = request.form["name"].strip(),
            location        = request.form["location"].strip(),
            difficulty      = request.form["difficulty"],
            duration_days   = int(request.form["duration_days"]),
            total_slots     = int(request.form["total_slots"]),
            available_slots = int(request.form["total_slots"]),
            start_date      = date.fromisoformat(request.form["start_date"]),
            end_date        = date.fromisoformat(request.form["end_date"]),
            description     = request.form.get("description", "").strip(),
            status          = "Pending",
            assigned_staff_id = int(request.form["staff_id"]) if request.form.get("staff_id") else None,
        )
        db.session.add(trek)
        db.session.commit()
        flash(f'Trek "{trek.name}" created successfully.', "success")
        return redirect(url_for("admin.treks"))

    return render_template("admin/trek_form.html",
                           trek=None, staff_list=approved_staff, form={})


@admin_bp.route("/treks/<int:trek_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def trek_edit(trek_id):
    trek           = Trek.query.get_or_404(trek_id)
    approved_staff = User.query.filter_by(role="staff", status="active").all()

    if request.method == "POST":
        errors = _validate_trek_form(request.form)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin/trek_form.html",
                                   trek=trek, staff_list=approved_staff,
                                   form=request.form)

        new_total = int(request.form["total_slots"])
        # Adjust available slots proportionally if total changed
        slot_diff = new_total - trek.total_slots
        trek.available_slots = max(0, trek.available_slots + slot_diff)

        trek.name           = request.form["name"].strip()
        trek.location       = request.form["location"].strip()
        trek.difficulty     = request.form["difficulty"]
        trek.duration_days  = int(request.form["duration_days"])
        trek.total_slots    = new_total
        trek.start_date     = date.fromisoformat(request.form["start_date"])
        trek.end_date       = date.fromisoformat(request.form["end_date"])
        trek.description    = request.form.get("description", "").strip()
        trek.assigned_staff_id = int(request.form["staff_id"]) if request.form.get("staff_id") else None

        db.session.commit()
        flash(f'Trek "{trek.name}" updated successfully.', "success")
        return redirect(url_for("admin.treks"))

    return render_template("admin/trek_form.html",
                           trek=trek, staff_list=approved_staff, form={})


@admin_bp.route("/treks/<int:trek_id>/delete", methods=["POST"])
@login_required
@admin_required
def trek_delete(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    # Cancel all associated bookings first
    for booking in trek.bookings:
        booking.status = "Cancelled"
    db.session.delete(trek)
    db.session.commit()
    flash(f'Trek "{trek.name}" has been deleted.', "info")
    return redirect(url_for("admin.treks"))

@admin_bp.route("/treks/<int:trek_id>/approve", methods=["POST"])
@login_required
@admin_required
def trek_approve(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    if trek.status != "Pending":
        flash("Only Pending treks can be approved.", "warning")
    else:
        trek.status = "Approved"
        db.session.commit()
        flash(f'Trek "{trek.name}" has been approved.', "success")
    return redirect(url_for("admin.treks"))

@admin_bp.route("/treks/<int:trek_id>/assign", methods=["POST"])
@login_required
@admin_required
def trek_assign(trek_id):
    trek     = Trek.query.get_or_404(trek_id)
    staff_id = request.form.get("staff_id")

    if not staff_id:
        trek.assigned_staff_id = None
        db.session.commit()
        flash(f'Staff unassigned from "{trek.name}".', "info")
    else:
        staff = User.query.filter_by(id=int(staff_id), role="staff", status="active").first()
        if not staff:
            flash("Invalid staff selection.", "danger")
        else:
            trek.assigned_staff_id = staff.id
            db.session.commit()
            flash(f'"{staff.name}" assigned to "{trek.name}".', "success")
    return redirect(url_for("admin.treks"))

@admin_bp.route("/staff")
@login_required
@admin_required
def staff():
    tab = request.args.get("tab", "pending")
    q   = request.args.get("q", "").strip()

    query = User.query.filter_by(role="staff")
    if q:
        query = query.filter(
            User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%")
        )

    pending_staff    = query.filter_by(status="pending").all()
    approved_staff   = query.filter_by(status="active").all()
    blacklisted_staff = query.filter_by(status="blacklisted").all()

    return render_template(
        "admin/staff.html",
        pending_staff=pending_staff,
        approved_staff=approved_staff,
        blacklisted_staff=blacklisted_staff,
        active_tab=tab,
        q=q,
    )

@admin_bp.route("/staff/<int:staff_id>/approve", methods=["POST"])
@login_required
@admin_required
def staff_approve(staff_id):
    staff = User.query.filter_by(id=staff_id, role="staff").first_or_404()
    staff.status = "active"
    db.session.commit()
    flash(f'"{staff.name}" has been approved as Trek Staff.', "success")
    return redirect(url_for("admin.staff", tab="approved"))

@admin_bp.route("/staff/<int:staff_id>/reject", methods=["POST"])
@login_required
@admin_required
def staff_reject(staff_id):
    staff = User.query.filter_by(id=staff_id, role="staff").first_or_404()
    db.session.delete(staff)
    db.session.commit()
    flash("Staff registration has been rejected and removed.", "info")
    return redirect(url_for("admin.staff", tab="pending"))

@admin_bp.route("/staff/<int:staff_id>/blacklist", methods=["POST"])
@login_required
@admin_required
def staff_blacklist(staff_id):
    staff = User.query.filter_by(id=staff_id, role="staff").first_or_404()
    staff.status = "blacklisted"
    db.session.commit()
    flash(f'"{staff.name}" has been blacklisted.', "warning")
    return redirect(url_for("admin.staff", tab="blacklisted"))

@admin_bp.route("/staff/<int:staff_id>/reinstate", methods=["POST"])
@login_required
@admin_required
def staff_reinstate(staff_id):
    staff = User.query.filter_by(id=staff_id, role="staff").first_or_404()
    staff.status = "active"
    db.session.commit()
    flash(f'"{staff.name}" has been reinstated.', "success")
    return redirect(url_for("admin.staff", tab="approved"))

@admin_bp.route("/users")
@login_required
@admin_required
def users():
    q = request.args.get("q", "").strip()
    query = User.query.filter_by(role="user")
    if q:
        query = query.filter(
            User.name.ilike(f"%{q}%") |
            User.email.ilike(f"%{q}%") |
            User.id.in_(
                [u.id for u in User.query.filter(User.id.cast(db.String).ilike(f"%{q}%")).all()]
            )
        )
    all_users = query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users, q=q)

@admin_bp.route("/users/<int:user_id>/blacklist", methods=["POST"])
@login_required
@admin_required
def user_blacklist(user_id):
    user = User.query.filter_by(id=user_id, role="user").first_or_404()
    user.status = "blacklisted"
    db.session.commit()
    flash(f'"{user.name}" has been blacklisted.', "warning")
    return redirect(url_for("admin.users"))

@admin_bp.route("/users/<int:user_id>/reinstate", methods=["POST"])
@login_required
@admin_required
def user_reinstate(user_id):
    user = User.query.filter_by(id=user_id, role="user").first_or_404()
    user.status = "active"
    db.session.commit()
    flash(f'"{user.name}" has been reinstated.', "success")
    return redirect(url_for("admin.users"))

@admin_bp.route("/bookings")
@login_required
@admin_required
def bookings():
    q      = request.args.get("q", "").strip()
    status = request.args.get("status", "")

    query = Booking.query.join(Trek).join(User, Booking.user_id == User.id)
    if q:
        query = query.filter(
            User.name.ilike(f"%{q}%") | Trek.name.ilike(f"%{q}%")
        )
    if status:
        query = query.filter(Booking.status == status)

    all_bookings = query.order_by(Booking.booking_date.desc()).all()
    return render_template("admin/bookings.html",
                           bookings=all_bookings, q=q, selected_status=status)

@admin_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
@admin_required
def booking_cancel(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.status == "Booked":
        booking.status = "Cancelled"
        booking.trek.available_slots += 1
        db.session.commit()
        flash("Booking cancelled and slot restored.", "info")
    else:
        flash("Only active bookings can be cancelled.", "warning")
    return redirect(url_for("admin.bookings"))

@admin_bp.route("/search")
@login_required
@admin_required
def search():
    q            = request.args.get("q", "").strip()
    search_type  = request.args.get("type", "all")
    trek_results = []
    staff_results = []
    user_results  = []

    if q:
        if search_type in ("all", "trek"):
            trek_results = Trek.query.filter(
                Trek.name.ilike(f"%{q}%") |
                Trek.location.ilike(f"%{q}%")
            ).all()
        if search_type in ("all", "staff"):
            staff_results = User.query.filter_by(role="staff").filter(
                User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%")
            ).all()
        if search_type in ("all", "user"):
            user_results = User.query.filter_by(role="user").filter(
                User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%")
            ).all()

    return render_template(
        "admin/search.html",
        q=q,
        search_type=search_type,
        trek_results=trek_results,
        staff_results=staff_results,
        user_results=user_results,
    )

@admin_bp.route("/treks/<int:trek_id>")
@login_required
@admin_required
def trek_detail(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    bookings = Booking.query.filter_by(trek_id=trek_id).order_by(Booking.booking_date.desc()).all()
    approved_staff = User.query.filter_by(role="staff", status="active").all()
    return render_template("admin/trek_detail.html", trek=trek,
                           bookings=bookings, staff_list=approved_staff)

def _validate_trek_form(form):
    errors = []
    if not form.get("name", "").strip():
        errors.append("Trek name is required.")
    if not form.get("location", "").strip():
        errors.append("Location is required.")
    if form.get("difficulty") not in ("Easy", "Moderate", "Hard"):
        errors.append("Please select a valid difficulty.")
    try:
        d = int(form.get("duration_days", 0))
        if d < 1:
            raise ValueError
    except (ValueError, TypeError):
        errors.append("Duration must be a positive number.")
    try:
        s = int(form.get("total_slots", 0))
        if s < 1:
            raise ValueError
    except (ValueError, TypeError):
        errors.append("Total slots must be a positive number.")
    try:
        start = date.fromisoformat(form.get("start_date", ""))
        end   = date.fromisoformat(form.get("end_date", ""))
        if end <= start:
            errors.append("End date must be after start date.")
    except ValueError:
        errors.append("Valid start and end dates are required.")
    return errors
