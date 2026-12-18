import cloudinary
import cloudinary.uploader


class Cloudinary:

    def __init__(self, app=None):

        self.app = None

        if app is not None:
            self.init_app(app)

    def init_app(self, app):

        cloud_name = app.config.get("CLOUDINARY_CLOUD_NAME")
        api_key = app.config.get("CLOUDINARY_API_KEY")
        api_secret = app.config.get("CLOUDINARY_API_SECRET")

        if not all([cloud_name, api_key, api_secret]):
            raise RuntimeError(
                "Cloudinary credentials are missing."
            )

        self.cloudinary_config = {
            "cloud_name": cloud_name,
            "api_key": api_key,
            "api_secret": api_secret,
            "secure": True
        }

        self.app = app

        app.extensions["cloudinary"] = self

        cloudinary.config(**self.cloudinary_config)

    # ----------------------------------------------
    # UPLOAD FILE
    # ----------------------------------------------

    def upload_file(
        self,
        file,
        folder="uploads",
        public_id=None,
        resource_type="auto",
        overwrite=False,
        **options
    ):

        upload_options = {
            "folder": folder,
            "resource_type": resource_type,
            "overwrite": overwrite,
            **options
        }

        if public_id:
            upload_options["public_id"] = public_id

        result = cloudinary.uploader.upload(
            file,
            **upload_options
        )

        return {
            "public_id": result.get("public_id"),
            "url": result.get("url"),
            "secure_url": result.get("secure_url"),
            "format": result.get("format"),
            "resource_type": result.get("resource_type"),
            "bytes": result.get("bytes"),
            "width": result.get("width"),
            "height": result.get("height")
        }

    # ----------------------------------------------
    # REMOVE FILE
    # ----------------------------------------------

    def remove_file(
        self,
        public_id,
        resource_type="image",
        invalidate=True
    ):

        if not public_id:
            raise ValueError("Cloudinary public_id is required.")

        result = cloudinary.uploader.destroy(
            public_id,
            resource_type=resource_type,
            invalidate=invalidate
        )

        return {
            "public_id": public_id,
            "result": result.get("result")
        }
