from flask_login import UserMixin
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from extensions import db

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    phone = db.Column(db.String(20), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

    bookings = db.relationship("Booking", backref="user", lazy=True,
                               foreign_keys="Booking.user_id")
    assigned_treks = db.relationship("Trek", backref="assigned_staff",
                                     lazy=True, foreign_keys="Trek.assigned_staff_id")

    def __repr__(self):
        return f"<User {self.name} ({self.role})>"

    @property
    def is_active(self):
        return True

    def is_blacklisted(self):
        return self.status == "blacklisted"

    def is_pending(self):
        return self.status == "pending"


class Trek(db.Model):
    __tablename__ = "treks"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    location = db.Column(db.String(150), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)
    duration_days = db.Column(db.Integer, nullable=False)
    total_slots = db.Column(db.Integer, nullable=False)
    available_slots = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Pending")
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    description = db.Column(db.Text, nullable=True)
    assigned_staff_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                                  nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

    bookings = db.relationship("Booking", backref="trek", lazy=True,
                               foreign_keys="Booking.trek_id")

    def __repr__(self):
        return f"<Trek {self.name} ({self.status})>"

    def is_bookable(self):
        return self.status == "Open" and self.available_slots > 0


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    trek_id = db.Column(db.Integer, db.ForeignKey("treks.id"), nullable=False)
    booking_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), nullable=False, default="Booked")

    def __repr__(self):
        return f"<Booking user={self.user_id} trek={self.trek_id} ({self.status})>"
