"""Pseudo-legal and legal move generation."""

from .bitboards import (
    A1, A8, B1, B8, BISHOP, BLACK, C1, C8, D1, D8, E1, E8, F1, F8, G1, G8,
    H1, H8, KING, KNIGHT, MASK64, PAWN, QUEEN, RANK_3, RANK_6, ROOK, WHITE,
    FILE_A, FILE_H, KING_ATTACKS, KNIGHT_ATTACKS, PAWN_ATTACKS,
    bishop_attacks, iter_bits, queen_attacks, rook_attacks,
)
from .board import WK, WQ, BK, BQ
from .moves import (
    FLAG_CAPTURE, FLAG_CASTLE, FLAG_DOUBLE, FLAG_EP, FLAG_PROMO, encode,
)


def generate_pseudo(board, captures_only: bool = False) -> list[int]:
    us = board.side
    them = us ^ 1
    bb = board.bb
    own = board.occ[us]
    opp = board.occ[them]
    occ = board.all_occ
    moves = []

    # --------------------------------------------------------------- pawns
    pawns = bb[us][PAWN]
    empty = ~occ & MASK64
    if us == WHITE:
        one = (pawns << 8) & empty
        two = ((one & RANK_3) << 8) & empty
        cap_l = ((pawns << 7) & ~FILE_H) & opp
        cap_r = ((pawns << 9) & ~FILE_A) & opp
        for to_sq in iter_bits(one):
            src = to_sq - 8
            if to_sq >= 56:
                for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                    moves.append(encode(src, to_sq, pr, FLAG_PROMO))
            elif not captures_only:
                moves.append(encode(src, to_sq))
        if not captures_only:
            for to_sq in iter_bits(two):
                moves.append(encode(to_sq - 16, to_sq, 0, FLAG_DOUBLE))
        for to_sq in iter_bits(cap_l):
            src = to_sq - 7
            if to_sq >= 56:
                for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                    moves.append(encode(src, to_sq, pr, FLAG_PROMO | FLAG_CAPTURE))
            else:
                moves.append(encode(src, to_sq, 0, FLAG_CAPTURE))
        for to_sq in iter_bits(cap_r):
            src = to_sq - 9
            if to_sq >= 56:
                for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                    moves.append(encode(src, to_sq, pr, FLAG_PROMO | FLAG_CAPTURE))
            else:
                moves.append(encode(src, to_sq, 0, FLAG_CAPTURE))
    else:
        one = (pawns >> 8) & empty
        two = ((one & RANK_6) >> 8) & empty
        cap_l = ((pawns >> 9) & ~FILE_H) & opp
        cap_r = ((pawns >> 7) & ~FILE_A) & opp
        for to_sq in iter_bits(one):
            src = to_sq + 8
            if to_sq <= 7:
                for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                    moves.append(encode(src, to_sq, pr, FLAG_PROMO))
            elif not captures_only:
                moves.append(encode(src, to_sq))
        if not captures_only:
            for to_sq in iter_bits(two):
                moves.append(encode(to_sq + 16, to_sq, 0, FLAG_DOUBLE))
        for to_sq in iter_bits(cap_l):
            src = to_sq + 9
            if to_sq <= 7:
                for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                    moves.append(encode(src, to_sq, pr, FLAG_PROMO | FLAG_CAPTURE))
            else:
                moves.append(encode(src, to_sq, 0, FLAG_CAPTURE))
        for to_sq in iter_bits(cap_r):
            src = to_sq + 7
            if to_sq <= 7:
                for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                    moves.append(encode(src, to_sq, pr, FLAG_PROMO | FLAG_CAPTURE))
            else:
                moves.append(encode(src, to_sq, 0, FLAG_CAPTURE))

    if board.ep is not None:
        ep = board.ep
        if us == WHITE:
            attackers = PAWN_ATTACKS[BLACK][ep] & pawns
        else:
            attackers = PAWN_ATTACKS[WHITE][ep] & pawns
        for src in iter_bits(attackers):
            moves.append(encode(src, ep, 0, FLAG_EP | FLAG_CAPTURE))

    # -------------------------------------------------------------- knights
    target_mask = opp if captures_only else ~own
    for src in iter_bits(bb[us][KNIGHT]):
        targets = KNIGHT_ATTACKS[src] & target_mask
        for to_sq in iter_bits(targets):
            flags = FLAG_CAPTURE if (1 << to_sq) & opp else 0
            moves.append(encode(src, to_sq, 0, flags))

    # -------------------------------------------------------------- sliders
    for src in iter_bits(bb[us][BISHOP]):
        targets = bishop_attacks(src, occ) & target_mask
        for to_sq in iter_bits(targets):
            flags = FLAG_CAPTURE if (1 << to_sq) & opp else 0
            moves.append(encode(src, to_sq, 0, flags))
    for src in iter_bits(bb[us][ROOK]):
        targets = rook_attacks(src, occ) & target_mask
        for to_sq in iter_bits(targets):
            flags = FLAG_CAPTURE if (1 << to_sq) & opp else 0
            moves.append(encode(src, to_sq, 0, flags))
    for src in iter_bits(bb[us][QUEEN]):
        targets = queen_attacks(src, occ) & target_mask
        for to_sq in iter_bits(targets):
            flags = FLAG_CAPTURE if (1 << to_sq) & opp else 0
            moves.append(encode(src, to_sq, 0, flags))

    # ---------------------------------------------------------------- king
    king_sq = board.kings[us]
    targets = KING_ATTACKS[king_sq] & target_mask
    for to_sq in iter_bits(targets):
        flags = FLAG_CAPTURE if (1 << to_sq) & opp else 0
        moves.append(encode(king_sq, to_sq, 0, flags))

    if not captures_only:
        castle = board.castling
        if us == WHITE:
            if (castle & WK and (bb[us][ROOK] & (1 << H1))
                    and not (occ & ((1 << F1) | (1 << G1)))
                    and not board.attacked(E1, them)
                    and not board.attacked(F1, them)
                    and not board.attacked(G1, them)):
                moves.append(encode(E1, G1, 0, FLAG_CASTLE))
            if (castle & WQ and (bb[us][ROOK] & (1 << A1))
                    and not (occ & ((1 << B1) | (1 << C1) | (1 << D1)))
                    and not board.attacked(E1, them)
                    and not board.attacked(D1, them)
                    and not board.attacked(C1, them)):
                moves.append(encode(E1, C1, 0, FLAG_CASTLE))
        else:
            if (castle & BK and (bb[us][ROOK] & (1 << H8))
                    and not (occ & ((1 << F8) | (1 << G8)))
                    and not board.attacked(E8, them)
                    and not board.attacked(F8, them)
                    and not board.attacked(G8, them)):
                moves.append(encode(E8, G8, 0, FLAG_CASTLE))
            if (castle & BQ and (bb[us][ROOK] & (1 << A8))
                    and not (occ & ((1 << B8) | (1 << C8) | (1 << D8)))
                    and not board.attacked(E8, them)
                    and not board.attacked(D8, them)
                    and not board.attacked(C8, them)):
                moves.append(encode(E8, C8, 0, FLAG_CASTLE))

    return moves


def generate_legal(board, captures_only: bool = False) -> list[int]:
    us = board.side
    them = us ^ 1
    legal = []
    for move in generate_pseudo(board, captures_only):
        board.make(move)
        if not board.attacked(board.kings[us], them):
            legal.append(move)
        board.unmake()
    return legal

