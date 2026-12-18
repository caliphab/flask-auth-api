from .api import api_bp
from .auth import auth_bp
from .user import user_bp


def register_routes(app):
    """Register application route blueprints."""

    app.register_blueprint(api_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
