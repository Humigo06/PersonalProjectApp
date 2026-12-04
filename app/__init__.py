import os

from flask import Flask, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager, current_user
from datetime import timezone
from zoneinfo import ZoneInfo

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()


def create_app(test_config=None):
    app = Flask(__name__)

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
    # Database configuration
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL"
    )
    if test_config:
        app.config.update(test_config)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access that page."
    login_manager.login_message_category = "warning"

    # Import models so Flask-Migrate can discover them
    from . import models

    # Register authentication routes
    from . import auth
    app.register_blueprint(auth.auth)

    @app.route("/")
    def home():
        if current_user.is_authenticated:
            return redirect(url_for("auth.library"))
        return redirect(url_for("auth.login"))

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(models.User, int(user_id))

    @app.template_filter("localdatetime")
    def localdatetime(value):
        if value is None:
            return ""

        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        eastern = ZoneInfo("America/Indiana/Indianapolis")

        return value.astimezone(eastern).strftime(
            "%b %d, %Y at %I:%M %p"
        )

    return app