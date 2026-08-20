from flask import Flask, render_template
from extensions import db, login_manager
from models import Trek, Booking, User

app = Flask(__name__)

app.config["SECRET_KEY"] = "trekking-secret-key-change-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///trekking.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

from blueprints.auth import auth_bp
from blueprints.admin import admin_bp
from blueprints.staff import staff_bp
from blueprints.user import user_bp

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp, url_prefix="/admin")
app.register_blueprint(staff_bp, url_prefix="/staff")
app.register_blueprint(user_bp, url_prefix="/user")

@app.route("/")
def home():
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role="user").count()
    total_bookings = Booking.query.count()
    open_treks = Trek.query.filter_by(status="Open").count()
    return render_template(
        "home.html",
        total_treks=total_treks,
        total_users=total_users,
        total_bookings=total_bookings,
        open_treks=open_treks,
    )

@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html"), 403


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True)
