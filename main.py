import os

from app import create_app


environment = os.getenv("APP_ENV", "development").lower()

app = create_app(environment)


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000
    )
