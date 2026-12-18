
import getpass
import re
import os
from app import create_app
from app.extension import db
from app.models import User


def create_admin():

    app = create_app(os.getenv("APP_ENV", "development").lower())

    with app.app_context():
        name = input("Username: ").strip()
        email = input("Email: ").strip().lower()

        if not name or not email:
            print("Username and Email are required.")
            return

        if not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            email
        ):
            print("Please enter a valid email address.")
            return

        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:
            print("An account with this email already exists.")
            return

        password = getpass.getpass("Create password: ")
        confirm_password = getpass.getpass("Confirm password: ")

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        admin = User(
            name=name,
            email=email,
            role="admin",
            verified_status=True,
            login_status=False
        )

        admin.set_password(password)

        try:
            db.session.add(admin)
            db.session.commit()

            print(f"\n{admin.role} account created successfully!")
            print(f"Name: {admin.name}")
            print(f"Email: {admin.email}")

        except Exception:
            db.session.rollback()
            print("Failed to create account.")
            raise


if __name__ == "__main__":
    create_admin()
