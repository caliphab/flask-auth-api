
from flask import Blueprint, request, jsonify, make_response, current_app

from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    set_access_cookies,
    set_refresh_cookies,
    jwt_required,
    get_jwt,
    get_jwt_identity,
    unset_jwt_cookies
)

from sqlalchemy.exc import IntegrityError
from app.extension import db, limiter
from app.models import User, VerificationToken, AuthSession, PasswordResetToken
from app.utils.email import send_verification_email, send_password_reset_email
from datetime import datetime, timezone, timedelta
import secrets
import hashlib
import uuid


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


# --------------------------------------------------
# SIGN UP
# --------------------------------------------------

@auth_bp.route("/sign-up", methods=["POST"])
def sign_up():

    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    # Validate required fields
    if not name or not email or not password:
        return jsonify({
            "success": False,
            "message": "Name, email and password are required."
        }), 400

    if "@" not in email:
        return jsonify({
            "success": False,
            "message": "Please provide a valid email address."
        }), 400

    if len(password) < 8:
        return jsonify({
            "success": False,
            "message": "Password must contain at least 8 characters."
        }), 400

    # Check existing account
    if User.query.filter_by(email=email).first():
        return jsonify({
            "success": False,
            "message": "An account with this email already exists."
        }), 409

    # Create user
    user = User(
        name=name,
        email=email,
        role="client",
        verified_status=False,
        login_status=False
    )

    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "An account with this email already exists."
        }), 409

    except Exception:
        db.session.rollback()
        raise


    try:
        send_verification_email(user)

    except Exception:
        current_app.logger.exception(
            "Failed to send verification email."
        )

        return jsonify({
            "success": True,
            "message": (
                "Account created, but verification email "
                "could not be sent. Please request another."
            ),
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "verified_status": user.verified_status
            }
        }), 201


    return jsonify({
        "success": True,
        "message": (
            "Account created. Please check your email "
            "to verify your account."
        ),
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "verified_status": user.verified_status
        }
    }), 201

# --------------------------------------------------
# VERIFY EMAIL
# --------------------------------------------------

@auth_bp.route("/verify-email")
def verify_email():
    token = request.args.get("token")

    if not isinstance(token, str) or not token:
        return jsonify({
            "success": False,
            "message": "Verification token is required."
        }), 400

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    verification = VerificationToken.query.filter_by(
        token_hash=token_hash
    ).first()

    if not verification:
        return jsonify({
            "success": False,
            "message": "Invalid or used verification link."
        }), 400

    expires_at = verification.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= datetime.now(timezone.utc):
        db.session.delete(verification)
        db.session.commit()

        return jsonify({
            "success": False,
            "message": "Expired verification link."
        }), 400


    user = db.session.get(User, verification.user_id)

    if not user or user.verified_status:
        db.session.delete(verification)
        db.session.commit()

        return jsonify({
            "success": False,
            "message": "Invalid verification request."
        }), 400

    if user.verified_status:
        return jsonify({
            "success": True,
            "message": "Email already verified."
        }), 200

    user.verified_status = True

    db.session.delete(verification)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Email verification successful."
    }), 200

# --------------------------------------------------
# RESEND VERIFICATION
# --------------------------------------------------

@auth_bp.route("/resend-verification", methods=["POST"])
@limiter.limit("3 per hour")
def resend_verification():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "")

    if not isinstance(email, str) or not email.strip():
        return jsonify({
            "success": False,
            "message": "A valid email address is required."
        }), 400

    email = email.strip().lower()

    # Generic response to prevent account enumeration
    response = {
        "success": True,
        "message": (
            "If the account exists and requires verification, "
            "a verification email will be sent."
        )
    }

    user = User.query.filter_by(email=email).first()

    # Do not send another email to verified or nonexistent accounts
    if not user or user.verified_status:
        return jsonify(response), 200

    try:
        send_verification_email(user)

    except Exception:
        current_app.logger.exception(
            "Failed to resend verification email."
        )

    return jsonify(response), 200

# --------------------------------------------------
# SIGN IN
# --------------------------------------------------

@auth_bp.route("/sign-in", methods=["POST"])
def sign_in():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "success": False,
            "message": "Email and password are required."
        }), 400

    user = User.query.filter_by(email=email).first()

    if not user or not user.check_password(password):
        return jsonify({
            "success": False,
            "message": "Invalid email or password."
        }), 401

    if not user.verified_status:
        return jsonify({
            "success": False,
            "message": (
                "Account unverified. Please verify your email to continue."
            )
        }), 403

    # Generate a unique session ID
    session_id = str(uuid.uuid4())

    now = datetime.now(timezone.utc)

    # Get refresh token expiration
    refresh_expires = current_app.config[
        "JWT_REFRESH_TOKEN_EXPIRES"
    ]

    if not isinstance(refresh_expires, timedelta):
        refresh_expires = timedelta(
            seconds=refresh_expires
        )

    # Create authentication session
    auth_session = AuthSession(
        id=session_id,
        user_id=user.id,
        user_agent=request.headers.get("User-Agent", "")[:512],
        ip_address=request.remote_addr,
        created_at=now,
        last_seen_at=now,
        expires_at=now + refresh_expires
    )

    # Attach session ID to both JWTs
    additional_claims = {
        "session_id": session_id
    }

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims=additional_claims
    )

    refresh_token = create_refresh_token(
        identity=str(user.id),
        additional_claims=additional_claims
    )

    try:
        db.session.add(auth_session)

        user.login_status = True

        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Failed to create authentication session."
        )

        return jsonify({
            "success": False,
            "message": "Unable to establish login session."
        }), 500

    # Prepare response
    response = make_response(jsonify({
        "success": True,
        "message": "Login successful.",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "verified_status": user.verified_status
        }
    }))

    # Set HTTP-only JWT cookies
    set_access_cookies(response, access_token)
    set_refresh_cookies(response, refresh_token)

    return response, 200

# --------------------------------------------------
# TOKEN REFRESH
# --------------------------------------------------

@auth_bp.route("/token-refresh", methods=["POST"])
@jwt_required(refresh=True)
def token_refresh():

    user_id = get_jwt_identity()
    jwt_data = get_jwt()

    session_id = jwt_data.get("session_id")

    if not session_id:
        return jsonify({
            "success": False,
            "message": "Invalid authentication session."
        }), 401

    user = db.session.get(User, int(user_id))

    if not user or not user.verified_status:
        return jsonify({
            "success": False,
            "message": "User account is unavailable."
        }), 401

    auth_session = AuthSession.query.filter_by(
        id=session_id,
        user_id=int(user_id)
    ).first()

    if not auth_session or not auth_session.is_active:
        return jsonify({
            "success": False,
            "message": "Authentication session has expired or been revoked."
        }), 401

    # Update last activity
    auth_session.last_seen_at = datetime.now(timezone.utc)

    # Generate access token with the existing session ID
    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "session_id": session_id
        }
    )

    db.session.commit()

    response = make_response(jsonify({
        "success": True,
        "message": "Access token refreshed successfully."
    }))

    set_access_cookies(response, access_token)

    return response, 200

# --------------------------------------------------
# CHANGE PASSWORD
# --------------------------------------------------

@auth_bp.route("/change-password", methods=["POST"])
@jwt_required()
def change_password():

    user_id = int(get_jwt_identity())
    jwt_data = get_jwt()

    current_session_id = jwt_data.get("session_id")

    data = request.get_json() or {}

    current_password = data.get("current_password")
    new_password = data.get("new_password")

    # Validate required fields.
    if not current_password or not new_password:
        return jsonify({
            "success": False,
            "message": "Current password and new password are required."
        }), 400

    # Retrieve the authenticated user.
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({
            "success": False,
            "message": "User account not found."
        }), 404

    # Verify current password.
    if not user.check_password(current_password):
        return jsonify({
            "success": False,
            "message": "Current password is incorrect."
        }), 400

    # Prevent using the existing password again.
    if user.check_password(new_password):
        return jsonify({
            "success": False,
            "message": "New password must differ from the current password."
        }), 400

    # Verify the current authentication session.
    current_session = AuthSession.query.filter_by(
        id=current_session_id,
        user_id=user_id
    ).first()

    if not current_session or not current_session.is_active:
        return jsonify({
            "success": False,
            "message": "Current authentication session is invalid."
        }), 401

    try:
        # Update password.
        user.set_password(new_password)

        now = datetime.now(timezone.utc)

        # Revoke every other active session.
        other_sessions = AuthSession.query.filter(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.id != current_session_id
        ).all()

        revoked_count = 0

        for session in other_sessions:
            if session.is_active:
                session.revoked_at = now
                revoked_count += 1

        # Keep the current session active.
        user.login_status = True
        current_session.last_seen_at = now

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Password changed successfully.",
            "revoked_sessions": revoked_count
        }), 200

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Unable to change password."
        }), 500


# --------------------------------------------------
# FORGOT PASSWORD
# --------------------------------------------------

@auth_bp.route("/forgot-password", methods=["POST"])
@limiter.limit("3 per hour")
def forgot_password():

    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()

    if not email:
        return jsonify({
            "success": False,
            "message": "Email address is required."
        }), 400

    # Always return the same response for unknown accounts.
    response_message = (
        "If an account exists with this email, "
        "a password reset link will be sent."
    )

    user = User.query.filter_by(email=email).first()

    if not user or not user.verified_status:
        return jsonify({
            "success": True,
            "message": response_message
        }), 200

    try:
        # Generate a secure random token.
        raw_token = secrets.token_urlsafe(32)

        # Store only its SHA-256 hash.
        token_hash = hashlib.sha256(
            raw_token.encode("utf-8")
        ).hexdigest()

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=15)

        # Find an existing reset-token record.
        reset_record = PasswordResetToken.query.filter_by(
            user_id=user.id
        ).first()

        if reset_record:
            # Replace the old token.
            reset_record.token_hash = token_hash
            reset_record.created_at = now
            reset_record.expires_at = expires_at

        else:
            reset_record = PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                created_at=now,
                expires_at=expires_at
            )

            db.session.add(reset_record)

        db.session.commit()

        # Send the password reset email.
        send_password_reset_email(
            user.email,
            raw_token
        )

        return jsonify({
            "success": True,
            "message": response_message
        }), 200

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Password reset request failed."
        )

        return jsonify({
            "success": True,
            "message": response_message
        }), 200


# --------------------------------------------------
# RESET PASSWORD
# --------------------------------------------------

@auth_bp.route("/reset-password", methods=["POST"])
@limiter.limit("5 per hour")
def reset_password():

    data = request.get_json() or {}

    raw_token = request.args.get("token")
    new_password = data.get("password")

    if not raw_token or not new_password:
        return jsonify({
            "success": False,
            "message": "Reset token and new password are required."
        }), 400

    # Hash the supplied token.
    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    # Find the reset-token record.
    reset_record = PasswordResetToken.query.filter_by(
        token_hash=token_hash
    ).first()

    if not reset_record:
        return jsonify({
            "success": False,
            "message": "Invalid or already used password reset link."
        }), 400

    # Normalize SQLite naive datetime to UTC.
    expires_at = reset_record.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= datetime.now(timezone.utc):

        db.session.delete(reset_record)
        db.session.commit()

        return jsonify({
            "success": False,
            "message": "Password reset link has expired."
        }), 400

    user = db.session.get(User, reset_record.user_id)

    if not user:
        return jsonify({
            "success": False,
            "message": "User account not found."
        }), 404

    try:
        # Update the password.
        user.set_password(new_password)

        # Consume the reset token.
        db.session.delete(reset_record)

        # Revoke all authentication sessions.
        sessions = AuthSession.query.filter_by(
            user_id=user.id,
            revoked_at=None
        ).all()

        for session in sessions:
            if session.is_active:
                session.revoked_at = datetime.now(timezone.utc)

        # Update account login status.
        user.login_status = False

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Password reset successfully. Please sign in again."
        }), 200

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Password reset failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to reset password."
        }), 500

# --------------------------------------------------
# LIST ACTIVE SESSIONS
# --------------------------------------------------

@auth_bp.route("/sessions", methods=["GET"])
@jwt_required()
def sessions():

    user_id = int(get_jwt_identity())
    jwt_data = get_jwt()

    current_session_id = jwt_data.get("session_id")

    now = datetime.now(timezone.utc)

    sessions = AuthSession.query.filter(
        AuthSession.user_id == user_id,
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > now
    ).order_by(
        AuthSession.last_seen_at.desc()
    ).all()

    session_data = []

    for session in sessions:

        session_data.append({
            "id": session.id,
            "device_name": session.device_name,
            "user_agent": session.user_agent,
            "ip_address": session.ip_address,
            "created_at": session.created_at.isoformat(),
            "last_seen_at": session.last_seen_at.isoformat(),
            "expires_at": session.expires_at.isoformat(),
            "is_current": session.id == current_session_id
        })

    return jsonify({
        "success": True,
        "message": "Active sessions retrieved successfully.",
        "total": len(session_data),
        "sessions": session_data
    }), 200

# --------------------------------------------------
# REVOKE A SPECIFIC SESSION
# --------------------------------------------------

@auth_bp.route("/sessions/<string:session_id>", methods=["DELETE"])
@jwt_required()
def revoke_session(session_id):

    user_id = int(get_jwt_identity())

    jwt_data = get_jwt()
    current_session_id = jwt_data.get("session_id")

    # Find the session belonging to the authenticated user.
    auth_session = AuthSession.query.filter_by(
        id=session_id,
        user_id=user_id
    ).first()

    if not auth_session:
        return jsonify({
            "success": False,
            "message": "Session not found."
        }), 404

    if not auth_session.is_active:
        return jsonify({
            "success": False,
            "message": "Session is already inactive."
        }), 400

    try:
        # Revoke the selected session.
        auth_session.revoked_at = datetime.now(timezone.utc)

        # Check whether the user has any other active sessions.
        remaining_sessions = AuthSession.query.filter_by(
            user_id=user_id,
            revoked_at=None
        ).all()

        has_active_sessions = any(
            session.is_active
            for session in remaining_sessions
        )

        # Update account-wide login status.
        user = db.session.get(User, user_id)

        if user:
            user.login_status = has_active_sessions

        db.session.commit()

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Unable to revoke session."
        }), 500

    response = make_response(jsonify({
        "success": True,
        "message": "Session revoked successfully."
    }))

    if session_id == current_session_id:
        unset_jwt_cookies(response)

    return response, 200

# --------------------------------------------------
# SIGN OUT
# --------------------------------------------------

@auth_bp.route("/sign-out", methods=["POST"])
@jwt_required()
def sign_out():

    jwt_data = get_jwt()
    user_id = int(get_jwt_identity())

    session_id = jwt_data.get("session_id")

    if not session_id:
        return jsonify({
            "success": False,
            "message": "Invalid authentication session."
        }), 401

    auth_session = AuthSession.query.filter_by(
        id=session_id,
        user_id=user_id
    ).first()

    if not auth_session:
        return jsonify({
            "success": False,
            "message": "Authentication session not found."
        }), 404

    try:
        # Revoke current session
        auth_session.revoked_at = datetime.now(timezone.utc)

        # Check whether other active sessions remain
        active_sessions = AuthSession.query.filter(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(timezone.utc)
        ).count()

        user = db.session.get(User, user_id)

        if user:
            user.login_status = active_sessions > 0

        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Failed to revoke authentication session."
        )

        return jsonify({
            "success": False,
            "message": "Unable to sign out."
        }), 500

    response = make_response(jsonify({
        "success": True,
        "message": "You have been signed out successfully."
    }))

    unset_jwt_cookies(response)

    return response, 200

# --------------------------------------------------
# SIGNOUT FROM ALL OTHER DEVICES 
# --------------------------------------------------

@auth_bp.route("/sessions/signout-others", methods=["POST"])
@jwt_required()
def signout_others():

    user_id = int(get_jwt_identity())

    jwt_data = get_jwt()
    current_session_id = jwt_data.get("session_id")

    if not current_session_id:
        return jsonify({
            "success": False,
            "message": "Invalid authentication session."
        }), 401

    try:
        # Retrieve all sessions belonging to the user.
        sessions = AuthSession.query.filter_by(
            user_id=user_id,
            revoked_at=None
        ).all()

        revoked_count = 0
        now = datetime.now(timezone.utc)

        for session in sessions:

            # Preserve the current session.
            if session.id == current_session_id:
                continue

            if session.is_active:
                session.revoked_at = now
                revoked_count += 1

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "All other devices have been signed out successfully.",
            "revoked_sessions": revoked_count
        }), 200

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Unable to sign out other devices."
        }), 500

# --------------------------------------------------
# SIGNOUT FROM ALL DEVICES
# --------------------------------------------------

@auth_bp.route("/sessions/signout-all", methods=["POST"])
@jwt_required()
def signout_all():

    user_id = int(get_jwt_identity())

    try:
        now = datetime.now(timezone.utc)

        # Retrieve all sessions belonging to the user.
        sessions = AuthSession.query.filter_by(
            user_id=user_id,
            revoked_at=None
        ).all()

        revoked_count = 0

        for session in sessions:
            if session.is_active:
                session.revoked_at = now
                revoked_count += 1

        # Update account-wide login status.
        user = db.session.get(User, user_id)

        if user:
            user.login_status = False

        db.session.commit()

        # Clear the current device's authentication cookies.
        response = make_response(jsonify({
            "success": True,
            "message": "You have been signed out from all devices.",
            "revoked_sessions": revoked_count
        }))

        unset_jwt_cookies(response)

        return response, 200

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Unable to sign out from all devices."
        }), 500