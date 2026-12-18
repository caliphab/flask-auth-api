
from flask import Blueprint, jsonify

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health", methods=["GET"])
def health_check():
    """Test API connectivity."""

    return jsonify({
        "success": True,
        "message": "Connection established successfully.",
        "status": "online"
    }), 200
