# Measured results

Every number below was produced on the machine described at the bottom, by the
command shown next to it. Nothing is estimated or copied from another engine.

## Correctness — perft

```powershell
python verify.py
```

| Position | Depth | Nodes | Expected |
|---|---|---|---|
| Starting position | 5 | 4,865,609 | 4,865,609 |
| Kiwipete | 4 | 4,085,603 | 4,085,603 |
| Position 3 | 4 | 43,238 | 43,238 |
| Position 4 | 4 | 422,333 | 422,333 |
| Position 5 | 4 | 2,103,487 | 2,103,487 |
| Position 6 | 4 | 3,894,594 | 3,894,594 |

All six match the published counts. Depths 1–3 for each position also match.
The whole suite runs in about 105 s.

`verify.py` additionally checks:

- three forced mates are found and scored as mate,
- a stalemate position is scored as a draw with no move returned,
- the engine answers `uci`, `isready`, `position`, `go` and returns `bestmove 0000`
  in a stalemate.

## Move generation vs an independent implementation

```powershell
python tools/crosscheck.py --games 80 --plies 120
```

9,465 positions across 11 seed positions (castling both sides, en passant,
under-promotion, pinned pieces, promotion races) were generated with both this
engine and `python-chess`; the legal move sets agreed in every position.

Result: `9465 positions compared, 0 mismatched`.

## Speed

```powershell
python bench.py --depth 9
```

Position: `r1bq1rk1/pp2ppbp/2np1np1/8/3NP3/2N1BP2/PPPQ2PP/R3KB1R w KQ - 0 9`

| | |
|---|---|
| Depth 9 | 128,567 nodes in 6.38 s |
| Nodes per second | 20,163 |
| Depth reached in 1.0 s | 6 |

Pure Python, one thread, 300k-entry transposition table.

## Tactics — Win At Chess

```powershell
python tools/tactics.py --epd wac.epd --time 1.0 --workers 1
```

| | |
|---|---|
| Positions | 300 |
| Solved (exact best move) | **145 (48.3%)** |
| Time per position | 1.0 s |
| Average depth reached | 4.8 plies |
| Wall time | 255 s |

A position counts as solved only if the engine plays the move given in the EPD
file. An equally strong or stronger alternative scores zero, so the percentage
understates tactical understanding.

Most misses occur at depth 4: the search runs out of its 1 s budget just before
the tactical line resolves. Raising the depth limit helps up to a point — see
the depth sweep below.

Note on parallelism: `--workers N` runs N processes that each get a 1 s
wall-clock budget, so on a busy machine every process searches less deeply and
the score drops (around 42% at `--workers 8` here). The published number uses
`--workers 1`.

### Depth sweep

The same suite, first 100 positions, with the clock replaced by a fixed depth:

```powershell
python tools/tactics.py --epd wac.epd --depth 5 --limit 100 --workers 1
python tools/make_charts.py --out docs/wac_by_depth.svg `
  docs/wac_d4.json docs/wac_d5.json docs/wac_d6.json
```

| Fixed depth | Solved | Wall time |
|---|---|---|
| 4 | 64/100 | 33 s |
| 5 | 73/100 | 72 s |
| 6 | 73/100 | 117 s |

![WAC solved by depth](wac_by_depth.svg)

Depth 5→6 solves exactly the same set: the remaining positions in this subset
need either more than six plies or better evaluation, not one extra ply. This is
why the engine spends its time on search selectivity rather than raw speed.

## Match vs Stockfish

```powershell
python tools/match.py --games 20 --movetime 100 ^
  --engine-b "C:/path/to/stockfish.exe" ^
  --b-option "Skill Level=0" --b-option "Threads=1" --b-option "Hash=16"
```

| | |
|---|---|
| Games | 20 (10 as White, 10 as Black, alternating openings) |
| Score | **11/20 = 55.0%** (+9, =4, −7) |
| Implied Elo difference | **+35** |
| Time per move | 100 ms |
| Match wall time | 181 s |

`python-chess` is the referee: it validates every move, detects illegal moves,
and adjudicates checkmate, stalemate, repetition and the fifty-move rule. It
never suggests a move to either engine.

Stockfish's Skill Level 0 is a deliberately crippled setting, so this is a
relative result against a weak opponent, not a rating.

## Machine

- Windows 11 (build 26300), Intel Core i7-12700, 12 physical cores / 20 threads
- Python 3.12.10 (engine itself is standard-library only)
- `python-chess` 1.11.2, only in the test and match tools
- Stockfish 19 (x86-64 universal), used only as the match opponent
