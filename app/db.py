"""Lưu trữ bằng SQLite."""
import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    mode         TEXT NOT NULL CHECK (mode IN ('bot', 'pvp')),
    difficulty   TEXT CHECK (difficulty IN ('easy', 'medium', 'hard')),
    human_symbol TEXT CHECK (human_symbol IN ('X', 'O')),
    player_x     TEXT NOT NULL,
    player_o     TEXT NOT NULL,
    board        TEXT NOT NULL DEFAULT '.........',
    turn         TEXT NOT NULL DEFAULT 'X',
    winner       TEXT CHECK (winner IN ('X', 'O', 'draw')),
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at  TEXT
);
CREATE TABLE IF NOT EXISTS moves (
    game_id    INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply        INTEGER NOT NULL,
    symbol     TEXT NOT NULL,
    position   INTEGER NOT NULL CHECK (position BETWEEN 0 AND 8),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (game_id, ply),
    UNIQUE (game_id, position)
);
CREATE TABLE IF NOT EXISTS rooms (
    code        TEXT PRIMARY KEY,
    game_id     INTEGER NOT NULL REFERENCES games(id),
    host_token  TEXT NOT NULL,
    guest_token TEXT,
    host_symbol TEXT NOT NULL DEFAULT 'X'
);

CREATE TABLE IF NOT EXISTS hidden_games (
    username TEXT NOT NULL,
    game_id  INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    PRIMARY KEY (username, game_id)
);
"""


def get_db():
    if "db" not in g:
        # isolation_level=None: tự quản lý transaction bằng BEGIN/COMMIT
        g.db = sqlite3.connect(current_app.config["DATABASE"], isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()  # transaction chưa commit sẽ tự rollback


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        get_db().executescript(SCHEMA)
        add_owner_columns()

def add_owner_columns():
    """Database cũ chưa có cột chủ ván thì thêm vào, giữ nguyên dữ liệu."""
    db = get_db()
    existing = {row["name"] for row in db.execute("PRAGMA table_info(games)")}
    for column in ("owner", "guest"):
        if column not in existing:
            db.execute(f"ALTER TABLE games ADD COLUMN {column} TEXT")