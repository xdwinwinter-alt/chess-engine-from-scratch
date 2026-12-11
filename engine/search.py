"""Negamax alpha-beta search with a transposition table."""

import os
import time

from .bitboards import PAWN
from .eval import evaluate
from .movegen import generate_legal
from .moves import (
    FLAG_CAPTURE, FLAG_PROMO, dest, frm, is_capture, is_promotion, move_uci,
    promo,
)

INF = 1_000_000
MATE = 30_000
MATE_BOUND = MATE - 1_000

EXACT, LOWER, UPPER = 0, 1, 2

MAX_PLY = 128

# Switchable heuristics, handy for A/B tests.
USE_LMR = os.environ.get("SC_LMR", "1") != "0"
USE_NULL = os.environ.get("SC_NULL", "1") != "0"
USE_RFP = os.environ.get("SC_RFP", "1") != "0"
USE_ASP = os.environ.get("SC_ASP", "1") != "0"


class Searcher:
    def __init__(self, hash_entries: int = 1 << 18):
        self.tt = {}
        self.tt_limit = hash_entries
        self.killers = [[0, 0] for _ in range(MAX_PLY)]
        self.history = [[0] * 64 for _ in range(64)]
        self.nodes = 0
        self.stop = False
        self.start_time = 0.0
        self.time_limit = None
        self.node_limit = None
        self.root_best = 0
        self.completed_depth = 0
        self.best_score = 0
        self.info_callback = None

    # ------------------------------------------------------------------ setup

    def clear(self) -> None:
        self.tt.clear()

    def reset(self) -> None:
        self.nodes = 0
        self.stop = False
        self.root_best = 0
        self.completed_depth = 0
        self.best_score = 0
        self.killers = [[0, 0] for _ in range(MAX_PLY)]
        self.history = [[0] * 64 for _ in range(64)]

    def _should_stop(self) -> bool:
        if self.stop:
            return True
        if self.node_limit is not None and self.nodes >= self.node_limit:
            self.stop = True
            return True
        if (self.time_limit is not None and (self.nodes & 1023) == 0
                and time.time() - self.start_time >= self.time_limit):
            self.stop = True
            return True
        return False

    # -------------------------------------------------------------- ordering

    def _order_moves(self, board, moves, ply: int, tt_move: int) -> list[int]:
        killers = self.killers[ply]
        history = self.history
        scored = []
        for move in moves:
            if move == tt_move:
                score = 1_000_000
            elif is_capture(move):
                victim = abs(board.piece_at(dest(move)))
                if victim == 0:
                    victim = PAWN
                attacker = abs(board.piece_at(frm(move)))
                score = 100_000 + 10 * victim - attacker
            elif is_promotion(move):
                score = 90_000 + promo(move)
            elif move == killers[0]:
                score = 80_000
            elif move == killers[1]:
                score = 79_000
            else:
                score = history[frm(move)][dest(move)]
            scored.append((score, move))
        scored.sort(reverse=True)
        return [move for _, move in scored]

    # ---------------------------------------------------------------- search

    def _negamax(self, board, depth: int, alpha: int, beta: int, ply: int,
                 can_null: bool = True) -> int:
        self.nodes += 1
        if self._should_stop():
            return 0
        if ply >= MAX_PLY - 1:
            return evaluate(board)

        if ply > 0 and (board.is_repetition() or board.halfmove >= 100):
            return 0

        in_check = board.in_check(board.side)
        if in_check:
            depth += 1
        if depth <= 0:
            return self._quiescence(board, alpha, beta, ply)

        alpha = max(alpha, -MATE + ply)
        beta = min(beta, MATE - ply - 1)
        if alpha >= beta:
            return alpha

        key = board.hash
        entry = self.tt.get(key)
        tt_move = 0
        if entry is not None:
            e_depth, e_score, e_flag, tt_move = entry
            if ply > 0 and e_depth >= depth:
                score = e_score
                if score > MATE_BOUND:
                    score -= ply
                elif score < -MATE_BOUND:
                    score += ply
                if e_flag == EXACT:
                    return score
                if e_flag == LOWER and score >= beta:
                    return score
                if e_flag == UPPER and score <= alpha:
                    return score

        static = evaluate(board)

        # Reverse futility pruning.
        if (USE_RFP and not in_check and depth <= 4 and beta < MATE_BOUND
                and static - 110 * depth >= beta):
            return static

        # Null-move pruning.
        if (USE_NULL and can_null and not in_check and depth >= 3
                and static >= beta and ply < MAX_PLY - 16
                and board.has_non_pawn_material(board.side)):
            r = 2 if depth < 6 else 3
            board.make_null()
            score = -self._negamax(board, depth - 1 - r, -beta, -beta + 1,
                                   ply + 1, False)
            board.unmake_null()
            if self._should_stop():
                return 0
            if score >= beta:
                return beta

        moves = generate_legal(board)
        if not moves:
            return -MATE + ply if in_check else 0
        moves = self._order_moves(board, moves, ply, tt_move)

        best = -INF
        best_move = moves[0]
        original_alpha = alpha
        for i, move in enumerate(moves):
            loud = is_capture(move) or is_promotion(move)
            board.make(move)
            if i == 0:
                score = -self._negamax(board, depth - 1, -beta, -alpha,
                                       ply + 1)
            else:
                reduction = 0
                if (USE_LMR and not loud and not in_check and depth >= 3
                        and i >= 3):
                    reduction = 1
                    if i >= 6:
                        reduction += 1
                    if depth >= 6:
                        reduction += 1
                score = -self._negamax(board, depth - 1 - reduction,
                                       -alpha - 1, -alpha, ply + 1)
                if reduction and score > alpha:
                    score = -self._negamax(board, depth - 1, -alpha - 1,
                                           -alpha, ply + 1)
                if score > alpha and score < beta:
                    score = -self._negamax(board, depth - 1, -beta, -alpha,
                                           ply + 1)
            board.unmake()
            if self._should_stop():
                return 0

            if score > best:
                best = score
                best_move = move
                if ply == 0:
                    self.root_best = move
                if score > alpha:
                    alpha = score
                    if alpha >= beta:
                        if not loud:
                            killers = self.killers[ply]
                            if killers[0] != move:
                                killers[1] = killers[0]
                                killers[0] = move
                            history = self.history[frm(move)]
                            history[dest(move)] += depth * depth
                        break

        if not self.stop:
            flag = EXACT
            if best <= original_alpha:
                flag = UPPER
            elif best >= beta:
                flag = LOWER
            stored = best
            if stored > MATE_BOUND:
                stored += ply
            elif stored < -MATE_BOUND:
                stored -= ply
            if len(self.tt) >= self.tt_limit:
                self.tt.clear()
            self.tt[key] = (depth, stored, flag, best_move)

        return best

    def _quiescence(self, board, alpha: int, beta: int, ply: int) -> int:
        self.nodes += 1
        if self._should_stop():
            return 0
        if ply >= MAX_PLY - 1:
            return evaluate(board)

        in_check = board.in_check(board.side)
        if not in_check:
            static = evaluate(board)
            if static >= beta:
                return static
            if static > alpha:
                alpha = static
            if static + 1_100 < alpha:
                return alpha

        moves = generate_legal(board, captures_only=not in_check)
        if in_check and not moves:
            return -MATE + ply
        moves = self._order_moves(board, moves, ply, 0)

        for move in moves:
            board.make(move)
            score = -self._quiescence(board, -beta, -alpha, ply + 1)
            board.unmake()
            if self._should_stop():
                return 0
            if score > alpha:
                alpha = score
                if alpha >= beta:
                    break
        return alpha

    # ------------------------------------------------------------------- root

    def _extract_pv(self, board, depth: int) -> list[str]:
        pv = []
        made = 0
        for _ in range(depth):
            entry = self.tt.get(board.hash)
            if entry is None or not entry[3]:
                break
            move = entry[3]
            legal = generate_legal(board)
            if move not in legal:
                break
            pv.append(move_uci(move))
            board.make(move)
            made += 1
        for _ in range(made):
            board.unmake()
        return pv

    def search(self, board, max_depth: int = 64, time_limit: float = None,
               node_limit: int = None, info_callback=None):
        self.reset()
        self.start_time = time.time()
        self.time_limit = time_limit
        self.node_limit = node_limit
        self.info_callback = info_callback
        best_move = 0
        best_score = 0

        for depth in range(1, max_depth + 1):
            self.root_best = 0
            if USE_ASP and depth >= 4 and abs(best_score) < MATE_BOUND:
                delta = 25
                alpha = best_score - delta
                beta = best_score + delta
                while True:
                    score = self._negamax(board, depth, alpha, beta, 0)
                    if self.stop:
                        break
                    if alpha < score < beta:
                        break
                    if score <= alpha:
                        alpha = max(-INF, alpha - delta)
                    else:
                        beta = min(INF, beta + delta)
                    delta += delta
                    self.root_best = 0
            else:
                score = self._negamax(board, depth, -INF, INF, 0)

            if self.stop:
                if self.completed_depth == 0 and self.root_best:
                    best_move = self.root_best
                break
            if not self.root_best:
                break
            best_move = self.root_best
            best_score = score
            self.completed_depth = depth

            if self.info_callback is not None:
                pv = self._extract_pv(board, depth)
                self.info_callback(depth, score, self.nodes,
                                   time.time() - self.start_time, pv)

            if abs(score) > MATE_BOUND:
                break
            if depth >= max_depth:
                break
            if self.time_limit is not None:
                elapsed = time.time() - self.start_time
                if elapsed > self.time_limit * 0.70:
                    break

        if best_move == 0:
            legal = generate_legal(board)
            if legal:
                best_move = legal[0]
        return best_move, best_score, self.completed_depth
