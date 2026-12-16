"""Multi-source shortest paths on directed road networks.

Input:  T maps; each map is ``N M S``, then S hub ids, then M directed
        edges ``u v w`` (0 <= w <= 10**6; self-loops and parallel edges
        are allowed).  Node ids may be 0-based or 1-based.
Output: one line per map, ``reachable_count distance_sum``, where the
        distance of a node is its shortest distance from the nearest hub.

Run contract: ``python3 -P -s main.py`` reads the single ``/input/<id>.in``
file and writes ``/output/<id>.out`` (exit 0 when /input is empty, stdin
is never touched).  For local testing, ``main.py <input> <output>`` uses
the given paths instead, and ``main.py <input>`` writes to stdout.
"""

import gc

gc.disable()

import os
import sys
from _heapq import heappop, heappush, heapify
from _json import make_scanner

_INF = 1 << 62
_MASK = 8191  # node ids fit in 13 bits (N <= 5000)
_WS_TO_COMMA = bytes.maketrans(b" \t\n\r\v\f", b",,,,,,")


class _ScannerContext:
    """Minimal context object for the C JSON scanner (ints only)."""

    object_hook = None
    object_pairs_hook = None
    parse_int = int
    parse_float = float
    parse_constant = None
    strict = True
    memo = {}


_scan = make_scanner(_ScannerContext())


def parse(data):
    """Parse every integer in *data* (bytes) into a list, fast.

    Whitespace is translated to commas and the result is read as one JSON
    array by the C scanner.  A UTF-8 BOM is stripped and CRLF is
    normalised to LF first; a lone CR is kept as a separator (it becomes
    a comma), never deleted, so it cannot merge two numbers.  If the
    scanner fails or stops before the end of the array (odd spacing,
    ``+`` signs, leading zeros, ...), fall back to the exact
    ``list(map(int, data.split()))``.
    """
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    if not data:
        return []
    body = data
    if b"\r\n" in body:
        body = body.replace(b"\r\n", b"\n")
    text = body.translate(_WS_TO_COMMA).strip(b",").decode()
    if not text:
        return []
    wrapped = "[" + text + "]"
    try:
        values, end = _scan(wrapped, 0)
    except Exception:
        return list(map(int, data.split()))
    if end != len(wrapped):
        return list(map(int, data.split()))
    return values


def _run_heap(adj, dist, heap, count, total, n):
    """Packed-heap Dijkstra; heap items are ``(dist << 13) | node``.

    Settled nodes are marked by setting ``dist[node] = -1``, which also
    makes every later relaxation into them fail the ``nd < dist[v]``
    test, so no separate visited array is needed.
    """
    pop = heappop
    push = heappush
    mask = _MASK
    while heap:
        packed = pop(heap)
        node = packed & mask
        d = packed >> 13
        if d != dist[node]:
            continue  # stale entry, or node already settled (dist == -1)
        dist[node] = -1
        count += 1
        total += d
        if count == n:
            break
        for edge in adj[node]:
            v = edge & mask
            nd = d + (edge >> 13)
            if nd < dist[v]:
                dist[v] = nd
                push(heap, (nd << 13) | v)
    return count, total


def _run_dial(adj, dist, hubs, n):
    """Dial's algorithm with a circular bucket array of width 64.

    Only used when every edge weight is < 64, so all queued distances lie
    in ``[cur, cur + 63]`` and ``dist & 63`` is a collision-free bucket
    index.  Zero-weight edges push into the current bucket, which is
    drained with a ``while bucket`` loop so those nodes are settled at
    the same distance before ``cur`` advances.

    If scanning empty buckets costs more than ``512 + settled // 2``
    steps in total (sparse distance gaps), abort and hand the remaining
    frontier to the packed heap instead of scanning on.
    """
    buckets = [[] for _ in range(64)]
    bucket_append = [bucket.append for bucket in buckets]
    pending = 0
    for h in hubs:
        if dist[h] != 0:
            dist[h] = 0
            buckets[0].append(h)
            pending += 1
    count = 0
    total = 0
    cur = 0
    empty_scans = 0
    mask = _MASK
    while pending and count < n:
        bucket = buckets[cur & 63]
        if not bucket:
            empty_scans += 1
            if empty_scans > 512 + count // 2:
                heap = []
                for rest in buckets:
                    for node in rest:
                        d = dist[node]
                        if d != -1:
                            heap.append((d << 13) | node)
                heapify(heap)
                return _run_heap(adj, dist, heap, count, total, n)
            cur += 1
            continue
        while bucket:
            node = bucket.pop()
            pending -= 1
            if dist[node] != cur:
                continue  # stale entry, or already settled
            dist[node] = -1
            count += 1
            total += cur
            if count == n:
                return count, total
            for edge in adj[node]:
                v = edge & mask
                nd = cur + (edge >> 13)
                if nd < dist[v]:
                    dist[v] = nd
                    bucket_append[nd & 63](v)
                    pending += 1
        cur += 1
    return count, total


def solve(data):
    """Return the output text for one input file's bytes."""
    a = parse(data)
    if not a:
        return ""
    t = a[0]
    p = 1
    out = []
    append = out.append
    for _ in range(t):
        n = a[p]
        m = a[p + 1]
        s = a[p + 2]
        p += 3
        hubs = a[p:p + s]
        p += s
        end = p + 3 * m
        if not hubs or n == 0:
            # No source can reach anything; skip slicing and building
            # the graph entirely.
            p = end
            append("0 0")
            continue
        us = a[p:end:3]
        vs = a[p + 1:end:3]
        ws = a[p + 2:end:3]
        p = end

        # n + 1 slots so both 0-based (0..n-1) and 1-based (1..n) ids
        # fit; the unused slot is isolated and never settled, and the
        # reachable maximum is n either way.
        adj = [[] for _ in range(n + 1)]
        for u, v, w in zip(us, vs, ws):
            adj[u].append((w << 13) | v)

        dist = [_INF] * (n + 1)

        # Dial only pays off on dense-enough maps with small weights.
        # Probe three weights first; only if all look small is the full
        # strided max() scan worth doing, before any Dial work starts.
        use_dial = False
        if m >= 2 * n and m:
            if ws[0] < 64 and ws[m // 2] < 64 and ws[-1] < 64:
                use_dial = max(ws) < 64

        if use_dial:
            count, total = _run_dial(adj, dist, hubs, n)
        else:
            heap = []
            for h in hubs:
                if dist[h] != 0:
                    dist[h] = 0
                    heap.append(h)  # (0 << 13) | h
            heapify(heap)
            count, total = _run_heap(adj, dist, heap, 0, 0, n)
        append(f"{count} {total}")
    return "\n".join(out) + ("\n" if out else "")


def _process(input_path, output_path):
    with open(input_path, "rb") as f:
        data = f.read()
    result = solve(data)
    if output_path is None:
        sys.stdout.write(result)
        sys.stdout.flush()
    else:
        # Binary write: the result is plain ASCII digits, so there is
        # no need for the text layer's encoding/newline translation.
        f = open(output_path, "wb")
        f.write(result.encode())
        f.close()


def main():
    argv = sys.argv
    if len(argv) > 1:
        _process(argv[1], argv[2] if len(argv) > 2 else None)
    else:
        try:
            names = os.listdir("/input")
        except OSError:
            return
        inputs = sorted(name for name in names if name.endswith(".in"))
        if not inputs:
            return
        os.makedirs("/output", exist_ok=True)
        for name in inputs:
            _process("/input/" + name, "/output/" + name[:-3] + ".out")
    # Output is written and closed (or stdout flushed) above; skip the
    # CPython teardown, which is worth several percent on short runs.
    os._exit(0)


if __name__ == "__main__":
    main()
