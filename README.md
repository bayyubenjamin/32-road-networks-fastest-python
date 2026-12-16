# Road Networks — fastest Python shortest paths (v7)

Multi-source Dijkstra over directed weighted road networks.
Stdlib only, run as `python3 -P -s main.py`.

## Problem

Input: `T`, then per map `N M S` (`N<=5000`, `M<=25000`, `S<=10`),
`S` hub ids, then `M` directed edges `u v w` (`0<=w<=10^6`).
Output per map: `<reachable> <sum of nearest-hub distances>`.

## Run modes

- `python3 -P -s main.py` — reads one `/input/<id>.in`, writes
  `/output/<id>.out`. With no input file it exits 0 immediately and
  never reads stdin.
- `python3 -P -s main.py in out` — explicit input/output paths.
- `python3 -P -s main.py <id>` — bare id (`/input/<id>.in`, else `./<id>.in`).
- `python3 -P -s main.py path.in` — writes `path.out` next to it.

## Design

- **Parse**: strip a UTF-8 BOM first, normalise CRLF to LF (a lone CR is
  mapped to a comma, never deleted, so CR-only files keep their tokens),
  translate whitespace to commas and let `_json.make_scanner` (minimal
  context) parse the resulting JSON array in C. Any deviation falls back
  to exact `split()`/`int()`.
- **Packed graph/heap**: edge `(w<<13)|v`, heap item `(dist<<13)|node`
  (`N<=5000<8192`), `_heapq`, adjacency built with `zip` over strided
  slices, `gc.disable()`, early exit once every node is settled. Settled
  nodes are marked `dist=-1` (first pop is final), which skips stale
  heap/bucket entries and blocks re-relaxation in one compare.
- **Dial (width 64)** only when `M>=2N` **and** the map segment's max
  edge weight is `<64`, pre-gated with `max()` over the strided weight
  slice before any Dial work — a single heavy edge, even the last one,
  routes the map straight to the heap with no wasted restart. Dial aborts
  to the heap when empty-bucket scans exceed `512 + settled//2`, so
  sparse fronts (w=3/w=4 chains) do not scan empty buckets.

## Measured (this machine, interleaved vs the v1 entry, black-box)

- Practice kit: 3/3 examples byte-exact. `p1-practice` interleaved
  n=41, alternating order: median runtime improvement **+3.4% / +3.6%**
  in two consecutive runs (paired-median +7.1% / +2.7%; the box is
  noisy, absolute medians ~97-101 ms for both).
- Adversarial profiles (T=2 copies of a max-size map, n=31 interleaved,
  outputs identical to v1): duplicate chain w3 +7.0%, w4 +9.3%,
  late-heavy (dense w<=63 plus one final w100 edge to the last node)
  +6.4%, random dense w<=63 +11.6%, grid w1 +7.2%, grid w1-9 +5.1%
  (n=41 rerun), duplicate chain w127 +4.8%. No regressions.
- Dial max-weight gate on the practice file: full `max()` over the
  strided weight slice of every `M>=2N` map costs ~1.32 ms; the exact
  3-point probe (first/middle/last weight >= 64 proves max >= 64)
  cuts that to ~0.14 ms, and the slice still decides every map the
  probe cannot rule out.
- Parse: `decode("ascii")` + `str.translate` beat
  `bytes.translate` + `decode()` by +8-11% paired on the practice file.
- Correctness: 520 random maps cross-checked against an independent
  reference Dijkstra; CRLF, BOM+CRLF, CR-only, BOM+CR, mixed
  separators, double spaces, tabs, leading zeros and `+` signs all
  produce identical output. No-args with no `/input` file exits 0 in
  ~32-65 ms with stdin left open (never read).

## License

MIT — see `LICENSE`.
