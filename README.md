# ScratchChess — a chess engine from scratch

A complete chess engine written from scratch in Python: bitboard board
representation, verified legal move generation, alpha-beta search with a
transposition table, a hand-written evaluation, and the UCI protocol.

The engine has **no chess-library dependency**. `python-chess` is used only as
an independent referee in the test and match tools — it never generates a move
for the engine.

[![verify](https://github.com/xdwinwinter-alt/chess-engine-from-scratch/actions/workflows/verify.yml/badge.svg)](https://github.com/xdwinwinter-alt/chess-engine-from-scratch/actions/workflows/verify.yml)

**[Watch it play](https://xdwinwinter-alt.github.io/chess-engine-from-scratch/)** —
a full self-play game, move by move, in the browser.

## The numbers

| | |
|---|---|
| Move generation | start position perft(5) = **4,865,609** nodes; Kiwipete perft(3) = **97,862**; four more standard positions match published counts |
| Search | **20,163 nodes/s** on the benchmark position; depth **6** in 1 s, depth **9** in 6.4 s |
| Tactics | WAC 300: **145/300 (48.3%)** solved at 1 s/move, strict exact-move scoring |
| Match | vs Stockfish 19 Skill 0 at 100 ms/move: **11/20 = 55.0%** (+35 Elo implied) |
| Protocol | UCI, checked automatically (`verify.py`) |

`python verify.py` re-runs the perft suite, the forced-mate checks and the UCI
protocol test. Every tactical and match number is produced by a command listed
below. Full tables, including the miss analysis, are in
[`docs/RESULTS.md`](docs/RESULTS.md), and
[`docs/demo.html`](docs/demo.html) is a self-play game you can step through in a
browser.

## What is here

```
engine/
  bitboards.py  64-bit board masks, knight/king/pawn tables, sliding attacks
  board.py      position state, FEN, Zobrist hashing, make/unmake
  movegen.py    pseudo-legal and legal move generation (captures-only too)
  eval.py       material, piece-square tables, pawns, rooks, king, mobility
  search.py     iterative deepening, TT, PVS, null-move, LMR, quiescence
  perft.py      perft and divide
  uci.py        UCI loop and time management
tools/
  perft.py      perft runner
  crosscheck.py compare legal moves with python-chess on random games
  tactics.py    EPD tactical suite runner (WAC by default)
  match.py      engine-vs-engine match with python-chess as referee
  selfplay.py   generate a PGN from a self-play game
  make_demo.py  turn a PGN into a self-contained HTML replay
  make_charts.py  SVG bar chart from result JSON
verify.py       correctness checks
bench.py        nodes-per-second benchmark
wac.epd         Win At Chess, 300 positions
docs/
  RESULTS.md    every measurement, with the command that produced it
  demo.html     self-play replay (open in a browser)
```

## How it works

**Board.** A position is six bitboards per side plus castling rights, the
en-passant square, halfmove clock and a 64-bit Zobrist hash. `make`/`unmake`
update the bitboards, the board array, the hash and the king squares
incrementally, so searching a move is cheap.

**Sliding attacks.** Rook and bishop attacks use hyperbola quintessence on each
rank/file/diagonal line. Results are memoised per square, keyed by the relevant
occupancy bits; this was the single biggest speed-up in the engine (about 3x
more nodes per second).

**Move generation.** Pseudo-legal moves are generated with bitboard shifts and
lookups, then filtered by making the move and asking whether the king is
attacked. Castling checks the king's path and the rook's presence. Perft is the
test: if any rule is wrong, the counts diverge immediately.

**Search.** Negamax with alpha-beta and principal-variation search. Iterative
deepening reports an `info` line per depth. The transposition table stores
depth, score, bound flag and best move keyed by the Zobrist hash. Move ordering
is TT move, MVV-LVA captures, promotions, killer moves, then history. Null-move
pruning, late-move reductions, reverse-futility pruning and check extensions
cut the tree; quiescence search resolves captures and promotions at the leaves.
Mate scores are carried through the table with the ply adjustment.

**Evaluation.** Centipawns, tapered by game phase: material, piece-square
tables, bishop pair, doubled/isolated/passed pawns, rooks on open and semi-open
files, king pawn shelter, and mobility. No neural network, no learned weights.

**UCI.** `uci`, `isready`, `setoption`, `ucinewgame`, `position ... moves ...`,
`go` (depth, movetime, nodes, clock times), `stop`, `quit`. Searches run in a
thread so `stop` works while thinking.

## Run it

The engine itself is standard-library only:

```powershell
python uci.py
```

Then talk UCI, or point a GUI (Arena, Cute Chess, Nibbler, ...) at `uci.py`.
For example:

```
uci
isready
position startpos moves e2e4 e7e5
go movetime 1000
```

Tests and tools need Python 3.10+ and `python-chess`:

```powershell
pip install -r requirements.txt
python verify.py
python bench.py --depth 8
```

## Measure it

**Move generation** — every expected value is a published perft count:

```powershell
python verify.py
python tools/perft.py --depth 5
```

**Tactics** — Win At Chess, 300 positions, scored only when the engine plays the
exact best move. Keep `--workers 1`: the limit is wall-clock, so parallel
processes each search less deeply.

```powershell
python tools/tactics.py --epd wac.epd --time 1.0 --workers 1
```

**Strength** — a match with Stockfish 19 limited to Skill Level 0, 100 ms per
move, python-chess as referee:

```powershell
python tools/match.py --games 20 --movetime 100 `
  --engine-b "C:/path/to/stockfish.exe" `
  --b-option "Skill Level=0" --b-option "Threads=1" --b-option "Hash=16"
```

## Honest limits

- Pure Python. It searches a few tens of thousands of nodes per second; a
  compiled engine searches millions. It is not a Stockfish competitor at full
  strength.
- No neural network, no opening book, no endgame tablebases.
- WAC scoring is strict: an equally winning but different move counts as a
  miss. The percentage is a lower bound on tactical understanding.
- The Stockfish match uses reduced skill levels. It is a relative result
  against a deliberately weakened opponent, not an official rating.
- The referee checks legality and game endings, but it does not tell the engine
  what to play. Bugs would show up as illegal moves, and none are accepted.

## Attribution

- Win At Chess (WAC) was compiled by Fred Reinfeld; the EPD file is the widely
  circulated 300-position version from
  <https://wannabe.guru.org/scott/hobbies/chess/WAC.EPD>.
- Piece-square values follow the classic simplified evaluation tables
  (Tomasz Michniewski / Chess Programming Wiki).
- Stockfish (GPLv3) is used only as an opponent in the match tool and is not
  included in this repository.
