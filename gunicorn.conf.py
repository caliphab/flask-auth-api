import os

bind = f"0.0.0.0:{os.getenv('PORT', '10000')}"

workers = int(os.getenv("GUNICORN_WORKERS", "2"))

timeout = 120

accesslog = "-"
errorlog = "-"

loglevel = "info"

capture_output = True