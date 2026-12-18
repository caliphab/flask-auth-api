from flask import Flask
from .config import Development, Production
from .extension import cors, db, migrate, login_manager, jwt, mail, limiter, cloudinary
from .routes import register_routes
from .models import User, AuthToken, AuthSession, VerificationToken, PasswordResetToken
from datetime import datetime, timezone

def create_app(environment="development"):
    app = Flask(__name__)

    configurations = {
        "development": Development,
        "production": Production
    }

    config_class = configurations.get(environment)

    if config_class is None:
        raise ValueError(f"Invalid environment: {environment}")

    app.config.from_object(config_class)

    if environment == "production":
        required_secrets = [
            "SECRET_KEY",
            "JWT_SECRET_KEY"
        ]

        missing_secrets = [
            key for key in required_secrets
            if not app.config.get(key)
        ]

        if missing_secrets:
            raise RuntimeError(
                "Missing production security configuration: "
                + ", ".join(missing_secrets)
            )

        storage_uri = app.config["RATELIMIT_STORAGE_URI"]

        if storage_uri.startswith("memory://"):
            raise RuntimeError(
                "Production requires persistent rate-limit storage. "
                "Configure RATELIMIT_STORAGE_URI with Redis."
            )

    # Initialize extensions
    cors.init_app(app, origins=app.config["CORS_ORIGINS"], supports_credentials=True)
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    limiter.init_app(app)
    cloudinary.init_app(app)

    register_routes(app)

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):

        # 1. Check individual JWT revocation
        jti = jwt_payload.get("jti")

        revoked = db.session.query(
            AuthToken.id
        ).filter_by(
            jti=jti
        ).first()

        if revoked:
            return True

        # 2. Validate user identity
        user_id = jwt_payload.get("sub")

        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            return True

        user = db.session.get(User, user_id)

        if not user or not user.verified_status:
            return True

        # 3. Retrieve session ID from JWT
        session_id = jwt_payload.get("session_id")

        if not session_id:
            return True

        # 4. Validate session ownership
        auth_session = AuthSession.query.filter_by(
            id=session_id,
            user_id=user_id
        ).first()

        if not auth_session:
            return True

        # 5. Check session revocation
        if auth_session.revoked_at is not None:
            return True

        # 6. Check session expiration
        expires_at = auth_session.expires_at

        # Normalize SQLite naive datetime values
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= datetime.now(timezone.utc):
            return True

        return False

    return app