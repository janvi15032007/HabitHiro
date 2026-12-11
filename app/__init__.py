import os
from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from config import config

db = SQLAlchemy()
login = LoginManager()
login.login_view = 'auth.login'
login.login_message = 'Please log in to access this page.'
login.login_message_category = 'warning'
csrf = CSRFProtect()


def create_app(config_name='default', config_class=None):
    app = Flask(__name__)
    if config_class is not None:
        app.config.from_object(config_class)
    elif isinstance(config_name, str) and config_name in config:
        app.config.from_object(config[config_name])
    else:
        app.config.from_object(config_name)

    # Ensure upload folder exists
    os.makedirs(os.path.join(app.root_path, 'static', 'uploads', 'avatars'), exist_ok=True)

    # Init extensions
    db.init_app(app)
    login.init_app(app)
    csrf.init_app(app)

    with app.app_context():
        # Register all models
        from app import models  # noqa: F401

        # Register Jinja2 globals and filters
        from app.utils.helpers import timeago
        app.jinja_env.filters['timeago'] = timeago

        # Register blueprints
        from app.routes.public import public_bp
        from app.routes.auth import auth_bp
        from app.routes.user import user_bp
        from app.routes.admin import admin_bp

        app.register_blueprint(public_bp)
        app.register_blueprint(auth_bp)
        app.register_blueprint(user_bp)
        app.register_blueprint(admin_bp)

        # Custom 404 handler
        @app.errorhandler(404)
        def page_not_found(e):
            return render_template('public/404.html'), 404

        @app.errorhandler(403)
        def forbidden(e):
            return render_template('public/404.html'), 403

    return app


# WSGI entry point for Render/Gunicorn.
app = create_app('production')
with app.app_context():
    db.create_all()
