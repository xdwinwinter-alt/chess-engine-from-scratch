#!/usr/bin/env python3
"""Run a tactical EPD suite (default: WAC, 300 positions).

Each position has a ``bm`` (best move) in SAN. We score a hit only when the
engine's chosen move is exactly that move, which is the strict convention used
by engine test suites.

    python tools/tactics.py --epd wac.epd --time 1.0

Download WAC from https://wannabe.guru.org/scott/hobbies/chess/WAC.EPD
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import Board  # noqa: E402
from engine.moves import move_uci  # noqa: E402
from engine.search import Searcher  # noqa: E402

BM_RE = re.compile(r"\bbm\s+([^;]+);")


def load_epd(path: Path):
    cases = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = BM_RE.search(line)
        if not match:
            continue
        fen = " ".join(line.split()[:4])
        cases.append((fen, match.group(1).strip()))
    return cases


def _run_case(task):
    index, fen, bm, time_limit, depth = task
    try:
        ref = chess.Board(fen)
        expected = ref.parse_san(bm.split()[0]).uci()
    except (ValueError, chess.IllegalMoveError, chess.InvalidMoveError):
        return None
    board = Board(fen)
    searcher = Searcher(hash_entries=300_000)
    if depth:
        move, score, reached = searcher.search(board, depth)
    else:
        move, score, reached = searcher.search(board, 64, time_limit)
    return {
        "id": index, "fen": fen, "best": bm, "expected": expected,
        "got": move_uci(move) if move else "0000", "score": score,
        "depth": reached,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epd", default=str(ROOT / "wac.epd"))
    parser.add_argument("--time", type=float, default=1.0,
                        help="seconds per position")
    parser.add_argument("--depth", type=int, default=0,
                        help="if > 0, fixed depth instead of time")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    path = Path(args.epd)
    if not path.exists():
        print(f"missing {path}; download WAC first")
        return 2

    cases = load_epd(path)
    if args.limit:
        cases = cases[: args.limit]

    tasks = [(i, fen, bm, args.time, args.depth)
             for i, (fen, bm) in enumerate(cases, 1)]
    solved = 0
    played = 0
    misses = []
    depths = []
    start = time.time()

    if args.workers > 1:
        from multiprocessing import Pool
        with Pool(args.workers) as pool:
            results = pool.imap_unordered(_run_case, tasks, chunksize=1)
            for done, result in enumerate(results, 1):
                if result is None:
                    continue
                played += 1
                depths.append(result["depth"])
                if result["got"] == result["expected"]:
                    solved += 1
                else:
                    misses.append(result)
                if done % 25 == 0:
                    print(f"  {done}/{len(tasks)}  solved {solved}/{played}",
                          flush=True)
    else:
        for task in tasks:
            result = _run_case(task)
            if result is None:
                continue
            played += 1
            depths.append(result["depth"])
            if result["got"] == result["expected"]:
                solved += 1
            else:
                misses.append(result)
            if task[0] % 25 == 0:
                print(f"  {task[0]}/{len(tasks)}  solved {solved}/{played}",
                      flush=True)

    elapsed = time.time() - start
    pct = 100.0 * solved / played if played else 0.0
    summary = {
        "suite": path.name,
        "positions": played,
        "solved": solved,
        "percent": round(pct, 2),
        "time_per_move": args.time if not args.depth else None,
        "depth": args.depth or None,
        "avg_depth": round(sum(depths) / len(depths), 2) if depths else None,
        "elapsed_seconds": round(elapsed, 1),
        "misses": misses,
    }
    print()
    print(f"{solved}/{played} solved = {pct:.2f}%  ({elapsed:.1f}s total)")
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
