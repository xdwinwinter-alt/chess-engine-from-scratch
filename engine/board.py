"""Board state, FEN handling, make/unmake and attack detection."""

import random

from .bitboards import (
    A1, A8, BISHOP, BLACK, E1, E8, FILE_A, FILE_H, H1, H8, KING, KNIGHT,
    MASK64, PAWN, QUEEN, ROOK, SQUARE_NAMES, WHITE, KNIGHT_ATTACKS,
    KING_ATTACKS, PAWN_ATTACKS, bishop_attacks, iter_bits, parse_square,
    rook_attacks,
)
from .moves import FLAG_CASTLE, FLAG_DOUBLE, FLAG_EP, FLAG_PROMO, dest, flags, frm, promo

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

WK, WQ, BK, BQ = 1, 2, 4, 8

CASTLE_MASK = [15] * 64
CASTLE_MASK[E1] = 15 & ~(WK | WQ)
CASTLE_MASK[H1] = 15 & ~WK
CASTLE_MASK[A1] = 15 & ~WQ
CASTLE_MASK[E8] = 15 & ~(BK | BQ)
CASTLE_MASK[H8] = 15 & ~BK
CASTLE_MASK[A8] = 15 & ~BQ

_PIECE_FROM_CHAR = {c: i for i, c in enumerate(".PNBRQK")}


def _zobrist_tables():
    rng = random.Random(0xC0FFEE)
    piece = [[[rng.getrandbits(64) for _ in range(64)] for _ in range(7)]
             for _ in range(2)]
    castle = [rng.getrandbits(64) for _ in range(16)]
    ep = [rng.getrandbits(64) for _ in range(8)]
    side = rng.getrandbits(64)
    return piece, castle, ep, side


Z_PIECE, Z_CASTLE, Z_EP, Z_SIDE = _zobrist_tables()


class Board:
    """A chess position.

    ``board[sq]`` stores a signed piece: +1..+6 for white, -1..-6 for black.
    Bitboards are kept in ``bb[color][piece]``.
    """

    __slots__ = (
        "board", "bb", "occ", "all_occ", "side", "castling", "ep",
        "halfmove", "fullmove", "hash", "kings", "undo", "hash_history",
    )

    def __init__(self, fen: str = START_FEN):
        self.board = [0] * 64
        self.bb = [[0] * 7 for _ in range(2)]
        self.occ = [0, 0]
        self.all_occ = 0
        self.side = WHITE
        self.castling = 0
        self.ep = None
        self.halfmove = 0
        self.fullmove = 1
        self.hash = 0
        self.kings = [0, 0]
        self.undo = []
        self.hash_history = []
        self.set_fen(fen)

    # ------------------------------------------------------------------ setup

    def set_fen(self, fen: str) -> None:
        self.board = [0] * 64
        self.bb = [[0] * 7 for _ in range(2)]
        self.occ = [0, 0]
        self.all_occ = 0
        self.castling = 0
        self.ep = None
        self.undo = []

        fields = fen.split()
        rows = fields[0].split("/")
        for r, row in enumerate(rows):
            rank = 7 - r
            file = 0
            for ch in row:
                if ch.isdigit():
                    file += int(ch)
                else:
                    pt = _PIECE_FROM_CHAR[ch.upper()]
                    color = WHITE if ch.isupper() else BLACK
                    sq = rank * 8 + file
                    self.board[sq] = pt if color == WHITE else -pt
                    b = 1 << sq
                    self.bb[color][pt] |= b
                    self.occ[color] |= b
                    self.all_occ |= b
                    file += 1

        self.side = WHITE if fields[1] == "w" else BLACK

        if len(fields) > 2 and fields[2] != "-":
            for ch in fields[2]:
                self.castling |= {"K": WK, "Q": WQ, "k": BK, "q": BQ}[ch]

        if len(fields) > 3 and fields[3] != "-":
            self.ep = parse_square(fields[3])

        self.halfmove = int(fields[4]) if len(fields) > 4 else 0
        self.fullmove = int(fields[5]) if len(fields) > 5 else 1

        for color in (WHITE, BLACK):
            kings = self.bb[color][KING]
            self.kings[color] = kings.bit_length() - 1 if kings else 0

        self.hash = self._compute_hash()
        self.hash_history = [self.hash]

    def _compute_hash(self) -> int:
        h = 0
        for color in (WHITE, BLACK):
            for pt in range(1, 7):
                for sq in iter_bits(self.bb[color][pt]):
                    h ^= Z_PIECE[color][pt][sq]
        h ^= Z_CASTLE[self.castling]
        if self.ep is not None:
            h ^= Z_EP[self.ep & 7]
        if self.side == BLACK:
            h ^= Z_SIDE
        return h & MASK64

    # ------------------------------------------------------------------ query

    def piece_at(self, sq: int) -> int:
        return self.board[sq]

    def empty(self) -> int:
        return ~self.all_occ & MASK64

    def king_square(self, color: int) -> int:
        return self.kings[color]

    def in_check(self, color: int) -> bool:
        return self.attacked(self.kings[color], color ^ 1)

    def attacked(self, sq: int, by_color: int) -> bool:
        bb = self.bb[by_color]
        if KNIGHT_ATTACKS[sq] & bb[KNIGHT]:
            return True
        if KING_ATTACKS[sq] & bb[KING]:
            return True
        if PAWN_ATTACKS[by_color ^ 1][sq] & bb[PAWN]:
            return True
        occ = self.all_occ
        if bishop_attacks(sq, occ) & (bb[BISHOP] | bb[QUEEN]):
            return True
        if rook_attacks(sq, occ) & (bb[ROOK] | bb[QUEEN]):
            return True
        return False

    def has_non_pawn_material(self, color: int) -> bool:
        bb = self.bb[color]
        return bool(bb[KNIGHT] | bb[BISHOP] | bb[ROOK] | bb[QUEEN])

    def is_repetition(self) -> bool:
        h = self.hash
        count = 0
        hist = self.hash_history
        limit = min(self.halfmove, len(hist) - 1)
        for i in range(2, limit + 1, 2):
            if hist[-1 - i] == h:
                count += 1
                if count >= 1:
                    return True
        return False

    def fen(self) -> str:
        rows = []
        for rank in range(7, -1, -1):
            row = ""
            empty = 0
            for file in range(8):
                p = self.board[rank * 8 + file]
                if p == 0:
                    empty += 1
                else:
                    if empty:
                        row += str(empty)
                        empty = 0
                    ch = ".PNBRQK"[abs(p)]
                    row += ch if p > 0 else ch.lower()
            if empty:
                row += str(empty)
            rows.append(row)
        castle = ""
        if self.castling & WK:
            castle += "K"
        if self.castling & WQ:
            castle += "Q"
        if self.castling & BK:
            castle += "k"
        if self.castling & BQ:
            castle += "q"
        ep = SQUARE_NAMES[self.ep] if self.ep is not None else "-"
        return (f"{'/'.join(rows)} {'w' if self.side == WHITE else 'b'} "
                f"{castle or '-'} {ep} {self.halfmove} {self.fullmove}")

    def __str__(self) -> str:
        lines = []
        for rank in range(7, -1, -1):
            row = []
            for file in range(8):
                p = self.board[rank * 8 + file]
                row.append("." if p == 0 else (".PNBRQK"[abs(p)].upper()
                                               if p > 0 else
                                               ".pnbrqk"[abs(p)]))
            lines.append(f"{rank + 1} " + " ".join(row))
        lines.append("  a b c d e f g h")
        return "\n".join(lines)

    # -------------------------------------------------------------- mutation

    def _xor(self, color: int, pt: int, sq: int) -> None:
        self.hash ^= Z_PIECE[color][pt][sq]

    def _remove(self, color: int, pt: int, sq: int) -> None:
        b = 1 << sq
        self.bb[color][pt] &= ~b
        self.occ[color] &= ~b
        self.all_occ &= ~b
        self.board[sq] = 0
        self.hash ^= Z_PIECE[color][pt][sq]

    def _add(self, color: int, pt: int, sq: int) -> None:
        b = 1 << sq
        self.bb[color][pt] |= b
        self.occ[color] |= b
        self.all_occ |= b
        self.board[sq] = pt if color == WHITE else -pt
        self.hash ^= Z_PIECE[color][pt][sq]

    def make(self, move: int) -> None:
        us = self.side
        them = us ^ 1
        f = frm(move)
        t = dest(move)
        pr = promo(move)
        fl = flags(move)
        pt = abs(self.board[f])

        captured = 0
        cap_sq = t
        if fl & FLAG_EP:
            cap_sq = t - 8 if us == WHITE else t + 8
            captured = self.board[cap_sq]
        elif self.board[t] != 0:
            captured = self.board[t]

        self.undo.append((move, captured, cap_sq, self.castling, self.ep,
                          self.halfmove, self.fullmove, self.hash))

        if captured:
            self._remove(them, abs(captured), cap_sq)

        self._remove(us, pt, f)
        self._add(us, pr if (fl & FLAG_PROMO) else pt, t)

        if fl & FLAG_CASTLE:
            if t == 6:            # white O-O, rook h1 -> f1
                self._remove(us, ROOK, 7)
                self._add(us, ROOK, 5)
            elif t == 2:          # white O-O-O, rook a1 -> d1
                self._remove(us, ROOK, 0)
                self._add(us, ROOK, 3)
            elif t == 62:         # black O-O, rook h8 -> f8
                self._remove(us, ROOK, 63)
                self._add(us, ROOK, 61)
            else:                 # black O-O-O, rook a8 -> d8
                self._remove(us, ROOK, 56)
                self._add(us, ROOK, 59)

        old_castling = self.castling
        new_castling = old_castling & CASTLE_MASK[f] & CASTLE_MASK[cap_sq]
        if new_castling != old_castling:
            self.castling = new_castling
            self.hash ^= Z_CASTLE[old_castling] ^ Z_CASTLE[new_castling]

        if self.ep is not None:
            self.hash ^= Z_EP[self.ep & 7]
        if fl & FLAG_DOUBLE:
            self.ep = (f + t) >> 1
            self.hash ^= Z_EP[self.ep & 7]
        else:
            self.ep = None

        if pt == PAWN or captured:
            self.halfmove = 0
        else:
            self.halfmove += 1

        if pt == KING:
            self.kings[us] = t

        self.side = them
        self.hash ^= Z_SIDE
        if us == BLACK:
            self.fullmove += 1

        self.hash_history.append(self.hash)

    def unmake(self) -> None:
        (move, captured, cap_sq, castling, ep, halfmove, fullmove,
         old_hash) = self.undo.pop()
        self.hash_history.pop()

        us = self.side ^ 1
        them = self.side
        f = frm(move)
        t = dest(move)
        pr = promo(move)
        fl = flags(move)
        pt = abs(self.board[t])
        if fl & FLAG_PROMO:
            pt = PAWN

        self.side = us
        self.castling = castling
        self.ep = ep
        self.halfmove = halfmove
        self.fullmove = fullmove

        self._remove(us, pr if (fl & FLAG_PROMO) else pt, t)
        self._add(us, pt, f)

        if captured:
            self._add(them, abs(captured), cap_sq)

        if fl & FLAG_CASTLE:
            if t == 6:
                self._remove(us, ROOK, 5)
                self._add(us, ROOK, 7)
            elif t == 2:
                self._remove(us, ROOK, 3)
                self._add(us, ROOK, 0)
            elif t == 62:
                self._remove(us, ROOK, 61)
                self._add(us, ROOK, 63)
            else:
                self._remove(us, ROOK, 59)
                self._add(us, ROOK, 56)

        if pt == KING:
            self.kings[us] = f

        self.hash = old_hash

    def make_null(self) -> None:
        us = self.side
        self.undo.append((0, 0, -1, self.castling, self.ep, self.halfmove,
                          self.fullmove, self.hash))
        if self.ep is not None:
            self.hash ^= Z_EP[self.ep & 7]
        self.ep = None
        self.side ^= 1
        self.hash ^= Z_SIDE
        if us == BLACK:
            self.fullmove += 1
        self.hash_history.append(self.hash)

    def unmake_null(self) -> None:
        (_, _, _, castling, ep, halfmove, fullmove, old_hash) = self.undo.pop()
        self.hash_history.pop()
        self.side ^= 1
        self.castling = castling
        self.ep = ep
        self.halfmove = halfmove
        self.fullmove = fullmove
        self.hash = old_hash
