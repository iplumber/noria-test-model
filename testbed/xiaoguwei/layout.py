"""Trace one carriageway per ring and one route per selected radial corridor."""
import csv
from collections import defaultdict
from itertools import groupby
from math import dist
from pathlib import Path

import networkx as nx

HERE = Path(__file__).resolve().parent
RINGS = ("内环", "中环", "外环")


def source():
    graphs = defaultdict(nx.DiGraph)
    xyz = {}
    with (HERE/"streets.csv").open() as f:
        for way, rows in groupby(csv.DictReader(f), key=lambda r: r["way"]):
            last = None
            for r in rows:
                n = int(r["node"])
                p = tuple(float(r[k]) for k in ("east", "north", "dsm_m"))
                assert xyz.setdefault(n, p) == p
                street = r["street"][3:]
                k = street[:2] if street[:2] in RINGS else street
                if last is not None:
                    graphs[k].add_edge(last, n, way=way, street=street, length=dist(xyz[last][:2], p[:2]),
                                       bridge=r["bridge"], layer=r["layer"])
                last = n
    return graphs, xyz


def routes():
    graphs, xyz = source()
    paths = {}
    for k in RINGS:
        g = graphs[k]
        cycles = [c for c in nx.simple_cycles(g) if 250 < len(c) < 600]
        assert len(cycles) == 2
        c = min(cycles, key=lambda a: nx.path_weight(g, a+[a[0]], "length"))
        i = c.index(min(c))
        paths[k] = c[i:]+c[:i+1]
    for k, g in graphs.items():
        if k in RINGS:
            continue
        candidates = []
        for a, b in zip(RINGS, RINGS[1:]):
            for n in sorted(set(paths[a]) & set(g)):
                for m in sorted(set(paths[b]) & set(g)):
                    for left, right in ((n, m), (m, n)):
                        if nx.has_path(g, left, right):
                            line = nx.shortest_path(g, left, right, weight="length")
                            candidates.append((nx.path_weight(g, line, "length"), line))
            if candidates:
                paths[k+"-"+a] = min(candidates)[1]
                candidates.clear()
    return paths, graphs, xyz


if __name__ == "__main__":
    paths, graphs, xyz = routes()
    for k, g in graphs.items():
        print(k, [len(set(paths[a]) & set(g)) for a in RINGS], [len(p) for key,p in paths.items() if key.split("-")[0]==k])
