"""Packed move encoding.

bits  0-5  : from square
bits  6-11 : to square
bits 12-14 : promotion piece type (0 = not a promotion)
bits 15-19 : flags
"""

from .bitboards import PIECE_CHARS, SQUARE_NAMES

FLAG_CAPTURE = 1
FLAG_EP = 2
FLAG_CASTLE = 4
FLAG_DOUBLE = 8
FLAG_PROMO = 16


def encode(frm: int, dest: int, promo: int = 0, flags: int = 0) -> int:
    return frm | (dest << 6) | (promo << 12) | (flags << 15)


def frm(move: int) -> int:
    return move & 63


def dest(move: int) -> int:
    return (move >> 6) & 63


def promo(move: int) -> int:
    return (move >> 12) & 7


def flags(move: int) -> int:
    return (move >> 15) & 31


def is_capture(move: int) -> bool:
    return bool(move & (FLAG_CAPTURE << 15))


def is_promotion(move: int) -> bool:
    return bool(move & (FLAG_PROMO << 15))


def is_castle(move: int) -> bool:
    return bool(move & (FLAG_CASTLE << 15))


def is_ep(move: int) -> bool:
    return bool(move & (FLAG_EP << 15))


def is_null(move: int) -> bool:
    return move == 0


def move_uci(move: int) -> str:
    text = SQUARE_NAMES[frm(move)] + SQUARE_NAMES[dest(move)]
    if is_promotion(move):
        text += PIECE_CHARS[promo(move)].lower()
    return text


def move_text(move: int) -> str:
    return move_uci(move)
