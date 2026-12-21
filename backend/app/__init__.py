from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from flask import Flask, jsonify
from flask_wtf.csrf import CSRFError

from app.config import Config
from app.extensions import csrf, db, login_manager


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    database_uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if database_uri.startswith("sqlite:///"):
        database_path = database_uri.removeprefix("sqlite:///")
        if database_path != ":memory:":
            Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    from flask_cors import CORS
    CORS(app, supports_credentials=True, origins=app.config["CORS_ORIGINS"], allow_headers=["Content-Type", "X-CSRFToken"])

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from app.blueprints.api import bp as api_bp

    app.register_blueprint(api_bp, url_prefix="/api/v1")

    @app.get("/api/v1/csrf")
    def csrf_token():
        from flask_wtf.csrf import generate_csrf
        return jsonify(data={"csrf_token": generate_csrf()})

    @app.get("/healthz")
    def healthz():
        try:
            db.session.execute(db.text("SELECT 1"))
            database = "ok"
        except Exception:
            database = "error"
        from app.ml.train import ARTIFACT
        return jsonify(status="ok" if database == "ok" else "degraded", db=database, model="loaded" if ARTIFACT.exists() else "fallback")

    @login_manager.unauthorized_handler
    def unauthorized():
        return jsonify(error={"code": "AUTH_REQUIRED", "message": "Your session has ended. Please sign in again."}), 401

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return jsonify(error={"code": "CSRF_FAILED", "message": "Refresh the page and try again."}), 400

    with app.app_context():
        db.create_all()

    return app
