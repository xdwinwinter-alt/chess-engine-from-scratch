"""Perft: count legal move sequences to a fixed depth.

The node counts are the standard correctness test for a move generator.
Known values are checked in ``verify.py``.
"""

from .movegen import generate_legal


def perft(board, depth: int) -> int:
    if depth == 0:
        return 1
    moves = generate_legal(board)
    if depth == 1:
        return len(moves)
    total = 0
    for move in moves:
        board.make(move)
        total += perft(board, depth - 1)
        board.unmake()
    return total


def divide(board, depth: int) -> list[tuple[str, int]]:
    from .moves import move_uci

    out = []
    for move in generate_legal(board):
        board.make(move)
        out.append((move_uci(move), perft(board, depth - 1)))
        board.unmake()
    out.sort()
    return out
