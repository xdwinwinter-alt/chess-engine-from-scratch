#!/usr/bin/env python3
"""Correctness checks.

    python verify.py          # full check (perft to depth 5, mate tests, UCI)
    python verify.py --quick  # skip the deeper perft

Every expected perft value below is a published standard count.
"""

import subprocess
import sys
import time
from pathlib import Path

from engine import Board
from engine.movegen import generate_legal
from engine.perft import perft
from engine.search import MATE_BOUND, Searcher
from engine.moves import move_uci

ROOT = Path(__file__).resolve().parent

CASES = [
    ("startpos", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
     [None, 20, 400, 8902, 197281, 4865609]),
    ("kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
     [None, 48, 2039, 97862, 4085603]),
    ("position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
     [None, 14, 191, 2812, 43238]),
    ("position 4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
     [None, 6, 264, 9467, 422333]),
    ("position 5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
     [None, 44, 1486, 62379, 2103487]),
    ("position 6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
     [None, 46, 2079, 89890, 3894594]),
]

MATE_FENS = [
    "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",
    "8/8/8/8/8/5K2/6Q1/7k w - - 0 1",
    "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 1",
]

STALEMATE_FEN = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"

failures = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global failures
    if condition:
        print(f"  PASS  {name}")
    else:
        failures += 1
        print(f"  FAIL  {name} {detail}")


def run_perft(quick: bool) -> None:
    print("Perft (move generator correctness)")
    start = time.time()
    for name, fen, expected in CASES:
        board = Board(fen)
        max_depth = len(expected) - 1
        if quick:
            max_depth = min(max_depth, 3)
        for depth in range(1, max_depth + 1):
            got = perft(board, depth)
            want = expected[depth]
            check(f"{name} depth {depth}: {got}", got == want,
                  f"(expected {want})")
    print(f"  perft time: {time.time() - start:.1f}s")


def run_mates() -> None:
    print("Forced mates and stalemate")
    for fen in MATE_FENS:
        board = Board(fen)
        searcher = Searcher(hash_entries=100_000)
        move, score, depth = searcher.search(board, max_depth=4, time_limit=5.0)
        ok = move != 0 and score > MATE_BOUND
        if ok:
            board.make(move)
            opponent_has_moves = bool(generate_legal(board))
            in_check = board.in_check(board.side)
            ok = in_check and not opponent_has_moves
            board.unmake()
        check(f"mate found: {fen}", ok,
              f"(move {move_uci(move) if move else 'none'}, score {score})")

    board = Board(STALEMATE_FEN)
    searcher = Searcher(hash_entries=100_000)
    move, score, depth = searcher.search(board, max_depth=4, time_limit=5.0)
    check("stalemate scored as draw", move == 0 and score == 0,
          f"(move {move}, score {score})")


def run_uci() -> None:
    print("UCI protocol smoke test")
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "uci.py")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
        cwd=str(ROOT),
    )

    def send(text: str) -> None:
        proc.stdin.write(text + "\n")
        proc.stdin.flush()

    def read_until(prefix: str, limit: int = 30) -> str:
        for _ in range(limit):
            line = proc.stdout.readline().strip()
            if line.startswith(prefix):
                return line
            if not line:
                break
        return ""

    try:
        send("uci")
        check("uciok", read_until("uciok") != "")
        send("isready")
        check("readyok", read_until("readyok") != "")
        send("position fen 7k/5Q2/6K1/8/8/8/8/8 w - - 0 1")
        send("go depth 3")
        best = read_until("bestmove")
        check(f"bestmove {best}", best.startswith("bestmove") and
              best.split()[1] in ("f7f8", "f7g7"))
        send("position fen 7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
        send("go depth 3")
        best = read_until("bestmove")
        check(f"stalemate bestmove {best}", best.strip() == "bestmove 0000")
        send("quit")
    finally:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def main() -> int:
    quick = "--quick" in sys.argv
    start = time.time()
    run_perft(quick)
    run_mates()
    run_uci()
    print()
    if failures:
        print(f"{failures} check(s) FAILED")
        return 1
    print(f"all checks passed in {time.time() - start:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
