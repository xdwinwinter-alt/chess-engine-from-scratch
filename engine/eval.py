"""Hand-written static evaluation.

Material, piece-square tables (the classic simplified values), pawn structure,
bishop pair, rook files, king shelter and mobility. Scores are centipawns from
the side to move's point of view.
"""

import os

from .bitboards import (
    BISHOP, BLACK, FILE_MASKS, KING, KNIGHT, PAWN, QUEEN, ROOK, WHITE,
    KNIGHT_ATTACKS, bishop_attacks, iter_bits, queen_attacks, rook_attacks,
)

MG_VALUE = (0, 82, 337, 365, 477, 1025, 0)
EG_VALUE = (0, 94, 281, 297, 512, 936, 0)

USE_EG_MATERIAL = os.environ.get("SC_EGMAT", "1") != "0"

# Tables are written from White's point of view, a8 first, h1 last.
PST_PAWN = (
    0, 0, 0, 0, 0, 0, 0, 0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
    5, 5, 10, 25, 25, 10, 5, 5,
    0, 0, 0, 20, 20, 0, 0, 0,
    5, -5, -10, 0, 0, -10, -5, 5,
    5, 10, 10, -20, -20, 10, 10, 5,
    0, 0, 0, 0, 0, 0, 0, 0,
)
PST_KNIGHT = (
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20, 0, 0, 0, 0, -20, -40,
    -30, 0, 10, 15, 15, 10, 0, -30,
    -30, 5, 15, 20, 20, 15, 5, -30,
    -30, 0, 15, 20, 20, 15, 0, -30,
    -30, 5, 10, 15, 15, 10, 5, -30,
    -40, -20, 0, 5, 5, 0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
)
PST_BISHOP = (
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 10, 10, 5, 0, -10,
    -10, 5, 5, 10, 10, 5, 5, -10,
    -10, 0, 10, 10, 10, 10, 0, -10,
    -10, 10, 10, 10, 10, 10, 10, -10,
    -10, 5, 0, 0, 0, 0, 5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
)
PST_ROOK = (
    0, 0, 0, 0, 0, 0, 0, 0,
    5, 10, 10, 10, 10, 10, 10, 5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    0, 0, 0, 5, 5, 0, 0, 0,
)
PST_QUEEN = (
    -20, -10, -10, -5, -5, -10, -10, -20,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -10, 0, 5, 5, 5, 5, 0, -10,
    -5, 0, 5, 5, 5, 5, 0, -5,
    0, 0, 5, 5, 5, 5, 0, -5,
    -10, 5, 5, 5, 5, 5, 0, -10,
    -10, 0, 5, 0, 0, 0, 0, -10,
    -20, -10, -10, -5, -5, -10, -10, -20,
)
PST_KING_MG = (
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    20, 20, 0, 0, 0, 0, 20, 20,
    20, 30, 10, 0, 0, 10, 30, 20,
)
PST_KING_EG = (
    -50, -40, -30, -20, -20, -30, -40, -50,
    -30, -20, -10, 0, 0, -10, -20, -30,
    -30, -10, 20, 30, 30, 20, -10, -30,
    -30, -10, 30, 40, 40, 30, -10, -30,
    -30, -10, 30, 40, 40, 30, -10, -30,
    -30, -10, 20, 30, 30, 20, -10, -30,
    -30, -30, 0, 0, 0, 0, -30, -30,
    -50, -30, -30, -30, -30, -30, -30, -50,
)

PST = {PAWN: PST_PAWN, KNIGHT: PST_KNIGHT, BISHOP: PST_BISHOP,
       ROOK: PST_ROOK, QUEEN: PST_QUEEN}

PASSED_BONUS = (0, 5, 12, 25, 45, 75, 120, 0)
MOBILITY_WEIGHT = {KNIGHT: 4, BISHOP: 3, ROOK: 2, QUEEN: 1}
USE_MOBILITY = True

# Squares in front of a pawn (same and adjacent files) for passed-pawn tests.
PASSED_MASK = [[0] * 64 for _ in range(2)]
for _color, _dr in ((WHITE, 1), (BLACK, -1)):
    for _sq in range(64):
        _f, _r = _sq % 8, _sq // 8
        _m = 0
        _rr = _r + _dr
        while 0 <= _rr < 8:
            for _ff in (_f - 1, _f, _f + 1):
                if 0 <= _ff < 8:
                    _m |= 1 << (_rr * 8 + _ff)
            _rr += _dr
        PASSED_MASK[_color][_sq] = _m


def _pawn_structure(board, color, sign) -> int:
    pawns = board.bb[color][PAWN]
    enemy_pawns = board.bb[color ^ 1][PAWN]
    score = 0
    counts = [0] * 8
    for sq in iter_bits(pawns):
        counts[sq & 7] += 1
    for f in range(8):
        n = counts[f]
        if n > 1:
            score -= 12 * (n - 1) * sign
        if n and (f == 0 or counts[f - 1] == 0) and (f == 7 or counts[f + 1] == 0):
            score -= 15 * n * sign
    for sq in iter_bits(pawns):
        if not (PASSED_MASK[color][sq] & enemy_pawns):
            rank = sq >> 3
            rel = rank if color == WHITE else 7 - rank
            score += PASSED_BONUS[rel] * sign
    return score


def evaluate(board) -> int:
    score = 0
    occ = board.all_occ
    phase = 0
    for color in (WHITE, BLACK):
        bb = board.bb[color]
        phase += (bb[KNIGHT].bit_count() + bb[BISHOP].bit_count()
                  + 2 * bb[ROOK].bit_count() + 4 * bb[QUEEN].bit_count())
    phase = min(24, phase)

    for color in (WHITE, BLACK):
        sign = 1 if color == WHITE else -1
        bb = board.bb[color]
        own = board.occ[color]

        for pt in (PAWN, KNIGHT, BISHOP, ROOK, QUEEN):
            if USE_EG_MATERIAL:
                value = (MG_VALUE[pt] * phase + EG_VALUE[pt] * (24 - phase)) // 24
            else:
                value = MG_VALUE[pt]
            table = PST[pt]
            for sq in iter_bits(bb[pt]):
                idx = sq ^ 56 if color == WHITE else sq
                score += sign * (value + table[idx])

        if bb[BISHOP].bit_count() >= 2:
            score += 30 * sign

        score += _pawn_structure(board, color, sign)

        for sq in iter_bits(bb[ROOK]):
            file_mask = FILE_MASKS[sq & 7]
            if not (file_mask & (board.bb[WHITE][PAWN] | board.bb[BLACK][PAWN])):
                score += 18 * sign
            elif not (file_mask & board.bb[color][PAWN]):
                score += 9 * sign
            rank = sq >> 3
            if (rank == 6 and color == WHITE) or (rank == 1 and color == BLACK):
                score += 12 * sign

        for pt in (KNIGHT, BISHOP, ROOK, QUEEN):
            weight = MOBILITY_WEIGHT[pt]
            if not USE_MOBILITY or not weight:
                continue
            for sq in iter_bits(bb[pt]):
                if pt == KNIGHT:
                    att = KNIGHT_ATTACKS[sq]
                elif pt == BISHOP:
                    att = bishop_attacks(sq, occ)
                elif pt == ROOK:
                    att = rook_attacks(sq, occ)
                else:
                    att = queen_attacks(sq, occ)
                score += sign * weight * (att & ~own).bit_count()

        king = board.kings[color]
        shield = 0
        kf, kr = king & 7, king >> 3
        dr = 1 if color == WHITE else -1
        for df in (-1, 0, 1):
            f2 = kf + df
            if not 0 <= f2 < 8:
                continue
            for steps, bonus in ((1, 12), (2, 5)):
                r2 = kr + dr * steps
                if 0 <= r2 < 8 and (bb[PAWN] >> (r2 * 8 + f2)) & 1:
                    shield += bonus
                    break
        score += (shield * phase // 24) * sign

    for color in (WHITE, BLACK):
        sign = 1 if color == WHITE else -1
        sq = board.kings[color]
        idx = sq ^ 56 if color == WHITE else sq
        king_pst = (PST_KING_MG[idx] * phase + PST_KING_EG[idx] * (24 - phase)) // 24
        score += sign * king_pst

    # A tiny bonus for the side to move (tempo).
    tempo = 10
    return (score + tempo) if board.side == WHITE else (-score + tempo)
