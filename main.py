from _heapq import heappop, heappush
from os import listdir
from sys import argv, stdout

try:
    from _json import make_scanner

    class _Ctx:
        object_hook = None
        object_pairs_hook = None
        parse_int = int
        parse_float = float
        parse_constant = None
        strict = True
        memo = {}

    _scan = make_scanner(_Ctx())
except Exception:
    _scan = None

_TABLE = bytes.maketrans(b" \t\r\n", b",,,,")


def main():
    try:
        name = listdir("/input")[0]
    except OSError:
        name = None
    if name is not None:
        with open("/input/" + name, "rb") as f:
            data = f.read()
        stem = name[:-3] if name.endswith(".in") else name
        out_path = "/output/" + stem + ".out"
    elif len(argv) > 1:
        with open(argv[1], "rb") as f:
            data = f.read()
        out_path = argv[2] if len(argv) > 2 else None
    else:
        return

    # Fast bulk parse: whitespace -> commas, then the C JSON scanner reads
    # the whole int list. Any non-canonical spacing (double spaces, CRLF,
    # leading zeros) makes the scanner reject it and we fall back to the
    # plain split/map parse, so correctness never depends on the fast path.
    a = None
    if _scan is not None:
        try:
            a = _scan("[" + data.translate(_TABLE).decode().strip(",") + "]", 0)[0]
        except Exception:
            a = None
    if a is None:
        a = list(map(int, data.split()))
    if not a:
        result = ""
    else:
        push = heappush
        pop = heappop
        lines = []
        append_line = lines.append
        idx = 1
        for _ in range(a[0]):
            n = a[idx]
            m = a[idx + 1]
            s = a[idx + 2]
            idx += 3
            hubs = a[idx:idx + s]
            idx += s
            end = idx + 3 * m
            us = a[idx:end:3]
            vs = a[idx + 1:end:3]
            ws = a[idx + 2:end:3]
            idx = end
            adj = [[] for _ in range(n)]
            dist = [1 << 62] * n
            count = 0
            total = 0
            # Branch choice is from local A/B medians: Dial (circular
            # buckets) wins ~8% when every weight is <= 16, tuple
            # adjacency/heap wins on small sparse maps where building
            # dominates, packed ints win everywhere else. The sampled
            # max check keeps the Dial test near-free on general maps.
            if m and max(ws[::16]) <= 16 and (maxw := max(ws)) <= 16:
                for u, v, w in zip(us, vs, ws):
                    adj[u].append((w << 13) | v)
                size = maxw + 1
                buckets = [[] for _ in range(size)]
                pending = 0
                for h in hubs:
                    if dist[h]:
                        dist[h] = 0
                        buckets[0].append(h)
                        pending += 1
                d = 0
                while pending and count < n:
                    b = buckets[d % size]
                    if not b:
                        d += 1
                        continue
                    while b:
                        u = b.pop()
                        pending -= 1
                        if dist[u] != d:
                            continue
                        count += 1
                        total += d
                        for e in adj[u]:
                            v = e & 8191
                            nd = d + (e >> 13)
                            if nd < dist[v]:
                                dist[v] = nd
                                buckets[nd % size].append(v)
                                pending += 1
                    d += 1
            elif n <= 1200 and m <= 6 * n:
                for u, v, w in zip(us, vs, ws):
                    adj[u].append((w, v))
                heap = []
                for h in hubs:
                    if dist[h]:
                        dist[h] = 0
                        push(heap, (0, h))
                while heap:
                    d, u = pop(heap)
                    if d != dist[u]:
                        continue
                    count += 1
                    total += d
                    if count == n:
                        break
                    for w, v in adj[u]:
                        nd = d + w
                        if nd < dist[v]:
                            dist[v] = nd
                            push(heap, (nd, v))
            else:
                for u, v, w in zip(us, vs, ws):
                    adj[u].append((w << 13) | v)
                heap = []
                for h in hubs:
                    if dist[h]:
                        dist[h] = 0
                        push(heap, h)
                while heap:
                    code = pop(heap)
                    u = code & 8191
                    d = code >> 13
                    if d != dist[u]:
                        continue
                    count += 1
                    total += d
                    if count == n:
                        break
                    for e in adj[u]:
                        v = e & 8191
                        nd = d + (e >> 13)
                        if nd < dist[v]:
                            dist[v] = nd
                            push(heap, (nd << 13) | v)
            append_line(f"{count} {total}")
        result = "\n".join(lines) + "\n"

    if out_path is None:
        stdout.write(result)
    else:
        with open(out_path, "w") as f:
            f.write(result)


if __name__ == "__main__":
    main()
