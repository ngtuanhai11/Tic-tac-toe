const $ = (id) => document.getElementById(id);
const LEVELS = { easy: "Dễ", medium: "Trung bình", hard: "Khó" };

let mode = "bot";
let level = "medium";
let current = null;      // ván đang hiển thị
let room = null;         // { code, token, symbol, ready } khi chơi online
let mySymbol = "X";      // quân của người chơi (bot) hoặc người chơi 1 (2 người)
let score = { a: 0, b: 0, draw: 0 };
let counted = new Set(); // id các ván đã tính tỉ số
let busy = false;
let version = 0;         // tăng khi đổi màn chơi, để bỏ qua phản hồi cũ
let replayTimer = null;

// Nhớ phòng online trong tab này để tải lại trang không mất chỗ
function saveRoom() {
  try {
    if (room) {
      const user = document.body.dataset.user;
      sessionStorage.setItem("room", JSON.stringify({ user, code: room.code, token: room.token }));
    } else sessionStorage.removeItem("room");
  } catch (e) {}
}

function savedRoom() {
  try {
    const saved = JSON.parse(sessionStorage.getItem("room"));
    return saved?.user === document.body.dataset.user ? saved : null;
  } catch (e) { return null; }
}

async function api(url, body) {
  const headers = {};
  if (room) headers["X-Player-Token"] = room.token;
  const options = { headers };
  if (body) {
    options.method = "POST";
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

async function run(task) {
  if (busy) return;
  busy = true;
  try { await task(); }
  catch (err) { $("status").textContent = err.message; }
  finally { busy = false; }
}

const cells = Array.from({ length: 9 }, (_, i) => {
  const cell = document.createElement("button");
  cell.setAttribute("aria-label", `Ô ${i + 1}`);
  cell.disabled = true;
  cell.addEventListener("click", () => run(async () => {
    const started = version;
    const game = await api(`/api/games/${current.id}/moves`, { position: i });
    if (started === version) show(game);
  }));
  $("board").append(cell);
  return cell;
});

function draw(board, winningLine, locked) {
  cells.forEach((cell, i) => {
    const mark = board[i] === "." ? "" : board[i];
    cell.textContent = mark;
    cell.className = mark;
    if (winningLine?.includes(i)) cell.classList.add("win");
    cell.disabled = locked || mark !== "";
  });
}

function statusText(game) {
  const name = (s) => (s === "X" ? game.player_x : game.player_o);
  if (game.winner === "draw") return "Hòa!";
  if (game.winner) return `${name(game.winner)} (${game.winner}) thắng!`;
  return `Lượt của ${name(game.turn)} (${game.turn})`;
}

function showScore() {
  const mine = current && (mySymbol === "X" ? current.player_x : current.player_o);
  const theirs = current && (mySymbol === "X" ? current.player_o : current.player_x);
  $("name-a").textContent = mine || "Bạn";
  $("name-b").textContent = theirs || "Đối thủ";
  $("score-a").textContent = score.a;
  $("score-b").textContent = score.b;
  $("score-draw").textContent = score.draw;
}

function show(game) {
  clearInterval(replayTimer);
  current = game;
  const waiting = room && !room.ready;
  const notMyTurn = room && game.turn !== room.symbol;
  draw(game.board, game.winning_line, Boolean(game.winner || waiting || notMyTurn));
  $("status").textContent = waiting ? "Đang chờ đối thủ vào phòng…" : statusText(game);
  if (game.winner && !counted.has(game.id)) {
    counted.add(game.id);
    const key = game.winner === "draw" ? "draw" : game.winner === mySymbol ? "a" : "b";
    score[key] += 1;
    refresh().catch(() => {});
  }
  $("again").textContent = game.winner ? "Chơi lại (đổi quân)" : "Ván mới";
  $("again").hidden = Boolean(room && !game.winner);
  showScore();
}

async function newGame() {
  const started = version;
  if (current?.winner) mySymbol = mySymbol === "X" ? "O" : "X"; // đổi lượt đi trước
  let body;
  if (mode === "bot") {
    body = { mode, difficulty: level, human_symbol: mySymbol, player_name: document.body.dataset.user };
  } else {
    const first = $("player-x").value || "Người chơi 1";
    const second = $("player-o").value || "Người chơi 2";
    body = { mode, player_x: mySymbol === "X" ? first : second,
             player_o: mySymbol === "X" ? second : first };
  }
  const game = await api("/api/games", body);
  if (started === version) show(game);
}

function reset() {
  version += 1;
  clearInterval(replayTimer);
  room = null;
    saveRoom();
  current = null;
  mySymbol = "X";
  score = { a: 0, b: 0, draw: 0 };
  counted = new Set();
  draw(".........", null, true);
  showScore();
  for (const b of $("modes").children) b.classList.toggle("active", b.dataset.mode === mode);
  for (const b of $("levels").children) b.classList.toggle("active", b.dataset.level === level);
  $("bot-options").hidden = mode !== "bot";
  $("pvp-options").hidden = mode !== "pvp";
  $("online-options").hidden = mode !== "online";
  $("room-info").hidden = true;
  $("again").hidden = mode === "online";
  $("again").textContent = "Ván mới";
  $("status").textContent = mode === "online" ? "Tạo phòng hoặc nhập mã để vào." : "";
}

// Đổi chế độ/độ khó thì bắt đầu ngay, kể cả khi request trước chưa xong
function start() {
  reset();
  if (mode !== "online") newGame().catch((err) => { $("status").textContent = err.message; });
}

function enterRoom(data) {
  room = { code: data.code, token: data.token || room.token,
           symbol: data.symbol, ready: data.ready };
  mySymbol = data.symbol;
    saveRoom();
  $("room-info").hidden = false;
  $("code-text").textContent = data.code;
  show(data.game);
}

// Hỏi server mỗi giây để thấy nước đi của đối thủ
async function poll() {
  if (room && !busy) {
    const started = version;
    try {
      const data = await api(`/api/rooms/${room.code}`);
      const changed = !current || data.game.id !== current.id ||
        data.game.board !== current.board || data.ready !== room.ready;
      if (started === version && !busy && changed) enterRoom(data);
    } catch (err) { $("status").textContent = err.message; }
  }
  setTimeout(poll, 1000);
}

async function replay(id, number) {
  if (room) throw new Error("Rời phòng online trước khi xem lại ván.");
  const game = await api(`/api/games/${id}`);
  clearInterval(replayTimer);
  current = null;
  $("again").hidden = false;
  const board = Array(9).fill(".");
  let step = 0;
  draw(board, null, true);
  $("status").textContent = `Đang xem lại ván #${number}…`;
  replayTimer = setInterval(() => {
    const move = game.moves[step++];
    board[move.position] = move.symbol;
    const done = step === game.moves.length;
    draw(board, done ? game.winning_line : null, true);
    if (done) {
      clearInterval(replayTimer);
      $("status").textContent = `Ván #${number}: ${statusText(game)}`;
    }
  }, 600);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function refresh() {
  const [stats, history] = await Promise.all([api("/api/stats"), api("/api/history")]);

  $("bot-stats").replaceChildren(...Object.entries(LEVELS).map(([key, label]) => {
    const row = document.createElement("tr");
    const { win, loss, draw } = stats.bot[key];
    const total = win + loss + draw;
    const rate = total ? `${Math.round((win / total) * 100)}%` : "–";
    for (const value of [label, win, loss, draw, rate]) {      row.insertCell().textContent = value;
    }
    return row;
  }));
  $("pvp-stats").textContent =
    `2 người: X thắng ${stats.pvp.X} · O thắng ${stats.pvp.O} · hòa ${stats.pvp.draw}`;

  $("history").replaceChildren(...history.map((g) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    const kind = g.mode === "bot" ? `Bot ${LEVELS[g.difficulty]}` : "2 người";
    const outcome = g.winner === "draw" ? "Hòa" : `${g.winner} thắng`;
    // textContent (không dùng innerHTML) để tên người chơi không chèn được mã HTML
    button.textContent = `#${g.number} · ${g.player_x} vs ${g.player_o} · ${kind} · ${outcome}`;
    button.addEventListener("click", () => run(() => replay(g.id, g.number)));
    item.append(button);
    return item;
  }));
}

$("modes").addEventListener("click", (e) => {
  if (e.target.dataset.mode) { mode = e.target.dataset.mode; start(); }
});
$("levels").addEventListener("click", (e) => {
  if (e.target.dataset.level) { level = e.target.dataset.level; start(); }
});
$("clear-history").addEventListener("click", () => run(async () => {
  if (!confirm("Xóa toàn bộ lịch sử và thống kê của bạn?")) return;
  await api("/api/history/clear", {});
  await refresh();
}));
$("again").addEventListener("click", () => run(async () => {
  if (!room) return newGame();
  enterRoom(await api(`/api/rooms/${room.code}/rematch`, {}));
}));
$("create-room").addEventListener("click", () => run(async () => {
  reset();
  enterRoom(await api("/api/rooms", { name: $("online-name").value }));
}));
$("join").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => {
    const code = $("room-code").value.trim();
    reset();
    enterRoom(await api(`/api/rooms/${encodeURIComponent(code)}/join`,
                        { name: $("online-name").value }));
  });
});
$("copy-link").addEventListener("click", async () => {
  const link = `${location.origin}/?room=${room.code}`;
  try {
    await navigator.clipboard.writeText(link);
    $("copy-link").textContent = "Đã sao chép!";
  } catch (e) {
    prompt("Sao chép link này:", link); // clipboard bị chặn khi không dùng https
  }
});

function showThemeLabel() {
  const dark = document.documentElement.dataset.theme === "dark";
  $("theme-toggle").textContent = dark ? "☀️ Sáng" : "🌙 Tối";
}
$("theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch (e) {}
  showThemeLabel();
});

showThemeLabel();
const invited = new URLSearchParams(location.search).get("room");
const saved = savedRoom();
if (saved && (!invited || invited.toUpperCase() === saved.code)) {
  mode = "online";
  reset();
  run(async () => {
    room = { code: saved.code, token: saved.token, ready: false };
    try { enterRoom(await api(`/api/rooms/${saved.code}`)); }
    catch (err) { room = null; throw err; }
  });
} else {
  if (invited) { mode = "online"; $("room-code").value = invited; }
  start();
}
refresh().catch(() => {});
poll();