"""REST API. Server giữ trạng thái ván cờ nên client không thể gian lận."""
import secrets
from flask import Blueprint, abort, jsonify, render_template, request, session

from . import bot, game
from .db import get_db

bp = Blueprint("main", __name__)


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "Dữ liệu gửi lên phải là JSON object")
    return data


def clean_name(value, default):
    if value is None:
        return default
    if not isinstance(value, str):
        abort(400, "Tên người chơi phải là chuỗi")
    return value.strip()[:30] or default


def find_game(game_id):
    row = get_db().execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if row is None:
        abort(404, "Không tìm thấy ván chơi")
    return row


def check_player(row):
    """Chỉ người tạo ván hoặc khách trong phòng mới được xem và đi."""
    if session["username"] not in (row["owner"], row["guest"]):
        abort(404, "Không tìm thấy ván chơi")


def serialize(game_id):
    data = dict(find_game(game_id))
    del data["owner"], data["guest"]
    data["winning_line"] = game.winning_line(data["board"])
    data["moves"] = [dict(m) for m in get_db().execute(
        "SELECT ply, symbol, position FROM moves WHERE game_id = ? ORDER BY ply",
        (game_id,))]
    return data


def apply_move(row, position):
    """Ghi một nước đi vào database, trả về ván sau khi cập nhật."""
    db = get_db()
    symbol = row["turn"]
    board = game.place(row["board"], position, symbol)
    winner = game.result(board)
    db.execute("INSERT INTO moves (game_id, ply, symbol, position) VALUES (?, ?, ?, ?)",
               (row["id"], 9 - row["board"].count(game.EMPTY) + 1, symbol, position))
    db.execute(
        "UPDATE games SET board = ?, turn = ?, winner = ?, "
        "finished_at = CASE WHEN ? IS NULL THEN NULL ELSE CURRENT_TIMESTAMP END "
        "WHERE id = ?",
        (board, game.other(symbol), winner, winner, row["id"]))
    return find_game(row["id"])


def play_bot(row):
    if row["mode"] == "bot" and row["winner"] is None and row["turn"] != row["human_symbol"]:
        apply_move(row, bot.choose_move(row["board"], row["turn"], row["difficulty"]))


@bp.get("/")
def index():
    return render_template("index.html")


@bp.post("/api/games")
def create_game():
    data = json_body()
    mode = data.get("mode")
    difficulty = human = None
    if mode == "bot":
        difficulty = data.get("difficulty")
        human = data.get("human_symbol", "X")
        if difficulty not in bot.DIFFICULTIES:
            abort(400, "difficulty phải là easy, medium hoặc hard")
        if human not in ("X", "O"):
            abort(400, "human_symbol phải là X hoặc O")
        name = clean_name(data.get("player_name"), "Người chơi")
        players = (name, "Bot") if human == "X" else ("Bot", name)
    elif mode == "pvp":
        players = (clean_name(data.get("player_x"), "Người chơi 1"),
                   clean_name(data.get("player_o"), "Người chơi 2"))
    else:
        abort(400, "mode phải là bot hoặc pvp")

    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    game_id = db.execute(
        "INSERT INTO games (mode, difficulty, human_symbol, player_x, player_o, owner) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (mode, difficulty, human, *players, session["username"])).lastrowid
    play_bot(find_game(game_id))  # bot cầm X thì đi trước
    db.execute("COMMIT")
    return jsonify(serialize(game_id)), 201


@bp.get("/api/games/<int:game_id>")
def get_game(game_id):
    check_player(find_game(game_id))
    return jsonify(serialize(game_id))


@bp.post("/api/games/<int:game_id>/moves")
def make_move(game_id):
    position = json_body().get("position")
    if type(position) is not int or not 0 <= position < 9:
        abort(400, "position phải là số nguyên từ 0 đến 8")

    db = get_db()
    db.execute("BEGIN IMMEDIATE")  # khóa ghi để hai request không đi trùng lượt
    row = find_game(game_id)
    check_player(row)
    if row["winner"] is not None:
        abort(409, "Ván đã kết thúc")
    if row["board"][position] != game.EMPTY:
        abort(409, "Ô này đã có người đánh")
    room = db.execute("SELECT * FROM rooms WHERE game_id = ?", (game_id,)).fetchone()
    if room is not None:  # ván online: chỉ đúng người, đúng lượt mới được đi
        if room["guest_token"] is None:
            abort(409, "Đang chờ đối thủ vào phòng")
        if seat(room) != row["turn"]:
            abort(403, "Chưa đến lượt của bạn")
    play_bot(apply_move(row, position))
    db.execute("COMMIT")
    return jsonify(serialize(game_id))



# ---------- Chơi online bằng mã phòng ----------
# Bỏ các ký tự dễ nhầm: 0/O, 1/I/L
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def find_room(code):
    room = get_db().execute("SELECT * FROM rooms WHERE code = ?", (code.upper(),)).fetchone()
    if room is None:
        abort(404, "Không tìm thấy phòng")
    return room


def seat(room):
    """Quân cờ (X/O) của người gửi request, xác định bằng token bí mật."""
    token = request.headers.get("X-Player-Token")
    if token and token == room["host_token"]:
        return room["host_symbol"]
    if token and token == room["guest_token"]:
        return game.other(room["host_symbol"])
    abort(403, "Bạn không ở trong phòng này")


def room_view(room, symbol):
    return {"code": room["code"], "symbol": symbol,
            "ready": room["guest_token"] is not None,
            "game": serialize(room["game_id"])}


def insert_online_game(player_x, player_o, owner, guest=None):
    return get_db().execute(
        "INSERT INTO games (mode, player_x, player_o, owner, guest) "
        "VALUES ('pvp', ?, ?, ?, ?)",
        (player_x, player_o, owner, guest)).lastrowid


@bp.post("/api/rooms")
def create_room():
    name = clean_name(json_body().get("name"), "Chủ phòng")
    token = secrets.token_urlsafe(16)
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    while db.execute("SELECT 1 FROM rooms WHERE code = ?", (code,)).fetchone():
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    game_id = insert_online_game(name, "Đang chờ…", session["username"])    
    db.execute("INSERT INTO rooms (code, game_id, host_token) VALUES (?, ?, ?)",
               (code, game_id, token))
    db.execute("COMMIT")
    return jsonify({**room_view(find_room(code), "X"), "token": token}), 201


@bp.post("/api/rooms/<code>/join")
def join_room(code):
    name = clean_name(json_body().get("name"), "Khách")
    token = secrets.token_urlsafe(16)
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    room = find_room(code)
    if room["guest_token"] is not None:
        abort(409, "Phòng đã đủ 2 người")
    db.execute("UPDATE rooms SET guest_token = ? WHERE code = ?", (token, room["code"]))
    db.execute("UPDATE games SET player_o = ?, guest = ? WHERE id = ?",
               (name, session["username"], room["game_id"]))    
    db.execute("COMMIT")
    return jsonify({**room_view(find_room(code), "O"), "token": token})


@bp.get("/api/rooms/<code>")
def get_room(code):
    room = find_room(code)
    return jsonify(room_view(room, seat(room)))


@bp.post("/api/rooms/<code>/rematch")
def rematch(code):
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    room = find_room(code)
    seat(room)
    old = find_game(room["game_id"])
    if old["winner"] is not None:  # người kia bấm trước thì không tạo thêm ván
        game_id = insert_online_game(old["player_o"], old["player_x"],  # đổi quân
            old["owner"], old["guest"])
        db.execute("UPDATE rooms SET game_id = ?, host_symbol = ? WHERE code = ?",
                   (game_id, game.other(room["host_symbol"]), room["code"]))
    db.execute("COMMIT")
    room = find_room(code)
    return jsonify(room_view(room, seat(room)))

@bp.get("/api/history")
def history():
    rows = get_db().execute(
        "SELECT id, mode, difficulty, player_x, player_o, winner, finished_at, "
        "ROW_NUMBER() OVER (ORDER BY finished_at, id) AS number "
        "FROM games WHERE winner IS NOT NULL AND (owner = ? OR guest = ?) "
        "AND id NOT IN (SELECT game_id FROM hidden_games WHERE username = ?) "
        "ORDER BY finished_at DESC, id DESC LIMIT 20",
        (session["username"], session["username"], session["username"]))
    return jsonify([dict(r) for r in rows])

@bp.post("/api/history/clear")
def clear_history():
    """Ẩn khỏi lịch sử của riêng mình; thống kê và lịch sử của đối thủ giữ nguyên."""
    json_body()
    user = session["username"]
    get_db().execute(
        "INSERT OR IGNORE INTO hidden_games (username, game_id) "
        "SELECT ?, id FROM games WHERE winner IS NOT NULL AND (owner = ? OR guest = ?)",
        (user, user, user))
    return jsonify([])

@bp.get("/api/stats")
def stats():
    db = get_db()
    user = session["username"]
    hidden = "AND id NOT IN (SELECT game_id FROM hidden_games WHERE username = ?) "
    bot_stats = {d: {"win": 0, "loss": 0, "draw": 0} for d in bot.DIFFICULTIES}
    for row in db.execute(
            "SELECT difficulty, human_symbol, winner, COUNT(*) AS n FROM games "
            "WHERE mode = 'bot' AND winner IS NOT NULL AND owner = ? " + hidden +
            "GROUP BY difficulty, human_symbol, winner", (user, user)):
        if row["winner"] == "draw":
            key = "draw"
        else:
            key = "win" if row["winner"] == row["human_symbol"] else "loss"
        bot_stats[row["difficulty"]][key] += row["n"]

    pvp = {"X": 0, "O": 0, "draw": 0}
    for row in db.execute(
            "SELECT winner, COUNT(*) AS n FROM games "
            "WHERE mode = 'pvp' AND winner IS NOT NULL AND (owner = ? OR guest = ?) " + hidden +
            "GROUP BY winner", (user, user, user)):
        pvp[row["winner"]] = row["n"]
    return jsonify({"bot": bot_stats, "pvp": pvp})