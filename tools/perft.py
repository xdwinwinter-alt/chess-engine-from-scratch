#!/usr/bin/env python3
"""Perft runner with optional divide output.

    python tools/perft.py --depth 5
    python tools/perft.py --fen "..." --depth 4 --divide
"""

import argparse
import time

from engine import Board, START_FEN
from engine.perft import divide, perft


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fen", default=START_FEN)
    parser.add_argument("--depth", type=int, default=5)
    parser.add_argument("--divide", action="store_true")
    args = parser.parse_args()

    board = Board(args.fen)
    start = time.time()
    if args.divide:
        rows = divide(board, args.depth)
        for move, count in rows:
            print(f"{move}: {count}")
        total = sum(count for _, count in rows)
    else:
        total = perft(board, args.depth)
    elapsed = time.time() - start
    print()
    print(f"depth {args.depth}  nodes {total}  time {elapsed:.2f}s  "
          f"nps {total / elapsed:,.0f}" if elapsed else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
