"""Bot với 3 mức độ: easy, medium, hard."""
import random
from functools import lru_cache

from .game import empty_cells, other, place, result

DIFFICULTIES = ("easy", "medium", "hard")


def easy_move(board, symbol):
    """Đánh ngẫu nhiên vào một ô trống."""
    return random.choice(empty_cells(board))


def medium_move(board, symbol):
    """Thắng nếu được, chặn nếu cần, còn lại ưu tiên ô giữa hoặc ngẫu nhiên."""
    for player in (symbol, other(symbol)):  # thử thắng trước, rồi mới chặn
        for i in empty_cells(board):
            if result(place(board, i, player)) == player:
                return i
    if 4 in empty_cells(board) and random.random() < 0.5:
        return 4
    return easy_move(board, symbol)


@lru_cache(maxsize=None)
def minimax(board, turn):
    """Điểm của thế cờ theo góc nhìn người sắp đi (negamax).

    Dương là thắng, âm là thua, 0 là hòa. Thắng càng sớm điểm càng cao.
    """
    outcome = result(board)
    if outcome == "draw":
        return 0
    if outcome is not None:  # người vừa đi đã thắng
        return -(1 + len(empty_cells(board)))
    return max(-minimax(place(board, i, turn), other(turn))
               for i in empty_cells(board))


def hard_move(board, symbol):
    """Minimax: luôn chọn nước tối ưu nên không thể bị đánh bại."""
    scores = {i: -minimax(place(board, i, symbol), other(symbol))
              for i in empty_cells(board)}
    best = max(scores.values())
    return random.choice([i for i, s in scores.items() if s == best])


_STRATEGIES = {"easy": easy_move, "medium": medium_move, "hard": hard_move}


def choose_move(board, symbol, difficulty):
    return _STRATEGIES[difficulty](board, symbol)
