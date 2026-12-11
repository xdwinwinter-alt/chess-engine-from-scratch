"""Universal Chess Interface (UCI) front end.

Run with ``python -m engine.uci`` or ``python uci.py``.
"""

import sys
import threading
import time

from .board import Board, START_FEN
from .movegen import generate_legal
from .moves import move_uci
from .perft import perft
from .search import MATE, MATE_BOUND, Searcher

NAME = "ScratchChess 1.0"
AUTHOR = "Ahmed Ayoub"


class Engine:
    def __init__(self):
        self.board = Board()
        self.searcher = Searcher()
        self.thread = None

    # ------------------------------------------------------------------ util

    def _apply_move(self, text: str) -> bool:
        for move in generate_legal(self.board):
            if move_uci(move) == text:
                self.board.make(move)
                return True
        return False

    def _set_position(self, tokens: list[str]) -> None:
        if not tokens:
            return
        if tokens[0] == "startpos":
            self.board.set_fen(START_FEN)
            rest = tokens[1:]
        elif tokens[0] == "fen":
            fen = " ".join(tokens[1:7])
            self.board.set_fen(fen)
            rest = tokens[7:]
        else:
            return
        if rest and rest[0] == "moves":
            for text in rest[1:]:
                if not self._apply_move(text):
                    break

    def _time_limit(self, tokens: list[str]) -> tuple[float | None, int | None, int]:
        time_limit = None
        node_limit = None
        max_depth = 64
        movetime = None
        wtime = btime = winc = binc = None
        movestogo = None

        i = 0
        while i < len(tokens):
            key = tokens[i]
            if key in ("wtime", "btime", "winc", "binc", "movestogo", "depth",
                       "nodes", "movetime"):
                value = int(tokens[i + 1])
                if key == "wtime":
                    wtime = value
                elif key == "btime":
                    btime = value
                elif key == "winc":
                    winc = value
                elif key == "binc":
                    binc = value
                elif key == "movestogo":
                    movestogo = value
                elif key == "depth":
                    max_depth = max(1, value)
                elif key == "nodes":
                    node_limit = value
                else:
                    movetime = value
                i += 2
            else:
                i += 1

        if movetime is not None:
            time_limit = max(0.01, movetime / 1000.0)
        elif wtime is not None or btime is not None:
            remaining = wtime if self.board.side == 0 else btime
            increment = winc if self.board.side == 0 else binc
            remaining = remaining or 0
            increment = increment or 0
            moves = movestogo or 30
            time_limit = remaining / 1000.0 / moves + 0.7 * increment / 1000.0
            time_limit = min(max(time_limit, 0.02), 3.0)
            time_limit = max(0.01, time_limit - 0.01)
        elif node_limit is None and max_depth >= 64 and "infinite" not in tokens:
            # A bare "go" would be infinite in strict UCI; keep it bounded.
            # "go infinite" is left unlimited and runs until "stop".
            time_limit = 1.0

        return time_limit, node_limit, max_depth

    # ------------------------------------------------------------------- run

    def _report(self, depth, score, nodes, elapsed, pv):
        if abs(score) > MATE_BOUND:
            moves = (MATE - abs(score) + 1) // 2
            mate_text = f"mate {moves if score > 0 else -moves}"
        else:
            mate_text = f"cp {score}"
        nps = int(nodes / elapsed) if elapsed > 0 else 0
        print(f"info depth {depth} seldepth {depth} score {mate_text} "
              f"nodes {nodes} nps {nps} time {int(elapsed * 1000)} "
              f"pv {' '.join(pv)}", flush=True)

    def _search_thread(self, time_limit, node_limit, max_depth):
        move, score, depth = self.searcher.search(
            self.board, max_depth, time_limit, node_limit, self._report)
        text = move_uci(move) if move else "0000"
        print(f"bestmove {text}", flush=True)

    def _start_search(self, time_limit, node_limit, max_depth):
        if self.thread is not None and self.thread.is_alive():
            self.searcher.stop = True
            self.thread.join(timeout=2.0)
        self.thread = threading.Thread(
            target=self._search_thread,
            args=(time_limit, node_limit, max_depth), daemon=True)
        self.thread.start()

    def run(self) -> None:
        for line in sys.stdin:
            parts = line.strip().split()
            if not parts:
                continue
            cmd = parts[0]

            if cmd == "uci":
                print(f"id name {NAME}")
                print(f"id author {AUTHOR}")
                print("option name Hash type spin default 64 min 1 max 1024")
                print("uciok", flush=True)
            elif cmd == "isready":
                print("readyok", flush=True)
            elif cmd == "setoption":
                if "Hash" in parts:
                    try:
                        value = int(parts[parts.index("value") + 1])
                        self.searcher.tt_limit = max(1000, value * 8192)
                    except (ValueError, IndexError):
                        pass
            elif cmd == "ucinewgame":
                self.searcher.clear()
                self.board.set_fen(START_FEN)
            elif cmd == "position":
                self._set_position(parts[1:])
            elif cmd == "go":
                time_limit, node_limit, max_depth = self._time_limit(parts[1:])
                self._start_search(time_limit, node_limit, max_depth)
            elif cmd == "stop":
                self.searcher.stop = True
                if self.thread is not None:
                    self.thread.join(timeout=5.0)
            elif cmd == "quit":
                self.searcher.stop = True
                break
            elif cmd == "d":
                print(self.board)
                print(self.board.fen(), flush=True)
            elif cmd == "perft":
                depth = int(parts[1]) if len(parts) > 1 else 1
                start = time.time()
                nodes = perft(self.board, depth)
                elapsed = time.time() - start
                print(f"perft {depth} nodes {nodes} time {int(elapsed * 1000)}")
                print(f"nps {int(nodes / elapsed) if elapsed else 0}", flush=True)


def main() -> None:
    Engine().run()


if __name__ == "__main__":
    main()
