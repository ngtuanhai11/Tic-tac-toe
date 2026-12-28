"""Đăng ký, đăng nhập, đăng xuất. Mật khẩu chỉ được lưu dạng băm."""
import re
import sqlite3

from flask import Blueprint, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

bp = Blueprint("auth", __name__)

USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def safe_next(target):
    """Chỉ cho chuyển hướng trong trang này (vd /?room=ABC123)."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return url_for("main.index")


@bp.before_app_request
def require_login():
    if request.endpoint in ("auth.login", "auth.register", "static") or "username" in session:
        return None
    if request.path.startswith("/api/"):
        abort(401, "Vui lòng đăng nhập lại (tải lại trang)")
    return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))


def sign_in(username):
    session.clear()
    session["username"] = username
    return redirect(safe_next(request.args.get("next")))


def page(register, error=None):
    return render_template("login.html", register=register, error=error,
                           next=request.args.get("next"),
                           username=request.form.get("username", ""))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return page(False)
    user = get_db().execute("SELECT * FROM users WHERE username = ?",
                            (request.form.get("username", "").strip(),)).fetchone()
    if user is None or not check_password_hash(user["password_hash"],
                                               request.form.get("password", "")):
        return page(False, "Sai tên đăng nhập hoặc mật khẩu"), 401
    return sign_in(user["username"])


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return page(True)
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
        return page(True, "Tên gồm 3–20 ký tự: chữ không dấu, số hoặc _"), 400
    if len(password) < 6:
        return page(True, "Mật khẩu cần ít nhất 6 ký tự"), 400
    try:
        get_db().execute("INSERT INTO users (username, password_hash) VALUES (?, ?)",
                         (username, generate_password_hash(password)))
    except sqlite3.IntegrityError:
        return page(True, "Tên đăng nhập đã có người dùng"), 409
    return sign_in(username)

@bp.route("/password", methods=["GET", "POST"])
def change_password():
    def show(error=None, done=False):
        return render_template("password.html", error=error, done=done)

    if request.method == "GET":
        return show()
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username = ?",
                      (session["username"],)).fetchone()
    new = request.form.get("new", "")
    if user is None or not check_password_hash(user["password_hash"],
                                               request.form.get("current", "")):
        return show("Mật khẩu hiện tại không đúng"), 400
    if len(new) < 6:
        return show("Mật khẩu mới cần ít nhất 6 ký tự"), 400
    if new != request.form.get("confirm", ""):
        return show("Hai lần nhập mật khẩu mới không khớp"), 400
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
               (generate_password_hash(new), user["id"]))
    return show(done=True)

@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))