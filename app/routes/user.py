from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models import User
from app.extension import db, cloudinary

user_bp = Blueprint("user", __name__, url_prefix="/api/user")


@user_bp.route("/profile", methods=["GET"])
@jwt_required()
def get_profile():

    user_id = get_jwt_identity()

    user = User.query.get(int(user_id))

    if not user:
        return jsonify({
            "success": False,
            "message": "User not found."
        }), 404

    return jsonify({
        "success": True,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "photo": user.photo,
            "role": user.role,
            "verified_status": user.verified_status,
            "created_at": user.created_at.isoformat(),
            "updated_at": user.updated_at.isoformat()
        }
    }), 200

@user_bp.route("/profile", methods=["PUT"])
@jwt_required()
def update_profile():

    user_id = get_jwt_identity()
    user = User.query.get(user_id)

    if not user:
        return jsonify({
            "success": False,
            "message": "User not found."
        }), 404

    data = request.get_json()

    if not data:
        return jsonify({
            "success": False,
            "message": "Request body is required."
        }), 400

    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return jsonify({
            "success": False,
            "message": "A valid name is required."
        }), 400

    user.name = name.strip()

    try:
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Profile updated successfully.",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "photo": user.photo
            }
        }), 200

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": "Unable to update profile."
        }), 500


@user_bp.route("/profile/photo", methods=["POST"])
@jwt_required()
def upload_photo():

    user_id = get_jwt_identity()
    user = User.query.get(user_id)

    if not user:
        return jsonify({
            "success": False,
            "message": "User not found."
        }), 404

    # Retrieve uploaded file
    photo = request.files.get("photo")

    if not photo or not photo.filename:
        return jsonify({
            "success": False,
            "message": "Profile photo is required."
        }), 400

    # Validate extension and MIME type
    allowed_extensions = {"jpg", "jpeg", "png", "webp"}
    allowed_mime_types = {
        "image/jpeg",
        "image/png",
        "image/webp"
    }

    extension = photo.filename.rsplit(".", 1)[-1].lower() if "." in photo.filename else ""

    if extension not in allowed_extensions or photo.mimetype not in allowed_mime_types:
        return jsonify({
            "success": False,
            "message": "Only JPEG, PNG, and WebP images are allowed."
        }), 400

    # Validate file size (5 MB)
    max_size = 5 * 1024 * 1024

    photo.stream.seek(0, 2)
    file_size = photo.stream.tell()
    photo.stream.seek(0)

    if file_size == 0:
        return jsonify({
            "success": False,
            "message": "The uploaded file is empty."
        }), 400

    if file_size > max_size:
        return jsonify({
            "success": False,
            "message": "Profile photo must not exceed 5 MB."
        }), 413

    old_public_id = user.photo_public_id
    uploaded_public_id = None

    try:
        # Upload new image
        upload_result = cloudinary.upload_file(
            photo,
            folder="my-app/profile-photos",
            resource_type="image",
            allowed_formats=["jpg", "jpeg", "png", "webp"]
        )

        uploaded_public_id = upload_result.get("public_id")
        photo_url = upload_result.get("secure_url")

        if not uploaded_public_id or not photo_url:
            raise RuntimeError("Cloudinary returned an incomplete upload result.")

        # Update user record
        user.photo = photo_url
        user.photo_public_id = uploaded_public_id

        db.session.commit()

    except Exception:
        db.session.rollback()

        # Remove newly uploaded image if database update fails
        if uploaded_public_id:
            try:
                cloudinary.remove_file(
                    uploaded_public_id,
                    resource_type="image"
                )
            except Exception:
                current_app.logger.exception(
                    "Failed to clean up uploaded profile photo."
                )

        current_app.logger.exception("Profile photo upload failed.")

        return jsonify({
            "success": False,
            "message": "Unable to upload profile photo."
        }), 500

    # Remove previous image only after successful database update
    if old_public_id and old_public_id != uploaded_public_id:
        try:
            cloudinary.remove_file(
                old_public_id,
                resource_type="image"
            )
        except Exception:
            current_app.logger.exception(
                "Failed to remove previous profile photo."
            )

    return jsonify({
        "success": True,
        "message": "Profile photo uploaded successfully.",
        "photo": user.photo
    }), 200


@user_bp.route("/profile/photo", methods=["DELETE"])
@jwt_required()
def remove_photo():

    user_id = get_jwt_identity()
    user = User.query.get(user_id)

    if not user:
        return jsonify({
            "success": False,
            "message": "User not found."
        }), 404

    # Check whether a custom photo exists
    if not user.photo_public_id:
        return jsonify({
            "success": False,
            "message": "No uploaded profile photo to remove."
        }), 400

    old_public_id = user.photo_public_id

    try:
        # Remove image from Cloudinary first
        deletion_result = cloudinary.remove_file(
            old_public_id,
            resource_type="image"
        )

        if deletion_result.get("result") not in ("ok", "not found"):
            raise RuntimeError("Cloudinary could not remove the image.")

        # Clear profile photo references
        user.photo = None
        user.photo_public_id = None

        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Profile photo removal failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to remove profile photo."
        }), 500

    return jsonify({
        "success": True,
        "message": "Profile photo removed successfully.",
        "photo": None
    }), 200
