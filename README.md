# Road Networks — Fastest Python Shortest Paths

[![make.fun · u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5.svg)](https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5)
[![rank](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/bayyubenjamin/32-road-networks-fastest-python/rank.svg)](https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5)
[![reward](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/bayyubenjamin/32-road-networks-fastest-python/reward.svg)](https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5)

Entry for the make.fun bounty
[u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5](https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5):
multi-source Dijkstra over directed road networks, in pure Python 3.13
standard library, tuned end to end — parsing, graph build, the search
itself, and even interpreter teardown.

## Problem

The input holds `T` maps. Each map gives `N M S` (nodes, directed edges,
hubs), then `S` hub ids, then `M` edges `u v w` with `0 <= w <= 10^6`.
Self-loops and parallel edges may occur. For every map the program prints
one line:

```
<reachable_count> <distance_sum>
```

where a node's distance is its shortest distance from the nearest hub,
and unreachable nodes are excluded from both numbers.

## How to run

Judge contract (reads the single `/input/<id>.in`, writes
`/output/<id>.out`, exits 0 when `/input` is empty, never reads stdin):

```sh
python3 -P -s main.py
```

Local testing with explicit paths:

```sh
python3 -P -s main.py input.in output.out
python3 -P -s main.py input.in          # writes to stdout instead
```

Example input:

```
1
4 4 1
0
0 1 5
1 2 7
0 2 20
2 3 1
```

Output (distances 0, 5, 12, 13):

```
4 30
```

## Why it is fast

- **Bulk parsing.** The whole file is translated whitespace-to-comma and
  read as one JSON integer array by CPython's C scanner
  (`_json.make_scanner`), with an exact `list(map(int, data.split()))`
  fallback whenever the scanner fails or stops early. A UTF-8 BOM is
  stripped, CRLF is normalised, and a lone CR stays a separator so it can
  never glue two numbers together.
- **Packed edges.** Adjacency is a list of lists of single ints,
  `(w << 13) | v`, built by zipping the three strided slices of the flat
  integer array — no tuples, no per-edge objects.
- **Packed heap.** The Dijkstra frontier is `_heapq` over single ints,
  `(dist << 13) | node`; settled nodes are marked `dist = -1`, which
  doubles as the visited test, and the search stops as soon as every
  node is settled.
- **Dial's algorithm when it pays.** On maps with `m >= 2n` and every
  weight below 64 (checked with a three-point probe before the full
  max scan), a circular bucket array of width 64 replaces the heap.
  Zero-weight edges land in the current bucket and are drained before
  the distance advances. If empty-bucket scanning exceeds a budget of
  `512 + settled // 2`, the frontier is handed back to the heap, so
  sparse distance gaps can never make Dial the slow path.
- **No wasted cycles.** The cyclic garbage collector is disabled up
  front (the program builds no reference cycles), and after the output
  file is explicitly closed the process leaves through `os._exit(0)`,
  skipping CPython teardown.

## Verification and local benchmark

The solver was cross-checked against an independent reference Dijkstra
on 402 randomised maps (zero-weight edges, unreachable nodes, duplicate
hubs and parallel edges, self-loops, 0-based and 1-based ids, Dial and
heap paths, maps at the `N = 5000`, `M = 25000` limits) plus hand cases
covering UTF-8 BOM, CRLF, lone-CR separators, and messy spacing that
exercises the exact parse fallback. All outputs matched.

Subprocess wall time, median of 21 runs per profile after warmup,
measured locally on Python 3.12.3 (the entry itself targets 3.13 and
uses only the standard library):

| profile | input size | median |
| --- | ---: | ---: |
| mixed | 963,204 B | 89.11 ms |
| smallw | 547,126 B | 60.01 ms |
| sparse | 394,697 B | 46.47 ms |
| dense | 789,194 B | 72.08 ms |

## License

MIT — see [LICENSE](LICENSE).
