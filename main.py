"""Road networks: multi-source Dijkstra, fastest-python entry (v7).

Input : T, then per map: N M S, S hub ids, M directed edges (u v w).
Output: per map "<reachable> <sum of nearest-hub distances>".

Run modes:
  python3 -P -s main.py              -> one /input/<id>.in -> /output/<id>.out
                                        (no /input file: exit 0, stdin unread)
  python3 -P -s main.py in out       -> explicit paths
  python3 -P -s main.py <id>         -> bare id (/input/<id>.in, else ./<id>.in)
  python3 -P -s main.py path.in      -> path.out next to it
Stdlib only.
"""

import gc
import os
import sys
from _heapq import heappop, heappush
from _json import make_scanner

gc.disable()

_INF = 1 << 62
# Whitespace -> comma, so the token stream becomes a JSON array body.
# CR is mapped to a comma (never deleted: a lone CR between tokens is a
# separator, deleting it would merge the neighbouring numbers).
# Measured: decode("ascii") + str.translate beats bytes.translate+decode.
_WS_TO_COMMA = str.maketrans(" \t\n\r\x0b\x0c", ",,,,,,")


class _ScanCtx:
    """Minimal context object for _json.make_scanner."""

    __slots__ = (
        "object_hook",
        "object_pairs_hook",
        "parse_int",
        "parse_float",
        "parse_constant",
        "strict",
    )

    def __init__(self):
        self.object_hook = None
        self.object_pairs_hook = None
        self.parse_int = int
        self.parse_float = float
        self.parse_constant = float
        self.strict = True


_scan = make_scanner(_ScanCtx())


def parse(data):
    """Parse all ints in *data* (bytes) into a list.

    Fast path: whitespace -> comma, wrap in [], _json scanner (C speed).
    Any deviation (double spaces, leading zeros, '+' signs, underscores,
    stray bytes) makes the scanner fail or stop early; then fall back to
    split()/int(), which is exact for every whitespace-separated int stream.
    """
    # BOM first, before the CR branch: a BOM must never reach the scanner
    # or the fallback int() of the first token.
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    if b"\r" in data:
        # Normalise CRLF to LF; a lone CR survives and is mapped to a
        # comma by the translate table below.
        data = data.replace(b"\r\n", b"\n")
    if not data:
        return []
    try:
        # Non-ASCII bytes raise here and take the exact fallback below.
        text = "[" + data.decode("ascii").strip().translate(_WS_TO_COMMA) + "]"
        values, end = _scan(text, 0)
        if end != len(text):
            raise ValueError("trailing data")
        return values
    except Exception:
        return list(map(int, data.split()))


def heap_solve(n, adj, hubs):
    """Packed-heap Dijkstra. Edge = (w<<13)|v, heap item = (dist<<13)|node
    (n <= 5000 < 8192, so 13 bits hold a node id)."""
    dist = [_INF] * n
    heap = []
    push = heappush
    pop = heappop
    ds = dist
    aj = adj
    for h in hubs:
        if 0 <= h < n and ds[h]:
            ds[h] = 0
            push(heap, h)
    cnt = 0
    total = 0
    while heap:
        x = pop(heap)
        u = x & 8191
        if ds[u] < 0:  # settled already; this heap entry is stale
            continue
        # First pop of a node is its final distance (heap order), so mark
        # it settled with -1: stale entries are skipped above and no
        # relaxation can improve a settled node (nd >= 0 > -1).
        ds[u] = -1
        d = x >> 13
        cnt += 1
        total += d
        if cnt == n:  # early exit: every node settled
            break
        for e in aj[u]:
            v = e & 8191
            nd = d + (e >> 13)
            if nd < ds[v]:
                ds[v] = nd
                push(heap, (nd << 13) | v)
    return cnt, total


def dial_solve(n, adj, hubs):
    """Dial's algorithm, circular buckets of width 64.

    Only called when every edge weight is < 64 (pre-gated by the caller),
    which is what makes a 64-wide circular bucket exact: queued distances
    always lie in [cur, cur+63]. Returns None to abort (caller restarts
    with the heap) when empty-bucket scanning exceeds the budget
    512 + settled//2 -- sparse distance fronts (e.g. a w=3/w=4 chain)
    are cheaper on the heap than scanning empty buckets.
    """
    dist = [_INF] * n
    buckets = [[] for _ in range(64)]
    live = 0
    first = buckets[0]
    for h in hubs:
        if 0 <= h < n and dist[h]:
            dist[h] = 0
            first.append(h)
            live += 1
    cnt = 0
    total = 0
    cur = 0
    empty = 0
    bk = buckets
    ds = dist
    aj = adj
    while live:
        b = bk[cur & 63]
        if not b:
            empty += 1
            if empty > 512 + (cnt >> 1):
                return None
            cur += 1
            continue
        orig = len(b)
        live -= orig
        # Iterating the list itself: zero-weight pushes land in this same
        # bucket and are picked up by the iterator at the correct cur.
        for u in b:
            if ds[u] < 0:  # settled already; stale bucket entry
                continue
            ds[u] = -1  # settled (see heap_solve); blocks re-relaxation
            cnt += 1
            total += cur
            if cnt == n:  # early exit
                return cnt, total
            for e in aj[u]:
                v = e & 8191
                nd = cur + (e >> 13)
                if nd < ds[v]:
                    ds[v] = nd
                    bk[nd & 63].append(v)
                    live += 1
        # Zero-weight pushes were consumed by the loop above; uncount them.
        live -= len(b) - orig
        del b[:]
        cur += 1
    return cnt, total


def solve(a):
    """Solve all maps in int list *a*; return the output text."""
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
        if n <= 0 or s <= 0:
            append("0 0")
            p = end
            continue
        if m <= 0:
            append("%d 0" % len({h for h in hubs if 0 <= h < n}))
            p = end
            continue
        # Dial gate (all conditions required): dense enough (m >= 2n) and
        # max edge weight of this map's segment < 64, checked BEFORE any
        # Dial work so a single heavy edge (even the very last one) sends
        # the map straight to the heap -- no useless Dial restart. The
        # exact gate is max() over the strided weight slice; a 3-point
        # probe first proves max >= 64 cheaply on most heavy maps.
        use_dial = False
        if m >= 2 * n:
            if a[p + 2] < 64 and a[end - 1] < 64 and a[p + 2 + 3 * (m // 2)] < 64:
                use_dial = max(a[p + 2:end:3]) < 64
        adj = [[] for _ in range(n)]
        aj = adj
        for u, v, w in zip(a[p:end:3], a[p + 1:end:3], a[p + 2:end:3]):
            aj[u].append((w << 13) | v)
        p = end
        result = dial_solve(n, adj, hubs) if use_dial else None
        if result is None:
            result = heap_solve(n, adj, hubs)
        append("%d %d" % result)
    return "\n".join(out) + "\n" if out else ""


def resolve_paths(argv):
    """Return (input_path, output_path), or None for a silent exit 0."""
    if len(argv) >= 2:
        return argv[0], argv[1]
    if len(argv) == 1:
        arg = argv[0]
        if "/" in arg or arg.endswith(".in"):
            if arg.endswith(".in"):
                return arg, arg[:-3] + ".out"
            return arg, arg + ".out"
        # Bare id.
        candidate = "/input/" + arg + ".in"
        if os.path.exists(candidate):
            return candidate, "/output/" + arg + ".out"
        if os.path.exists(arg + ".in"):
            return arg + ".in", arg + ".out"
        return candidate, "/output/" + arg + ".out"
    # No args: exactly one /input/<id>.in -> /output/<id>.out. Without an
    # input file, exit 0 immediately and never touch stdin.
    try:
        names = [name for name in os.listdir("/input") if name.endswith(".in")]
    except OSError:
        return None
    if not names:
        return None
    names.sort()
    name = names[0]
    return "/input/" + name, "/output/" + name[:-3] + ".out"


def main(argv):
    paths = resolve_paths(argv)
    if paths is None:
        return 0
    in_path, out_path = paths
    with open(in_path, "rb") as fh:
        data = fh.read()
    text = solve(parse(data))
    parent = os.path.dirname(out_path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w") as fh:
        fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
