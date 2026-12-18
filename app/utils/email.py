from flask import current_app
from flask_mail import Message
from app.extension import mail, db
from app.models import VerificationToken
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from html import escape


def send_verification_email(user):

    token = secrets.token_urlsafe(32)

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=current_app.config[
            "MAIL_VERIFICATION_EXPIRES"
        ]
    )

    existing_token = VerificationToken.query.filter_by(
        user_id=user.id
    ).with_for_update().first()

    if existing_token:
        # Replace the existing token
        existing_token.token_hash = token_hash
        existing_token.expires_at = expires_at
        existing_token.created_at = datetime.now(timezone.utc)

    else:
        verification = VerificationToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at
        )

        db.session.add(verification)

    db.session.commit()

    verification_url = (
        f"{current_app.config['API_URL']}/api/auth/verify-email?"
        f"{urlencode({'token': token})}"
    )

    message = Message(
        subject="Verify Your Email Address",
        recipients=[user.email]
    )

    message.html = f"""
    <div style="font-family: Arial, sans-serif;">
        <h2>Email Verification</h2>

        <p>Hello {escape(user.name)},</p>

        <p>
            To continue setting up your account.
            Please verify your email address for activation.
        </p>

        <a href="{escape(verification_url, quote=True)}">
            Verify Email Address
        </a>

        <p>
            Verification link expires in an hour.
        </p>
    </div>
    """

    mail.send(message)

def send_password_reset_email(email, raw_token):

    reset_url = (
        f"{current_app.config['FRONTEND_URL']}/reset-password?"
        f"{urlencode({'token': raw_token})}"
    )

    message = Message(
        subject="Reset Your Password",
        recipients=[email]
    )

    message.html = f"""
    <div style="font-family: Arial, sans-serif;">
        <h2>Password Reset Request</h2>

        <p>
            Click the button below to reset your password:
        </p>

        <a href="{escape(reset_url, quote=True)}">
            Reset Password
        </a>

        <p>
            Password Reset link expires in 15 minutes.
        </p>

        <p>
            If you did not request a password reset,
            you can safely ignore this email.
        </p>
    </div>
    """

    mail.send(message)
