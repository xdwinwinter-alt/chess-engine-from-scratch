#!/usr/bin/env python3
"""Measure search speed on a fixed middlegame position.

    python bench.py --depth 8
"""

import argparse
import time

from engine import Board
from engine.moves import move_uci
from engine.search import Searcher

BENCH_FEN = "r1bq1rk1/pp2ppbp/2np1np1/8/3NP3/2N1BP2/PPPQ2PP/R3KB1R w KQ - 0 9"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--depth", type=int, default=8)
    parser.add_argument("--fen", default=BENCH_FEN)
    args = parser.parse_args()

    board = Board(args.fen)
    searcher = Searcher(hash_entries=300_000)
    start = time.time()
    move, score, depth = searcher.search(board, max_depth=args.depth,
                                         time_limit=120.0)
    elapsed = time.time() - start
    nps = searcher.nodes / elapsed if elapsed else 0
    print(f"best {move_uci(move) if move else 'none'}  score {score}  "
          f"depth {depth}")
    print(f"nodes {searcher.nodes}  time {elapsed:.2f}s  nps {nps:,.0f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
