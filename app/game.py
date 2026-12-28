"""Luật chơi Tic-tac-toe. Bàn cờ là chuỗi 9 ký tự: 'X', 'O' hoặc '.' (ô trống)."""

EMPTY = "."
EMPTY_BOARD = EMPTY * 9

WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # hàng ngang
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # hàng dọc
    (0, 4, 8), (2, 4, 6),             # đường chéo
)


def other(symbol):
    return "O" if symbol == "X" else "X"


def empty_cells(board):
    return [i for i, c in enumerate(board) if c == EMPTY]


def place(board, position, symbol):
    if not 0 <= position < 9 or board[position] != EMPTY:
        raise ValueError("Nước đi không hợp lệ")
    return board[:position] + symbol + board[position + 1:]


def winning_line(board):
    for line in WIN_LINES:
        a, b, c = line
        if board[a] != EMPTY and board[a] == board[b] == board[c]:
            return list(line)
    return None


def result(board):
    """Trả về 'X', 'O', 'draw' hoặc None nếu ván chưa kết thúc."""
    line = winning_line(board)
    if line:
        return board[line[0]]
    return None if EMPTY in board else "draw"
