"""Bitboard constants and attack tables.

Squares are numbered 0..63 with a1 = 0, h1 = 7, a8 = 56, h8 = 63.
A bitboard is a Python int where bit ``sq`` is set when ``sq`` is occupied.
"""

MASK64 = (1 << 64) - 1

WHITE, BLACK = 0, 1
PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = 1, 2, 3, 4, 5, 6

PIECE_CHARS = ".PNBRQK"
SQUARE_NAMES = [f + r for r in "12345678" for f in "abcdefgh"]

A1, B1, C1, D1, E1, F1, G1, H1 = range(8)
A8, B8, C8, D8, E8, F8, G8, H8 = range(56, 64)

RANK_MASKS = [0] * 8
FILE_MASKS = [0] * 8
for _sq in range(64):
    RANK_MASKS[_sq // 8] |= 1 << _sq
    FILE_MASKS[_sq % 8] |= 1 << _sq
RANK_1, RANK_3, RANK_6, RANK_8 = (RANK_MASKS[i] for i in (0, 2, 5, 7))

FILE_A = FILE_MASKS[0]
FILE_H = FILE_MASKS[7]


def _on_board(f: int, r: int) -> bool:
    return 0 <= f < 8 and 0 <= r < 8


def _step(sq: int, df: int, dr: int) -> int:
    f, r = sq % 8, sq // 8
    nf, nr = f + df, r + dr
    if _on_board(nf, nr):
        return nr * 8 + nf
    return -1


KNIGHT_ATTACKS = [0] * 64
KING_ATTACKS = [0] * 64
for _sq in range(64):
    for _df, _dr in ((1, 2), (2, 1), (2, -1), (1, -2),
                     (-1, -2), (-2, -1), (-2, 1), (-1, 2)):
        _t = _step(_sq, _df, _dr)
        if _t >= 0:
            KNIGHT_ATTACKS[_sq] |= 1 << _t
    for _df, _dr in ((1, 0), (1, 1), (0, 1), (-1, 1),
                     (-1, 0), (-1, -1), (0, -1), (1, -1)):
        _t = _step(_sq, _df, _dr)
        if _t >= 0:
            KING_ATTACKS[_sq] |= 1 << _t

# PAWN_ATTACKS[color][sq] = squares attacked by a pawn of ``color`` on ``sq``.
PAWN_ATTACKS = [[0] * 64 for _ in range(2)]
for _sq in range(64):
    for _df in (-1, 1):
        _t = _step(_sq, _df, 1)
        if _t >= 0:
            PAWN_ATTACKS[WHITE][_sq] |= 1 << _t
        _t = _step(_sq, _df, -1)
        if _t >= 0:
            PAWN_ATTACKS[BLACK][_sq] |= 1 << _t


# Full rank/file/diagonal lines through a square, excluding the square itself.
RANK_LINE = [0] * 64
FILE_LINE = [0] * 64
DIAG_LINE = [0] * 64
ANTI_LINE = [0] * 64
for _sq in range(64):
    _f0, _r0 = _sq % 8, _sq // 8
    RANK_LINE[_sq] = RANK_MASKS[_r0] & ~(1 << _sq)
    FILE_LINE[_sq] = FILE_MASKS[_f0] & ~(1 << _sq)
    for _f in range(8):
        for _r in range(8):
            if (_f, _r) == (_f0, _r0):
                continue
            if _f - _r == _f0 - _r0:
                DIAG_LINE[_sq] |= 1 << (_r * 8 + _f)
            if _f + _r == _f0 + _r0:
                ANTI_LINE[_sq] |= 1 << (_r * 8 + _f)

ROOK_KEY = [RANK_LINE[sq] | FILE_LINE[sq] | (1 << sq) for sq in range(64)]
BISHOP_KEY = [DIAG_LINE[sq] | ANTI_LINE[sq] | (1 << sq) for sq in range(64)]
_ROOK_CACHE = [{} for _ in range(64)]
_BISHOP_CACHE = [{} for _ in range(64)]


def reverse_bits(x: int) -> int:
    """Reverse the 64-bit order of ``x``."""
    x = ((x >> 1) & 0x5555555555555555) | ((x & 0x5555555555555555) << 1)
    x = ((x >> 2) & 0x3333333333333333) | ((x & 0x3333333333333333) << 2)
    x = ((x >> 4) & 0x0F0F0F0F0F0F0F0F) | ((x & 0x0F0F0F0F0F0F0F0F) << 4)
    x = ((x >> 8) & 0x00FF00FF00FF00FF) | ((x & 0x00FF00FF00FF00FF) << 8)
    x = ((x >> 16) & 0x0000FFFF0000FFFF) | ((x & 0x0000FFFF0000FFFF) << 16)
    x = ((x >> 32) | (x << 32)) & MASK64
    return x


def _line_attacks(sq: int, occ: int, mask: int) -> int:
    """Attacks along one line through ``sq`` (hyperbola quintessence)."""
    o = (occ | (1 << sq)) & mask
    bit = 1 << sq
    forward = (o ^ (o - 2 * bit)) & MASK64
    r = reverse_bits(o)
    backward = reverse_bits(r ^ ((r - 2 * reverse_bits(bit)) & MASK64))
    return (forward | backward) & mask


def rook_attacks(sq: int, occ: int) -> int:
    key = occ & ROOK_KEY[sq]
    cache = _ROOK_CACHE[sq]
    value = cache.get(key)
    if value is None:
        value = (_line_attacks(sq, occ, RANK_LINE[sq] | (1 << sq)) |
                 _line_attacks(sq, occ, FILE_LINE[sq] | (1 << sq)))
        if len(cache) >= 6000:
            cache.clear()
        cache[key] = value
    return value


def bishop_attacks(sq: int, occ: int) -> int:
    key = occ & BISHOP_KEY[sq]
    cache = _BISHOP_CACHE[sq]
    value = cache.get(key)
    if value is None:
        value = (_line_attacks(sq, occ, DIAG_LINE[sq] | (1 << sq)) |
                 _line_attacks(sq, occ, ANTI_LINE[sq] | (1 << sq)))
        if len(cache) >= 3000:
            cache.clear()
        cache[key] = value
    return value


def queen_attacks(sq: int, occ: int) -> int:
    return rook_attacks(sq, occ) | bishop_attacks(sq, occ)


def iter_bits(x: int):
    while x:
        b = x & -x
        yield b.bit_length() - 1
        x ^= b


def popcount(x: int) -> int:
    return x.bit_count()


def square_name(sq: int) -> str:
    return SQUARE_NAMES[sq]


def parse_square(text: str) -> int:
    return (int(text[1]) - 1) * 8 + "abcdefgh".index(text[0])
