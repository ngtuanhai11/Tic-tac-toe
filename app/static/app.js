const $ = (id) => document.getElementById(id);
const LEVELS = { easy: "Dễ", medium: "Trung bình", hard: "Khó" };
let current = null;   // ván đang chơi
let busy = false;     // chặn bấm liên tiếp khi đang chờ server
let replayTimer = null;

async function api(url, body) {
  const options = body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

const cells = Array.from({ length: 9 }, (_, i) => {
  const cell = document.createElement("button");
  cell.setAttribute("aria-label", `Ô ${i + 1}`);
  cell.disabled = true;
  cell.addEventListener("click", () => run(async () => {
    render(await api(`/api/games/${current.id}/moves`, { position: i }));
    if (current.winner) await refresh();
  }));
  $("board").append(cell);
  return cell;
});

async function run(task) {
  if (busy) return;
  busy = true;
  try { await task(); }
  catch (err) { $("status").textContent = err.message; }
  finally { busy = false; }
}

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

function render(game) {
  clearInterval(replayTimer);
  current = game;
  draw(game.board, game.winning_line, Boolean(game.winner));
  $("status").textContent = statusText(game);
}

async function replay(id) {
  const game = await api(`/api/games/${id}`);
  clearInterval(replayTimer);
  current = null;
  const board = Array(9).fill(".");
  let step = 0;
  draw(board, null, true);
  $("status").textContent = `Đang xem lại ván #${id}…`;
  replayTimer = setInterval(() => {
    const move = game.moves[step++];
    board[move.position] = move.symbol;
    const done = step === game.moves.length;
    draw(board, done ? game.winning_line : null, true);
    if (done) {
      clearInterval(replayTimer);
      $("status").textContent = `Ván #${id}: ${statusText(game)}`;
    }
  }, 600);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function refresh() {
  const [stats, history] = await Promise.all([api("/api/stats"), api("/api/history")]);

  $("bot-stats").replaceChildren(...Object.entries(LEVELS).map(([key, label]) => {
    const row = document.createElement("tr");
    for (const value of [label, stats.bot[key].win, stats.bot[key].loss, stats.bot[key].draw]) {
      row.insertCell().textContent = value;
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
    button.textContent = `#${g.id} · ${g.player_x} vs ${g.player_o} · ${kind} · ${outcome}`;
    button.addEventListener("click", () => run(() => replay(g.id)));
    item.append(button);
    return item;
  }));
}

$("mode").addEventListener("change", () => {
  const isBot = $("mode").value === "bot";
  $("bot-options").hidden = !isBot;
  $("pvp-options").hidden = isBot;
});

$("setup").addEventListener("submit", (event) => {
  event.preventDefault();
  run(async () => {
    const body = $("mode").value === "bot"
      ? { mode: "bot", difficulty: $("difficulty").value,
          human_symbol: $("symbol").value, player_name: $("player-name").value }
      : { mode: "pvp", player_x: $("player-x").value, player_o: $("player-o").value };
    render(await api("/api/games", body));
  });
});

function showThemeLabel() {
  const dark = document.documentElement.dataset.theme === "dark";
  $("theme-toggle").textContent = dark ? "☀️ Sáng" : "🌙 Tối";
}

$("theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch (e) {}  // nhớ lựa chọn
  showThemeLabel();
});

showThemeLabel();
run(refresh);
