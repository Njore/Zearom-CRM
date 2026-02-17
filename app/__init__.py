# ============================================================================
# app/__init__.py
# ============================================================================

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import Config
from flask_cors import CORS

db = SQLAlchemy()
login_manager = LoginManager()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Enable CORS for the API routes
    CORS(app, resources={r"/api/*": {"origins": ["https://zearom.com", "http://localhost:3000"]}})

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register blueprints
    from app.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.products import products_bp
    from app.routes.organizations import organizations_bp
    from app.routes.leads import leads_bp
    from app.routes.interactions import interactions_bp
    from app.routes.form_submissions import api_bp, form_submissions_bp

    app.register_blueprint(api_bp)
    app.register_blueprint(form_submissions_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(organizations_bp)
    app.register_blueprint(leads_bp)
    app.register_blueprint(interactions_bp)

    with app.app_context():
        db.create_all()

    return app

