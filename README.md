# Tic-tac-toe Web

Game Tic-tac-toe trên web: backend Python (Flask), database SQLite, giao diện HTML/CSS/JS thuần.

## Tính năng
- Chơi với bot, 3 mức độ:
  - **Dễ**: đánh ngẫu nhiên.
  - **Trung bình**: thắng nếu được, chặn nếu cần, còn lại ưu tiên ô giữa hoặc ngẫu nhiên.
  - **Khó**: thuật toán Minimax, không thể bị đánh bại.
- Chơi 2 người trên cùng một máy.
- Lưu ván và từng nước đi; xem lịch sử, xem lại ván, thống kê.

## Cài đặt và chạy
    python -m venv .venv
    .venv\Scripts\activate          # Windows
    source .venv/bin/activate       # macOS / Linux
    pip install -r requirements.txt
    python run.py

Mở http://127.0.0.1:5000. Database tự tạo tại `instance/tictactoe.db`.

## Kiểm thử
    python -m pytest

## Cấu trúc
    app/__init__.py   khởi tạo Flask
    app/game.py       luật chơi
    app/bot.py        3 mức độ bot
    app/db.py         schema SQLite
    app/routes.py     REST API
    app/templates/    HTML
    app/static/       CSS, JavaScript
    tests/            kiểm thử

## API
| Phương thức | Đường dẫn | Chức năng |
|---|---|---|
| POST | /api/games | Tạo ván: `{"mode":"bot","difficulty":"hard","human_symbol":"X","player_name":"Hải"}` hoặc `{"mode":"pvp","player_x":"A","player_o":"B"}` |
| GET | /api/games/<id> | Xem ván và các nước đi |
| POST | /api/games/<id>/moves | Đi một nước: `{"position": 0..8}` |
| GET | /api/history | 20 ván đã kết thúc gần nhất |
| GET | /api/stats | Thống kê |

## Database
- `games`: chế độ, độ khó, người chơi, bàn cờ, lượt, người thắng, thời gian.
- `moves`: từng nước đi của mỗi ván (`game_id`, `ply`, `symbol`, `position`).

## Giới hạn
Dùng server phát triển của Flask, chạy trên máy cá nhân. Chưa có đăng nhập và chưa chơi online 2 máy.
