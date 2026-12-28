import os

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from . import db, routes


def create_app(database=None):
    app = Flask(__name__)
    if database is None:
        os.makedirs(app.instance_path, exist_ok=True)
        database = os.path.join(app.instance_path, "tictactoe.db")
    app.config["DATABASE"] = database
    db.init_app(app)
    app.register_blueprint(routes.bp)

    @app.errorhandler(HTTPException)
    def json_error(error):
        return jsonify({"error": error.description}), error.code

    return app
