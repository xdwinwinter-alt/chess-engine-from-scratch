#!/usr/bin/env python3
"""Cross-check move generation against python-chess on random positions.

    python tools/crosscheck.py --games 80 --plies 120

Both engines are stepped with the same move sequence (chosen from the legal
moves python-chess computes) and the two legal-move sets are compared at every
position. Any disagreement is printed with the FEN and the offending move.
"""

import argparse
import random
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import Board  # noqa: E402
from engine.movegen import generate_legal  # noqa: E402
from engine.moves import move_uci  # noqa: E402

SEEDS = [
    chess.STARTING_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
    "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
    "8/8/8/8/k1p4R/8/3P4/3K4 b - - 0 1",
    "4k3/8/8/8/8/8/8/4K2R w K - 0 1",
    "r3k3/8/8/8/8/8/8/4K3 b q - 0 1",
    "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=80)
    parser.add_argument("--plies", type=int, default=120)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    random.seed(args.seed)
    checked = 0
    mismatches = 0

    for game in range(args.games):
        fen = SEEDS[game % len(SEEDS)]
        ref = chess.Board(fen)
        board = Board(fen)

        for _ in range(args.plies):
            moves = generate_legal(board)
            want = {move.uci() for move in ref.legal_moves}
            got = {move_uci(move) for move in moves}
            checked += 1
            if want != got:
                mismatches += 1
                print(f"MISMATCH {board.fen()}")
                print("  missing:", sorted(want - got)[:10])
                print("  extra:  ", sorted(got - want)[:10])
                break

            if not want:
                break
            text = random.choice(sorted(want))
            ref.push_uci(text)
            board.make(next(m for m in moves if move_uci(m) == text))

    print(f"{checked} positions compared, {mismatches} mismatched")
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
