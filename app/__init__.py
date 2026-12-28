import os
import secrets

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from . import auth, db, routes


def load_secret_key(folder):
    """Khóa ký cookie đăng nhập: tạo một lần rồi lưu lại, không đưa lên git."""
    path = os.path.join(folder, "secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read()


def create_app(database=None):
    app = Flask(__name__)
    if database is None:
        os.makedirs(app.instance_path, exist_ok=True)
        database = os.path.join(app.instance_path, "tictactoe.db")
        app.config["SECRET_KEY"] = load_secret_key(app.instance_path)
    else:  # dùng khi chạy test
        app.config["SECRET_KEY"] = secrets.token_hex(32)
    app.config["DATABASE"] = database
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    db.init_app(app)
    with app.app_context():
        db.get_db().executescript(auth.USERS_TABLE)
    app.register_blueprint(auth.bp)
    app.register_blueprint(routes.bp)

    @app.errorhandler(HTTPException)
    def json_error(error):
        return jsonify({"error": error.description}), error.code

    return app