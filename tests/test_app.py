import pytest

from app import create_app
from app.bot import choose_move
from app.game import EMPTY_BOARD, empty_cells, other, place, result


@pytest.fixture
def client(tmp_path):
    return create_app(str(tmp_path / "test.db")).test_client()


def new_game(client, **body):
    return client.post("/api/games", json=body).get_json()


def move(client, game_id, position):
    return client.post(f"/api/games/{game_id}/moves", json={"position": position})


def test_result():
    assert result("XXX......") == "X"
    assert result("O..O..O..") == "O"
    assert result("XOXXOOOXX") == "draw"
    assert result(EMPTY_BOARD) is None


@pytest.mark.parametrize("level", ["medium", "hard"])
def test_bot_wins_then_blocks(level):
    assert choose_move("OO.XX....", "O", level) == 2  # thắng
    assert choose_move("XX..O....", "O", level) == 2  # chặn


@pytest.mark.parametrize("bot_symbol", ["X", "O"])
def test_hard_bot_never_loses(bot_symbol):
    """Duyệt mọi cách đánh của đối thủ."""
    def explore(board, turn):
        outcome = result(board)
        if outcome:
            assert outcome != other(bot_symbol)
            return
        moves = ([choose_move(board, turn, "hard")] if turn == bot_symbol
                 else empty_cells(board))
        for m in moves:
            explore(place(board, m, turn), other(turn))

    explore(EMPTY_BOARD, "X")


def test_pvp_flow_history_and_stats(client):
    game = new_game(client, mode="pvp", player_x="An", player_o="Bình")
    for position in (0, 3, 1, 4, 2):
        data = move(client, game["id"], position).get_json()
    assert data["winner"] == "X"
    assert data["winning_line"] == [0, 1, 2]
    assert len(data["moves"]) == 5
    assert move(client, game["id"], 8).status_code == 409
    assert client.get("/api/history").get_json()[0]["player_x"] == "An"
    assert client.get("/api/stats").get_json()["pvp"]["X"] == 1


@pytest.mark.parametrize("level", ["easy", "medium", "hard"])
def test_bot_replies(client, level):
    game = new_game(client, mode="bot", difficulty=level)
    assert move(client, game["id"], 0).get_json()["board"].count("O") == 1


def test_bot_moves_first_when_human_is_o(client):
    game = new_game(client, mode="bot", difficulty="easy", human_symbol="O")
    assert game["board"].count("X") == 1 and game["turn"] == "O"


def test_invalid_requests(client):
    assert client.post("/api/games", json={"mode": "x"}).status_code == 400
    assert client.post("/api/games", data="abc").status_code == 400
    game = new_game(client, mode="pvp")
    for bad in (9, -1, "1", True, None):
        assert move(client, game["id"], bad).status_code == 400
    move(client, game["id"], 0)
    assert move(client, game["id"], 0).status_code == 409
    assert move(client, 999, 0).status_code == 404
