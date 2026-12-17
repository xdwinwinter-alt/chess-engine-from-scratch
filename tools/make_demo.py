#!/usr/bin/env python3
"""Turn a PGN into a self-contained HTML replay page.

    python tools/make_demo.py --pgn docs/selfplay.pgn --out docs/demo.html
"""

import argparse
import json
from pathlib import Path

import chess
import chess.pgn


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pgn", default="docs/selfplay.pgn")
    parser.add_argument("--out", default="docs/demo.html")
    parser.add_argument("--title", default="ScratchChess — self-play replay")
    args = parser.parse_args()

    game = chess.pgn.read_game(Path(args.pgn).open(encoding="utf-8"))
    if game is None:
        raise SystemExit("no game in PGN")

    board = game.board()
    # frames[k] is the position after k plies and the move that led to it.
    frames = [{"fen": board.fen(), "from": None, "to": None,
               "uci": None, "san": None}]
    for move in game.mainline_moves():
        frame = {
            "from": chess.square_name(move.from_square),
            "to": chess.square_name(move.to_square),
            "uci": move.uci(),
            "san": board.san(move),
        }
        board.push(move)
        frame["fen"] = board.fen()
        frames.append(frame)

    data = {
        "title": args.title,
        "result": game.headers.get("Result", "*"),
        "white": game.headers.get("White", "?"),
        "black": game.headers.get("Black", "?"),
        "frames": frames,
    }

    html = TEMPLATE.replace("__DATA__", json.dumps(data))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({len(frames) - 1} plies)")
    return 0


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ScratchChess replay</title>
<style>
  :root { color-scheme: light; }
  body { margin: 0; font-family: "Segoe UI", system-ui, sans-serif;
         background: #f6f4ef; color: #1b1b1b; }
  header { max-width: 1040px; margin: 0 auto; padding: 28px 20px 8px; }
  h1 { margin: 0 0 6px; font-size: 26px; }
  .sub { color: #666; font-size: 14px; }
  .wrap { max-width: 1040px; margin: 0 auto; padding: 16px 20px 48px;
          display: grid; grid-template-columns: 480px 1fr; gap: 32px; }
  @media (max-width: 880px) { .wrap { grid-template-columns: 1fr; } }
  #board { width: 480px; height: 480px; display: grid;
           grid-template-columns: repeat(8, 1fr); border-radius: 10px;
           overflow: hidden; box-shadow: 0 8px 28px rgba(0,0,0,.18); }
  .sq { display: flex; align-items: center; justify-content: center;
        font-size: 40px; line-height: 1; user-select: none; }
  .light { background: #f0d9b5; } .dark { background: #b58863; }
  .hi { box-shadow: inset 0 0 0 4px rgba(47,109,181,.65); }
  .white { color: #fff; text-shadow: 0 0 1px #000, 0 1px 2px #000; }
  .black { color: #161616; text-shadow: 0 1px 1px rgba(255,255,255,.35); }
  .panel { background: #fff; border-radius: 12px; padding: 18px;
           box-shadow: 0 4px 18px rgba(0,0,0,.08); }
  .status { font-size: 15px; margin-bottom: 12px; }
  .status b { font-weight: 600; }
  .controls { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
  button { border: 1px solid #d5d2ca; background: #fff; border-radius: 8px;
           padding: 8px 12px; font: inherit; cursor: pointer; }
  button:hover { background: #f1efe8; }
  #moves { height: 330px; overflow: auto; margin: 0; padding: 0;
           list-style: none; display: grid;
           grid-template-columns: repeat(2, 1fr); gap: 2px 12px;
           font-variant-numeric: tabular-nums; }
  #moves li { padding: 3px 6px; border-radius: 5px; cursor: pointer;
              font-size: 14px; }
  #moves li:hover { background: #f1efe8; }
  #moves li.on { background: #dce8f7; }
  .num { color: #999; display: inline-block; width: 34px; }
</style>
</head>
<body>
<header>
  <h1 id="title"></h1>
  <div class="sub" id="sub"></div>
</header>
<div class="wrap">
  <div id="board"></div>
  <div class="panel">
    <div class="status" id="status"></div>
    <div class="controls">
      <button id="first">⏮ first</button>
      <button id="prev">◀ prev</button>
      <button id="play">▶ play</button>
      <button id="next">next ▶</button>
      <button id="last">last ⏭</button>
    </div>
    <ol id="moves"></ol>
  </div>
</div>
<script>
const data = __DATA__;
const glyph = {p:"♟",n:"♞",b:"♝",r:"♜",q:"♛",k:"♚",
               P:"♙",N:"♘",B:"♗",R:"♖",Q:"♕",K:"♔"};
const files = "abcdefgh";
let index = 0, timer = null;

function parseFen(fen) {
  const board = [];
  const rows = fen.split(" ")[0].split("/");
  for (const row of rows) {
    for (const ch of row) {
      if (/\d/.test(ch)) for (let i = 0; i < +ch; i++) board.push(null);
      else board.push(ch);
    }
  }
  return board;
}

function render() {
  const frame = data.frames[index];
  const board = parseFen(frame.fen);
  const root = document.getElementById("board");
  root.innerHTML = "";
  for (let r = 0; r < 8; r++) {
    for (let f = 0; f < 8; f++) {
      const sq = files[f] + (8 - r);
      const piece = board[r * 8 + f];
      const div = document.createElement("div");
      div.className = "sq " + ((r + f) % 2 === 0 ? "light" : "dark");
      if (frame.from === sq || frame.to === sq) div.classList.add("hi");
      if (piece) {
        div.textContent = glyph[piece];
        div.classList.add(piece === piece.toUpperCase() ? "white" : "black");
      }
      root.appendChild(div);
    }
  }
  const total = data.frames.length - 1;
  document.getElementById("status").innerHTML =
    `<b>${index}</b> / ${total} plies &nbsp; · &nbsp; result <b>${data.result}</b>` +
    (frame.san ? ` &nbsp; · &nbsp; last move <b>${frame.san}</b>` : "");
  document.querySelectorAll("#moves li").forEach((li, i) => {
    li.classList.toggle("on", i === index - 1);
  });
  const on = document.querySelector("#moves li.on");
  if (on) on.scrollIntoView({block: "nearest"});
}

function buildMoves() {
  const list = document.getElementById("moves");
  for (let i = 1; i < data.frames.length; i++) {
    const f = data.frames[i];
    const li = document.createElement("li");
    const number = i % 2 === 1 ? (i + 1) / 2 + "." : "";
    li.innerHTML = `<span class="num">${number}</span>${f.san}`;
    li.onclick = () => { stop(); index = i; render(); };
    list.appendChild(li);
  }
}

function stop() {
  if (timer) { clearInterval(timer); timer = null; }
  document.getElementById("play").textContent = "▶ play";
}

function play() {
  if (timer) { stop(); return; }
  if (index >= data.frames.length - 1) index = 0;
  document.getElementById("play").textContent = "❚❚ pause";
  timer = setInterval(() => {
    if (index >= data.frames.length - 1) { stop(); return; }
    index++;
    render();
  }, 700);
}

document.getElementById("title").textContent = data.title;
document.getElementById("sub").textContent =
  `${data.white} vs ${data.black} — every move chosen by the engine`;
document.getElementById("first").onclick = () => { stop(); index = 0; render(); };
document.getElementById("prev").onclick = () => { stop(); index = Math.max(0, index - 1); render(); };
document.getElementById("next").onclick = () => { stop(); index = Math.min(data.frames.length - 1, index + 1); render(); };
document.getElementById("last").onclick = () => { stop(); index = data.frames.length - 1; render(); };
document.getElementById("play").onclick = play;
document.addEventListener("keydown", (e) => {
  if (e.key === "ArrowLeft") document.getElementById("prev").click();
  if (e.key === "ArrowRight") document.getElementById("next").click();
  if (e.key === " ") { e.preventDefault(); document.getElementById("play").click(); }
});
buildMoves();
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
