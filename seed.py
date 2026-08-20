from app import app
from flask_sqlalchemy import SQLAlchemy
from models import User
from extensions import db
from werkzeug.security import generate_password_hash

def seed():
    with app.app_context():
        db.create_all()
        print("Database tables created.")

        admin = User.query.filter_by(email="admin@trekking.com").first()
        if admin:
            print("Admin user already exists. Skipping seed.")
            return

        admin = User(
            name="Admin",
            email="admin@trekking.com",
            password_hash=generate_password_hash("admin123"),
            role="admin",
            phone="0000000000",
            status="active",
        )
        db.session.add(admin)
        db.session.commit()
        print("Admin user seeded successfully.")
        print("  Email:    admin@trekking.com")
        print("  Password: admin123")


if __name__ == "__main__":
    seed()
