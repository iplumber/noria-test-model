"""BaguaTown distribution corridors. The streets are real; all pipes are fictional."""
import csv
from collections import defaultdict
from math import ceil, dist
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# One side of divided streets only. Stop at the urban fringe.
RINGS = {
    1: [183586177],
    2: [183586157, 832449739],
    3: [183586149, 1311243095, 1311243098, 1311243100, 1311243102,
        1311243105, 1311243106, 1311243108],
    4: [183586155, 192717268, 832449754],
}
RADIALS = [183586147, 183586151, 183586153, 183586168, 183586172,
           183589746, 192717245, 192717271, 832449740, 832449756]
LANES = [192717250, 192717252, 192717258, 192717260, 192717263, 192717264,
         794759129, 1049074515, 1311243096, 1311243097, 1311243099, 1311243101,
         1311243103, 1311243104, 1311243107, 1311243109]
SPURS = [192717254, 832449751, 832449757, 832449759, 1313952962, 794759125]

# Deliberate pipe junctions under two roundabouts, not a global snapping tolerance.
CONNECTION = {8208892726: 8208892737, 2032541201: 8208892737, 8208892731: 8208892737,
              7771908239: 7432437300, 7432437313: 7432437300}
INLET = 1939924904


def length(points):
    return sum(dist(a[:2], b[:2]) for a, b in zip(points, points[1:]))


def divide(points, limit):
    """Add service takeoffs along long sections, preserving every street bend."""
    count = ceil(length(points) / limit)
    for remaining in range(count, 1, -1):
        left = length(points) / remaining
        for i, (a, b) in enumerate(zip(points, points[1:])):
            segment = dist(a[:2], b[:2])
            if left <= segment:
                cut = tuple(round(u + (v - u) * left / segment, 2) for u, v in zip(a, b))
                yield points[:i + 1] + [cut]
                points = [cut] + points[i + 1:]
                break
            left -= segment
    yield points


def layout():
    ways = defaultdict(list)
    xyz = {}
    with (ROOT / "common/streets.csv").open(encoding="utf8") as f:
        for row in csv.DictReader(f):
            n = int(row["node"])
            xyz[n] = tuple(float(row[k]) for k in ("easting_m", "northing_m", "dsm_m"))
            ways[int(row["way"])].append((int(row["seq"]), CONNECTION.get(n, n)))
    used = [w for ring in RINGS.values() for w in ring] + RADIALS + LANES + SPURS
    adjacency = defaultdict(dict)
    for w in sorted(used):
        line = ways[w]
        if len(line) < 2:
            raise ValueError(f"Missing street {w}")
        for (i, a), (j, b) in zip(line, line[1:]):
            if j != i + 1 or a == b or b in adjacency[a]:
                raise ValueError(f"Check street {w}, segment {i}")
            adjacency[a][b] = adjacency[b][a] = w
    # Only branches and termini are hydraulic junctions. Keep degree-two points
    # as vertices, even where OSM splits the same street into multiple ways.
    ends = {n for n, neighbors in adjacency.items() if len(neighbors) != 2}
    nodes = {f"J{n}": xyz[n] for n in sorted(ends)}
    pipes = []
    seen = set()
    for start in sorted(ends):
        for neighbor in sorted(adjacency[start]):
            if (start, neighbor) in seen:
                continue
            prev, curr = start, neighbor
            points, streets = [xyz[start]], []
            while True:
                seen.update([(prev, curr), (curr, prev)])
                points.append(xyz[curr])
                streets.append(adjacency[prev][curr])
                if curr in ends:
                    break
                nxt, = adjacency[curr].keys() - {prev}
                prev, curr = curr, nxt
            parts = list(divide(points, 390))
            a = f"J{start}"
            for i, part in enumerate(parts):
                b = f"J{curr}" if i == len(parts) - 1 else f"S{start}_{neighbor}_{i}"
                nodes[b] = part[-1]
                pipes.append((a, b, part, tuple(dict.fromkeys(streets))))
                a = b
    if len(seen) != sum(map(len, adjacency.values())):
        raise ValueError("Unserved closed ring")
    return nodes, pipes
