import os
from flask import Flask


def create_app():
    app = Flask(__name__, template_folder="templates")

    app.config["REDIS_URL"] = os.environ.get("REDIS_URL", "redis://redis:6379/0")
    app.config["RESULTS_DIR"] = os.environ.get("RESULTS_DIR", "/results")
    app.config["MAILGUN_API_KEY"] = os.environ.get("MAILGUN_API_KEY", "")
    app.config["MAILGUN_DOMAIN"] = os.environ.get("MAILGUN_DOMAIN", "")
    app.config["MAILGUN_FROM"] = os.environ.get("MAILGUN_FROM", "")
    app.config["MAX_SEQUENCE_LENGTH"] = int(
        os.environ.get("MAX_SEQUENCE_LENGTH", "1500")
    )

    from .routes import bp
    app.register_blueprint(bp)

    return app
