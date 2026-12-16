# Road Networks — Fastest Python Shortest Paths

![make.fun](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5.svg)
![rank](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/bayyubenjamin/32-road-networks-fastest-python/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5/bayyubenjamin/32-road-networks-fastest-python/reward.svg)

Bounty: https://make.fun/bounty/u-bryanphan-32-road-networks-fastest-python-shortest-38e299b5

Multi-source Dijkstra in pure Python 3.13 standard library: one run per map from all hubs at once, C-speed bulk parsing, a per-map branch chosen by local A/B medians (circular-bucket Dial for weights up to 16, tuple entries on small sparse maps, packed integer heap and adjacency elsewhere), and early exit once every node is settled.

## Run

The grader layout is read automatically: the single input file in `/input/` is solved and the answer is written to the matching file in `/output/`.

```sh
python3 -P -s main.py
```

For local testing, pass an input path and an optional output path; without an output path the answer goes to stdout:

```sh
python3 -P -s main.py input.in output.out
python3 -P -s main.py input.in
```

## Input and output

Input starts with the number of maps `T`. Each map gives `N M S`, then `S` hub nodes, then `M` directed edges `u v w`. For each map the output is one line with the number of nodes reachable from any hub and the sum of their shortest distances to the nearest hub.

Example input:

```text
1
5 6 2
0 3
0 1 4
1 2 2
3 2 1
2 4 5
0 4 10
3 1 10
```

Example output:

```text
5 11
```

## License

MIT. See `LICENSE`.
