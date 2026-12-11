"""A chess engine written from scratch in Python.

Board representation: bitboards. Search: negamax alpha-beta with a
transposition table. Protocol: UCI.
"""

from .board import Board, START_FEN
from .movegen import generate_legal, generate_pseudo
from .moves import move_uci

__all__ = ["Board", "START_FEN", "generate_legal", "generate_pseudo", "move_uci"]
