import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    from app.auth import auth
    from app.routes import main
    from app.admin import admin

    app.register_blueprint(auth)
    app.register_blueprint(main)
    app.register_blueprint(admin)

    with app.app_context():
        db.create_all()
        create_admin_user()

    return app


def create_admin_user():
    admin_username = os.environ.get("ADMIN_USERNAME")
    admin_password = os.environ.get("ADMIN_PASSWORD")
    admin_email = os.environ.get(
        "ADMIN_EMAIL",
        "admin@mymoneymaker.local"
    )

    if not admin_username or not admin_password:
        return

    from app.models import User

    admin = User.query.filter_by(username=admin_username).first()

    if admin:
        admin.is_admin = True
        admin.set_password(admin_password)
        db.session.commit()
        return

    admin = User(
        username=admin_username,
        email=admin_email,
        referral_code="ADMIN",
        is_admin=True
    )

    admin.set_password(admin_password)

    db.session.add(admin)
    db.session.commit()
