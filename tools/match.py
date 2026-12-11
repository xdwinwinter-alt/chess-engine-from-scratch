#!/usr/bin/env python3
"""Play a match between two UCI engines using python-chess as the referee.

Example (our engine vs Stockfish limited to Skill Level 0):

    python tools/match.py --games 20 --movetime 100 \
        --engine-b "C:/path/to/stockfish.exe" \
        --b-option "Skill Level=0" --b-option "Threads=1"

The referee is independent of our engine: python-chess validates every move
and decides checkmate, stalemate, repetition and the fifty-move rule.
"""

import argparse
import json
import math
import queue
import random
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent


def default_engine_command() -> str:
    """Path to a Python that can be launched with redirected stdin.

    The Microsoft Store alias in sys.executable re-launches itself and loses
    the pipes, so fall back to the ``py`` launcher there.
    """
    exe = sys.executable
    if "WindowsApps" in exe:
        return "py uci.py"
    return f'"{exe}" uci.py'

OPENINGS = [
    ["e2e4", "e7e5"],
    ["e2e4", "c7c5"],
    ["e2e4", "e7e6"],
    ["e2e4", "c7c6"],
    ["d2d4", "d7d5"],
    ["d2d4", "g8f6"],
    ["c2c4", "e7e5"],
    ["g1f3", "d7d5"],
    ["e2e4", "d7d6"],
    ["d2d4", "e7e6"],
]


class UCIEngine:
    def __init__(self, command: str, name: str, options: list[str]):
        self.name = name
        if Path(command).is_file():
            argv = [command]
        else:
            # posix=False keeps Windows backslashes intact; quotes are stripped.
            argv = [part.strip('"') for part in shlex.split(command, posix=False)]
        self.proc = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
            cwd=str(ROOT),
        )
        self.lines: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()
        self.send("uci")
        self._wait_for("uciok", 15.0)
        for option in options:
            key, _, value = option.partition("=")
            self.send(f"setoption name {key.strip()} value {value.strip()}")
        self.send("isready")
        self._wait_for("readyok", 15.0)

    def _reader(self):
        for line in self.proc.stdout:
            self.lines.put(line.strip())

    def send(self, text: str):
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()

    def _wait_for(self, prefix: str, timeout: float) -> str:
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TimeoutError(f"{self.name}: timed out waiting for {prefix}")
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError(f"{self.name}: timed out waiting for {prefix}")
            if line.startswith(prefix):
                return line

    def bestmove(self, board: chess.Board, movetime_ms: int) -> str:
        moves = " ".join(move.uci() for move in board.move_stack)
        position = "position startpos"
        if moves:
            position += f" moves {moves}"
        self.send(position)
        self.send(f"go movetime {movetime_ms}")
        line = self._wait_for("bestmove", movetime_ms / 1000.0 + 15.0)
        return line.split()[1]

    def quit(self):
        try:
            self.send("quit")
            self.proc.wait(timeout=3)
        except Exception:
            self.proc.kill()


def elo_from_score(score: float) -> float | None:
    if score <= 0.0 or score >= 1.0:
        return None
    return -400.0 * math.log10(1.0 / score - 1.0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-a", default=default_engine_command())
    parser.add_argument("--engine-b", required=True)
    parser.add_argument("--name-a", default="ScratchChess")
    parser.add_argument("--name-b", default="Opponent")
    parser.add_argument("--a-option", action="append", default=[])
    parser.add_argument("--b-option", action="append", default=[])
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--movetime", type=int, default=100)
    parser.add_argument("--max-plies", type=int, default=260)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    random.seed(args.seed)
    match_start = time.time()
    a_wins = b_wins = draws = 0
    games = []

    engine_a = UCIEngine(args.engine_a, args.name_a, args.a_option)
    engine_b = UCIEngine(args.engine_b, args.name_b, args.b_option)

    try:
        for game_no in range(1, args.games + 1):
            board = chess.Board()
            for move_text in random.choice(OPENINGS):
                board.push(chess.Move.from_uci(move_text))

            engines = {chess.WHITE: engine_a, chess.BLACK: engine_b}
            if game_no % 2 == 0:
                engines = {chess.WHITE: engine_b, chess.BLACK: engine_a}
            result = None
            reason = ""

            while board.ply() < args.max_plies:
                if board.is_game_over(claim_draw=True):
                    break
                engine = engines[board.turn]
                text = engine.bestmove(board, args.movetime)
                try:
                    move = chess.Move.from_uci(text)
                except ValueError:
                    move = None
                if move is None or move not in board.legal_moves:
                    result = "0-1" if board.turn == chess.WHITE else "1-0"
                    reason = f"illegal move {text}"
                    break
                board.push(move)

            if result is None:
                if board.is_checkmate():
                    result = "1-0" if board.turn == chess.BLACK else "0-1"
                    reason = "checkmate"
                elif board.is_game_over(claim_draw=True):
                    result = "1/2-1/2"
                    reason = "draw"
                else:
                    result = "1/2-1/2"
                    reason = f"adjudicated at {board.ply()} plies"

            a_white = game_no % 2 == 1
            if result == "1/2-1/2":
                draws += 1
                a_points = 0.5
            elif (result == "1-0") == a_white:
                a_wins += 1
                a_points = 1.0
            else:
                b_wins += 1
                a_points = 0.0

            games.append({"game": game_no, "result": result, "reason": reason,
                          "a_color": "white" if a_white else "black",
                          "plies": board.ply()})
            print(f"game {game_no:3d}/{args.games}: {result:7s} "
                  f"({reason}, {board.ply()} plies)  "
                  f"A +{a_wins} ={draws} -{b_wins}", flush=True)
    finally:
        engine_a.quit()
        engine_b.quit()

    total = a_wins + b_wins + draws
    points = a_wins + 0.5 * draws
    score = points / total if total else 0.0
    elo = elo_from_score(score)
    elapsed = time.time() - match_start

    print()
    print(f"{args.name_a} scored {points:g}/{total} = {score:.3f} "
          f"against {args.name_b}")
    if elo is not None:
        print(f"implied Elo difference: {elo:+.0f}")
    else:
        print("implied Elo difference: not defined (perfect score)")
    print(f"time: {elapsed:.0f}s, movetime: {args.movetime}ms")

    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({
            "engine_a": args.name_a, "engine_b": args.name_b,
            "games": total, "a_wins": a_wins, "b_wins": b_wins,
            "draws": draws, "score": round(score, 4),
            "elo_diff": None if elo is None else round(elo, 1),
            "movetime_ms": args.movetime, "results": games,
        }, indent=2), encoding="utf-8")
        print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

