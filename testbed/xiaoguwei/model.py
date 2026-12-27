"""X1: three independent demand days on one georeferenced synthetic skeleton."""
from bisect import bisect_right
from collections import Counter, defaultdict
from math import dist, pi
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from layout import HERE, RINGS, nx, routes
sys.path.insert(0, str(HERE.parents[2]/"epanet3-macos-ios/scripts"))
import bagua_pumps as engine
from bagua_a2 import require, sections

TYPES = ("DORM", "CLASS", "DINING", "HOME", "SHOP")
DAILY = {"weekday": (12000, 4700, 3800, 4800, 2700),
         "weekend": (11100, 1200, 3100, 5100, 3100),
         "vacation": (3200, 450, 1300, 4600, 1850)}
SHAPE = {
    "DORM": [6,4,3,3,3,5,14,23,17,8,6,7,10,9,7,6,8,12,14,13,16,22,24,14],
    "CLASS": [1,1,1,1,1,1,3,10,21,25,24,18,8,9,20,23,22,15,6,8,9,7,3,1],
    "DINING": [1,1,1,1,2,9,18,22,12,9,17,29,32,16,7,9,16,27,28,13,8,6,3,2],
    "HOME": [5,4,3,3,3,5,11,19,20,14,12,12,13,10,8,8,10,13,16,19,21,18,13,8],
    "SHOP": [3,2,2,2,2,3,5,8,10,13,15,17,18,17,16,14,15,17,20,21,19,15,9,5],
}


def network():
    paths, graphs, coords = routes()
    outer = paths["外环"]
    inlets = [min(outer, key=lambda n: coords[n][0]), max(outer, key=lambda n: coords[n][0])]
    occurrences = Counter(n for k, seq in paths.items() for n in (seq[:-1] if k in RINGS else seq))
    keep = {n for n, count in occurrences.items() if count > 1} | set(inlets)
    xy, pipes, geometry = {}, [], []
    plan = [["pipe", "corridor", "from", "to", "length_m", "diameter_mm", "osm_ways", "bridge_review"]]
    weights = Counter()
    street = {}
    for k, seq in paths.items():
        g = graphs[k.split("-")[0]]
        if k in RINGS:
            start = next(i for i, n in enumerate(seq) if n in keep)
            seq = seq[start:-1]+seq[:start+1]
        assert seq[0] in keep and seq[-1] in keep
        anchors = [i for i, n in enumerate(seq) if n in keep]
        for left, right in zip(anchors, anchors[1:]):
            part = seq[left:right+1]
            edge = [g[n][m] for n, m in zip(part, part[1:])]
            s = [0.]
            for e in edge:
                s.append(s[-1]+e["length"])
            count = max(1, round(s[-1]/104))
            node = "J"+str(part[0])
            xy[node] = coords[part[0]]
            for j in range(count):
                a, b = s[-1]*j/count, s[-1]*(j+1)/count
                key = f"P{len(pipes)+1:04d}"
                if j == count-1:
                    end = "J"+str(part[-1])
                    xy[end] = coords[part[-1]]
                else:
                    i = bisect_right(s, b)-1
                    f = (b-s[i])/(s[i+1]-s[i])
                    end = "S"+key[1:]
                    xy[end] = tuple(round(x+(y-x)*f, 3) for x, y in zip(coords[part[i]], coords[part[i+1]]))
                verts = [coords[n][:2] for n, pos in zip(part, s) if a+.002 < pos < b-.002]
                shape = [xy[node][:2], *verts, xy[end][:2]]
                length = sum(dist(p, q) for p, q in zip(shape, shape[1:]))
                require(abs(length-(b-a)) < .01 and length > .5, (key, length))
                geometry.extend([key, *p] for p in verts)
                dn = {"外环": 500, "中环": 400, "内环": 300}.get(k, 300)
                pipes.append([key, node, end, round(length, 3), dn, 130, 0, "OPEN"])
                overlap = [e for i, e in enumerate(edge) if s[i] < b and s[i+1] > a]
                ways = "|".join(dict.fromkeys(e["way"] for e in overlap))
                crossing = int(any(e["bridge"] or e["layer"] != "0" for e in overlap))
                plan.append([key, k, node, end, round(length, 3), dn, ways, crossing])
                for n in (node, end):
                    weights[n] += length/2
                    street.setdefault(n, k)
                node = end
    graph = nx.Graph()
    graph.add_edges_from((r[1], r[2]) for r in pipes)
    require(nx.is_connected(graph) and len(graph.edges) == len(pipes) and
            len(pipes)-len(xy)+1 == 19 and 300 <= len(xy) <= 498, "Graph inventory")
    require(len(set(p[:2] for p in xy.values())) == len(xy), "Coincident positions")
    pattern = {}
    for n, k in street.items():
        x, y, _ = xy[n]
        block = int(x//320)+int(y//280)
        options = {"外环": ("HOME", "DORM", "DORM", "SHOP"), "内环": ("CLASS", "SHOP", "DINING"),
                   "中环": ("DORM", "CLASS", "DINING", "DORM")}.get(k, TYPES)
        pattern[n] = options[block % len(options)]
    for reservoir, host, offset in zip(("WEST", "EAST"), inlets, (-80, 80)):
        node = "J"+str(host)
        x, y, _ = xy[node]
        xy[reservoir] = (round(x+offset, 3), y, 0)
        pipes.append(["IN_"+reservoir, reservoir, node, 80, 600, 135, 0, "OPEN"])
        plan.append(["IN_"+reservoir, "synthetic", reservoir, node, 80, 600, "", 0])
    return xy, pipes, geometry, weights, pattern, plan


def make(day, xy, pipes, geometry, weights, pattern):
    total = Counter()
    for n, k in pattern.items():
        total[k] += weights[n]
    require(set(total) == set(TYPES), "Demand classes")
    target = dict(zip(TYPES, DAILY[day]))
    lines = ["[TITLE]", f"Xiaoguwei X1 {day} synthetic | EPSG:32649",
             "; Roads (c) OpenStreetMap contributors, ODbL. Modified Copernicus DEM GLO-30."]
    def group(label, rows):
        lines.extend(["", "["+label+"]"])
        lines.extend(" ".join(map(str, r)) for r in rows)
    group("JUNCTIONS", [[n, xy[n][2], f"{target[k]*weights[n]/total[k]/86.4:.12f}", k] for n,k in pattern.items()])
    group("RESERVOIRS", [["WEST", 53], ["EAST", 53]])
    group("PIPES", pipes)
    curves = []
    for k, raw in SHAPE.items():
        v = raw.copy()
        if day != "weekday" and k in ("DORM", "DINING"):
            for hour in range(5, 10):
                v[hour] -= .7*raw[hour]
                v[hour+1] += .7*raw[hour]
        for j in range(0, 24, 6):
            curves.append([k, *[f"{24*x/sum(v):.12f}" for x in v[j:j+6]]])
    group("PATTERNS", curves)
    lines += ["[OPTIONS]", "UNITS LPS", "HEADLOSS H-W", "ACCURACY 0.000001", "TRIALS 100",
              "[TIMES]", "DURATION 24:00", "HYDRAULIC TIMESTEP 0:15", "PATTERN TIMESTEP 1:00",
              "REPORT TIMESTEP 0:15"]
    group("COORDINATES", [[k, x, y] for k, (x,y,_) in xy.items()])
    group("VERTICES", geometry)
    return "\n".join(lines)+"\n[END]\n"


def verify(day, text, tmp):
    rows = sections(text)
    wants = engine.demands(rows)
    a, b = [engine.run(tmp, text, exe) for exe in ("ep22", "ep30")]
    engine.compare(a, b, text)
    report = [["engine", "elapsed_h", "west_Lps", "east_Lps", "min_m", "min_node", "max_m",
               "max_mps", "min_abs_mps", "below_0.1_mps", "continuity_max_Lps"]]
    results = []
    for exe, tr in (("ep22", a), ("ep30", b)):
        records = []
        for t in engine.TIMES:
            q, p = tr[t]["L"], tr[t]["N"]
            balance = defaultdict(float)
            speeds = []
            for key, n, m, _, d, *_ in rows["[PIPES]"]:
                balance[n] -= q[key]
                balance[m] += q[key]
                speeds.append(abs(q[key])*4000/pi/float(d)**2)
            err = max(abs(balance[n]-v[t//3600 % 24]) for n, v in wants.items())
            low = min(wants, key=p.get)
            rec = [exe, t/3600, q["IN_WEST"], q["IN_EAST"], p[low], low, max(p[n] for n in wants),
                   max(speeds), min(speeds), sum(v<.1 for v in speeds), err]
            require(err < .002 and min(rec[2:4]) > 0 and p[low] > 0, rec)
            if t < 86400:
                records.append(rec)
        report.extend(records)
        west, east = [sum(r[i] for r in records)*.9 for i in (2,3)]
        require(abs(west+east-sum(DAILY[day])) < .02, day)
        results.append([day, exe, len(wants)+2, len(rows["[PIPES]"]), len(rows["[VERTICES]"]),
                        sum(float(r[3]) for r in rows["[PIPES]"])/1000, west, east, west+east,
                        min(r[4] for r in records), max(r[6] for r in records), max(r[7] for r in records),
                        max(r[-1] for r in records)])
    return results, report


def build(tmp):
    engine.compile_tools(tmp)
    *net, plan = network()
    files = {"corridors.csv": engine.table(plan)}
    xy, _, _, _, profiles = net
    ledger = {n: [n, profiles[n], *xy[n]] for n in profiles}
    summary = [["day", "engine", "nodes", "pipes", "vertices", "km", "west_m3", "east_m3", "sum_m3",
                "min_m", "max_m", "peak_mps", "continuity_max_Lps"]]
    for day in DAILY:
        text = make(day, *net)
        daily = Counter()
        for node, z, q, k in sections(text)["[JUNCTIONS]"]:
            ledger[node].append(float(q)*86.4)
            daily[k] += float(q)*86.4
        require(all(abs(daily[k]-v) < .000001 for k,v in zip(TYPES, DAILY[day])), day)
        rows, details = verify(day, text, tmp)
        print(rows[-1])
        summary.extend(rows)
        files[f"X1-{day}.inp"] = text
        files[f"X1-{day}.csv"] = engine.table(details)
    files["summary.csv"] = engine.table(summary)
    files["services.csv"] = engine.table([["node", "class", "east", "north", "z_m",
                                           *[day+"_m3" for day in DAILY]], *ledger.values()])
    return files


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        files = build(Path(d))
    for name, data in files.items():
        path = HERE/name
        if not path.exists() and sys.argv[1:] == ["--write"]:
            with path.open("x") as f:
                f.write(data)
        require(path.read_text() == data, name)
