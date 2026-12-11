#!/usr/bin/env python3
"""Generate a self-play game and save it as PGN.

    python tools/selfplay.py --movetime 100 --out docs/selfplay.pgn
"""

import argparse
import sys
import time
from pathlib import Path

import chess
import chess.pgn

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import Board  # noqa: E402
from engine.moves import move_uci  # noqa: E402
from engine.search import Searcher  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--movetime", type=int, default=100)
    parser.add_argument("--max-plies", type=int, default=200)
    parser.add_argument("--out", default=str(ROOT / "docs" / "selfplay.pgn"))
    args = parser.parse_args()

    board = Board()
    ref = chess.Board()
    game = chess.pgn.Game()
    game.headers["Event"] = "ScratchChess self-play"
    game.headers["White"] = "ScratchChess"
    game.headers["Black"] = "ScratchChess"
    game.headers["TimeControl"] = f"{args.movetime}ms/move"
    node = game
    searcher = Searcher(hash_entries=300_000)
    start = time.time()

    while not ref.is_game_over(claim_draw=True) and ref.ply() < args.max_plies:
        move, score, depth = searcher.search(
            board, 64, args.movetime / 1000.0)
        if move == 0:
            break
        text = move_uci(move)
        ref.push(chess.Move.from_uci(text))
        board.make(move)
        node = node.add_variation(chess.Move.from_uci(text))
        print(f"{ref.ply():3d}. {text}  ({depth} ply, {score:+d})", flush=True)

    game.headers["Result"] = ref.result()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(str(game) + "\n", encoding="utf-8")
    print()
    print("result:", ref.result(), "plies:", ref.ply(),
          "time: %.0fs" % (time.time() - start))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
