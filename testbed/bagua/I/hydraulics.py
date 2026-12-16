"""BaguaTown I: connect the C station to D or H1 and verify the new hydraulic system."""
import csv
import heapq
import sys
from collections import defaultdict
from math import pi, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
BAGUA = HERE.parent
MAC = HERE.parents[3]/"epanet3-macos-ios"
sys.path.insert(0, str(MAC/"scripts"))
from bagua_a2 import INLETS, require, sections
from bagua_pumps import AREA, BOTTOM, PUMPS, SUCTION, TIMES, demands, pump_result, run
from bagua_zones import CLOSED, DAY, NIGHT, clock, connections, net_flows, night

PRVS = ("PRV_N", "PRV_S")
SEEDS = {"H1": "J1939924904", "H2": "J2032541117", "H3": "J1939924901",
         "L1": "J2032541207", "L2": "J7771908318"}


def layout(stage, suffix):
    """Retain the distribution pipe IDs/diameters, including the two service entrances."""
    source = "D" if stage == "I1" else "H1"
    folder = BAGUA/("D" if stage == "I1" else "H/reference")
    rows = sections((folder/f"BaguaTown-{source}-{suffix}.inp").read_text())
    station = sections((BAGUA/f"pumps/BaguaTown-C-{suffix}.inp").read_text())
    for key in ("[RESERVOIRS]", "[TANKS]", "[PUMPS]", "[CURVES]", "[ENERGY]"):
        rows[key] = station[key]
    for key, ids in (("[JUNCTIONS]", {"OUT", "SW"}), ("[PIPES]", {"TRUNK", "BAL"}),
                     ("[PATTERNS]", {"RUN"+k for k in PUMPS})):
        rows[key].extend(r for r in station[key] if r[0] in ids)
    for r in rows["[PIPES]"]:
        if r[0] in INLETS.values():
            r[1] = "OUT" if r[0] == "INLET" else "SW"
    coords = [r for r in rows["[COORDINATES]"] if r[0] not in INLETS]
    rows["[COORDINATES]"] = coords + [r for r in station["[COORDINATES]"] if r[0] in {"R01", "OUT", "SW", "T1"}]
    rows["[VERTICES]"].extend(r for r in station["[VERTICES]"] if r[0] in {"F1", "F2", "BAL"})
    ids = [r[0] for r in rows["[COORDINATES]"]]
    require(len(ids) == len(set(ids)) and set(ids) == demands(rows).keys() | {"R01", "T1"}, "Coordinates")
    tank, = rows["[TANKS]"]
    require(rows["[RESERVOIRS]"] == [["R01", str(SUCTION)]] and tank[:2] == ["T1", str(BOTTOM)]
            and tank[3:] == ["1", "6", "24", "0"], "Station boundary")
    if stage == "I2":
        with (BAGUA/"H/nodes.csv").open() as f:
            net = {r["node"]: int(r["net_metered_L"]) for r in csv.DictReader(f)
                   if r["day"] == "H1" and r["load"] == suffix.split("-")[0]}
        metered = {r[0]: float(r[2])*86400 for r in rows["[JUNCTIONS]"] if len(r) == 4 and r[3] != "OTHER"}
        require(net.keys() == metered.keys() and len(net) == 91 and
                all(abs(metered[k]-net[k]) < 1e-5 for k in net), "H1 net volumes")
    return rows


def render(rows, name, level):
    lines = ["[TITLE]", name+" | Synthetic 24h integrated network",
             "; Streets (c) OpenStreetMap contributors, ODbL. Copernicus GLO-30 DSM.",
             "; EPSG:32644 metres. KSB chart estimates and synthetic controls; see I/README.md."]
    for key in ("[JUNCTIONS]", "[RESERVOIRS]", "[TANKS]", "[PIPES]", "[PUMPS]", "[VALVES]",
                "[STATUS]", "[CONTROLS]", "[CURVES]", "[ENERGY]", "[PATTERNS]", "[EMITTERS]",
                "[OPTIONS]", "[TIMES]", "[REPORT]", "[COORDINATES]", "[VERTICES]"):
        if key in rows:
            lines.extend(["", key])
            for row in rows[key]:
                if key == "[TANKS]":
                    row = [*row[:2], f"{level:.8f}", *row[3:]]
                lines.append(" ".join(row))
    return "\n".join(lines)+"\n\n[END]\n"


def periodic(tmp, rows, name):
    """Iterate simulated days; no tuning of measured values or valve targets."""
    level = float(rows["[TANKS]"][0][2])
    for _ in range(40):
        text = render(rows, name, level)
        trace = run(tmp, text, "ep30")
        end = trace[86400]["N"]["T1"]
        if abs(end-level)*AREA < .001:
            return text, trace
        level = end
    raise ValueError(f"{name}: no cyclic tank solution")


def partition(rows):
    """Multi-source shortest paths inside each pressure zone (closed links excluded)."""
    with (BAGUA/"G/zones.csv").open() as f:
        zone = {r["node"]: r["district"] for r in csv.DictReader(f) if r["district"] != "source"}
    nodes = demands(rows).keys()-{"OUT", "SW"}
    graph = defaultdict(list)
    links = connections(rows)
    lengths = {k: round(float(length)*100) for k, _, _, length, *_ in rows["[PIPES]"]}
    for k, (a, b) in links.items():
        if k in CLOSED or k in PRVS or a not in nodes or b not in nodes:
            continue
        require(zone[a] == zone[b], k)
        # The inline isolation valve stays in the same block as its downstream junction.
        graph[a].append((b, lengths.get(k, 0)))
        graph[b].append((a, lengths.get(k, 0)))
    queue = [(0, area, n) for area, n in SEEDS.items()]
    heapq.heapify(queue)
    dma = {}
    while queue:
        distance, area, n = heapq.heappop(queue)
        if n in dma:
            continue
        dma[n] = area
        for other, length in graph[n]:
            if other not in dma:
                heapq.heappush(queue, (distance+length, area, other))
    require(dma.keys() == nodes and all(zone[n][0].upper() == d[0] for n, d in dma.items()), "DMA coverage")
    for group in [*SEEDS, "H", "L"]:
        members = {n for n, d in dma.items() if d.startswith(group)}
        seen, todo = set(), [min(members)]
        while todo:
            n = todo.pop()
            seen.add(n)
            todo.extend(j for j, _ in graph[n] if j in members and j not in seen)
        require(seen == members and len(members) >= 5, f"Disconnected or tiny DMA {group}")
    cuts = {}
    for k, (a, b) in links.items():
        left, right = dma.get(a, "WTP"), dma.get(b, "WTP")
        if left != right:
            cuts[k] = (left, right)
    require(CLOSED | set(PRVS) | set(INLETS.values()) <= cuts.keys(), "Boundary inventory")
    require(not ({"GV103", "GV104", "BV120"} & cuts.keys()), "Split isolation valve")
    return dma, cuts


def verify(name, text, trace, engine, expected, dma, cuts):
    rows = sections(text)
    req = demands(rows)
    z = {n: float(e) for n, e, *_ in rows["[JUNCTIONS]"]}
    links = connections(rows)
    links.update({k: (a, b) for k, a, b, *_ in rows["[PUMPS]"]})
    size = {k: float(d) for k, _, _, _, d, *_ in rows["[PIPES]"]}
    emit = {n: float(c) for n, c in rows.get("[EMITTERS]", [])}
    require(len(emit) == (8 if "I2" in name else 0), "Emitter inventory")
    speeds = defaultdict(list)
    for k, *values in rows["[PATTERNS]"]:
        if k.startswith("RUN"):
            speeds[k[3:]].extend(map(float, values))
    totals = defaultdict(float)
    station, pumps, districts = [], [], []
    depths = []
    peak = worst = highest = 0.
    lowest = float("inf")
    for index, (t, step) in enumerate(trace.items()):
        hour, stamp = t//3600 % 24, clock(t)
        p, q = step["N"], step["L"]
        require(p.keys() == req.keys() | {"R01", "T1"} and q.keys() == links.keys()
                and step["P"].keys() == PUMPS.keys() and step["S"].keys() == size.keys(), "IDs")
        depth = p["T1"]
        depths.append(depth)
        require(1 < depth < 6, f"Tank {stamp} {depth}")
        lowest = min(lowest, min(p[n] for n in req))
        highest = max(highest, max(p[n] for n in req))
        require(lowest > 0 and all(q[k] > 0 for k in INLETS.values()), f"Delivery {stamp}")
        for k, d in size.items():
            require(step["S"][k] == int(k not in CLOSED) and (k not in CLOSED or abs(q[k]) < .001), k)
            peak = max(peak, abs(q[k])*4000/(pi*d*d))
        for k in PRVS:
            a, b = links[k]
            status, setting = step["V"][k]
            target = NIGHT if night(t) else DAY
            require(status == (2 if engine == "ep30" else 1) and q[k] > 0 and
                    abs(setting+z[b]-target) < .001 and abs(p[b]-setting) < .001
                    and p[a]+z[a] > target+1, f"{engine} {k} {stamp}")
        for k, a, b, d, kind, _, loss in rows["[VALVES]"]:
            if kind == "TCV":
                v = q[k]*4000/(pi*float(d)**2)
                require(abs(p[a]+z[a]-p[b]-z[b]-float(loss)*v*abs(v)/19.62) < .0001, k)
        balance = net_flows(links, q)
        used, leak, transfer = defaultdict(float), defaultdict(float), defaultdict(float)
        for n, profile in req.items():
            loss = emit.get(n, 0)*sqrt(p[n])
            worst = max(worst, abs(balance[n]-profile[hour]-loss))
            if n in dma:
                used[dma[n]] += profile[hour]
                leak[dma[n]] += loss
        require(worst < .001, f"{engine} node balance {stamp}: {worst}")
        for k, (left, right) in cuts.items():
            transfer[left] -= q[k]
            transfer[right] += q[k]
        for area in SEEDS:
            residual = transfer[area]-used[area]-leak[area]
            require(abs(residual) < .002, f"{engine} {area} {stamp}: {residual}")
            districts.append([name, stamp, area, transfer[area], used[area], leak[area], residual])
        for group in ("H", "L"):
            require(abs(sum(transfer[d]-used[d]-leak[d] for d in SEEDS if d.startswith(group))) < .002,
                    f"Pressure zone {group} at {stamp}")
        power = 0.
        for k in PUMPS:
            result = pump_result(k, q[k], p["OUT"]+z["OUT"]-SUCTION, step["P"][k], speeds[k][hour])
            power += result[-1]
            pumps.append([name, stamp, k, *result])
        discharge = sum(q[k] for k in PUMPS)
        demand, losses = sum(used.values()), sum(leak.values())
        require(abs(discharge-demand-losses-q["BAL"]) < .002 and
                abs(discharge+transfer["WTP"]-q["BAL"]) < .002, f"Station balance {stamp}")
        if index+1 < len(TIMES):
            next_time = TIMES[index+1]
            seconds = next_time-t
            change = (trace[next_time]["N"]["T1"]-depth)*AREA
            require(abs(change-q["BAL"]*seconds/1000) < .001, f"{engine} storage {stamp}")
            for key, value in (("pump", discharge), ("use", demand), ("loss", losses), ("bal", q["BAL"])):
                totals[key] += value*(seconds/1000)
            totals["energy"] += power*(seconds/3600)
        station.append([name, stamp, discharge, demand, losses, q["INLET"], q["INLET2"], q["BAL"], depth, power])
    swing = (max(depths)-min(depths))*AREA
    change = (depths[-1]-depths[0])*AREA
    error = totals["pump"]-totals["use"]-totals["loss"]-change
    require(abs(totals["use"]-expected) < .001 and abs(error) < .02 and
            abs(change-totals["bal"]) < .02, f"{engine} daily balance {error} {totals}")
    require(abs(change) < .05 and swing > 150, f"{engine} tank swing {swing}, change {change}")
    require(20 <= lowest <= highest <= 70 and peak < 2, f"Limits {lowest} {highest} {peak}")
    return [name, engine, totals["pump"], totals["use"], totals["loss"], depths[0], change, swing,
            lowest, highest, peak, totals["energy"], worst, error], station, pumps, districts
