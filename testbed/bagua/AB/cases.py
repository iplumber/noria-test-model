"""Private definition and hydraulic checks for the first six Noria diagnostic tests."""
import sys
from collections import defaultdict
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
I = HERE.parent/"I"
sys.path.insert(0, str(I))
from hydraulics import (AREA, CLOSED, PRVS, SEEDS, TIMES, connections, demands, net_flows,
                        night, partition, render, require, run, sections)
from bagua_pumps import PUMPS, compare, table

# Random delivery IDs are stable for this edition. Never include this file in a test.
IDS = {"AB00": "DF907259", "AB01": "115889D7", "AB02": "02092DBF",
       "AB06-A": "0D7382BE", "AB06-B": "C20684C4", "AB06-C": "7F24C58F"}
ORIGINAL = (I/"I2-high-15000/BaguaTown-I2-high-15000.inp").read_text()
BASE = sections(ORIGINAL)
DMA, CUTS = partition(BASE)
KIND = {n: k[0] if k else "" for n, z, q, *k in BASE["[JUNCTIONS]"]}
USERS = [n for n, k in KIND.items() if k and k != "OTHER"]
Z = {n: float(z) for n, z, *_ in BASE["[JUNCTIONS]"]}
EMIT = {n: float(c) for n, c in BASE["[EMITTERS]"]}
EDGES = connections(BASE)
EDGES.update({p: (a, b) for p, a, b, *_ in BASE["[PUMPS]"]})
METERS = {k: {"PRV_N": "P074B", "PRV_S": "P106B"}.get(k, k) for k in CUTS if k not in CLOSED}
STEPS = TIMES[:-1]
AM = [t for t in STEPS if 8*3600 <= t < 12*3600]
NIGHT = [t for t in STEPS if night(t)]
WINDOWS = {"day": STEPS, "08-12": AM, "night": NIGHT, "00-08": STEPS[:32], "12-24": STEPS[48:]}
require(len(USERS) == 91 and len(AM) == 16 and len(STEPS) == 96 and len(METERS) == 19, "Base inventory")


def clock(t):
    return f"{t//3600:02}:{t//60%60:02}"


def head(case, trial, valve, hour):
    peak = 8 <= hour < 12
    if case == "AB06-A":
        return 1219 if peak else 1220.3
    if case == "AB06-C":
        return 1222.10 if peak else 1222.40
    if case == "AB06-B" and not trial:
        return 1236
    if case == "AB02" and trial and valve == "PRV_N" and peak:
        return 1235.5
    return 1236 if 7 <= hour < 23 else 1230


def model(case, trial):
    """Give every load its own neutral pattern in every case, including the control."""
    rows = sections(ORIGINAL)
    patterns = defaultdict(list)
    for k, *values in rows["[PATTERNS]"]:
        patterns[k].extend(map(float, values))
    rows["[PATTERNS]"] = [r for r in rows["[PATTERNS]"] if r[0].startswith("RUN")]
    home = defaultdict(float)
    for n, _, q, *tag in rows["[JUNCTIONS]"]:
        if tag == ["HOME"]:
            home[DMA[n]] += float(q)
    factor = .30*(home["L1"]+home["L2"])/home["H3"]
    for i, row in enumerate(rows["[JUNCTIONS]"]):
        if len(row) < 4:
            continue
        n, tag = row[0], row[3]
        row[3] = f"D{i+1:03}"
        v = patterns[tag].copy()
        if case == "AB01" and trial and tag == "HOME":
            scale = {"L1": .7, "L2": .7, "H3": 1+factor}.get(DMA[n], 1)
            v[8:12] = [q*scale for q in v[8:12]]
        for j in range(0, 24, 6):
            rows["[PATTERNS]"].append([row[3], *(f"{q:.12f}" for q in v[j:j+6])])
    rows["[CONTROLS]"] = []
    for r in rows["[VALVES]"]:
        if r[0] not in PRVS:
            continue
        for h in (0, 7, 8, 12, 23):
            setting = f"{head(case, trial, r[0], h)-Z[r[2]]:.2f}"
            if h == 0:
                r[5] = setting
            else:
                rows["[CONTROLS]"].append(["LINK", r[0], setting, "AT", "TIME", f"{h}:00"])
    raw = render(rows, "Network", float(rows["[TANKS]"][0][2]))
    return "[TITLE]\nNetwork | EPSG:32644 | LPS\n\n[JUNCTIONS]"+raw.split("[JUNCTIONS]", 1)[1]


def validate(case, trial, engine, text, trace):
    """Check continuity without imposing the normal I2 pressure or cyclic-depth limits."""
    rows = sections(text)
    req = demands(rows)
    daily = defaultdict(float)
    districts = []
    for t in TIMES:
        s = trace[t]
        p, q = s["N"], s["L"]
        h = t//3600 % 24
        require(p.keys() == Z.keys() | {"T1", "R01"} and q.keys() == EDGES.keys(), "Trace IDs")
        require(1 < p["T1"] < 6 and min(p[n] for n in Z) > 0, clock(t))
        require({k for k, state in s["S"].items() if not state} == CLOSED, "Pipe status")
        for valve in PRVS:
            downstream = EDGES[valve][1]
            state, setting = s["V"][valve]
            require(state == (1 if engine == "ep22" else 2) and q[valve] > 0
                    and abs(p[downstream]-setting) < .001
                    and abs(setting+Z[downstream]-head(case, trial, valve, h)) < .001, (valve, t))
        net = net_flows(EDGES, q)
        use, leak, other, transfer = [defaultdict(float) for _ in range(4)]
        for n in Z:
            loss = EMIT.get(n, 0)*sqrt(p[n])
            require(abs(net[n]-req[n][h]-loss) < .001, (n, t))
            if n in DMA:
                (other if KIND[n] == "OTHER" else use)[DMA[n]] += req[n][h]
                leak[DMA[n]] += loss
        for k, meter in METERS.items():
            require(abs(q[k]-q[meter]) < .001, (k, meter))
            a, b = CUTS[k]
            transfer[a] -= q[meter]
            transfer[b] += q[meter]
        for d in SEEDS:
            require(abs(transfer[d]-use[d]-other[d]-leak[d]) < .002, (d, t))
            if t < 86400:
                districts.append([case, clock(t), d, transfer[d], use[d]+other[d], leak[d]])
        if t == 86400:
            continue
        storage = (trace[t+900]["N"]["T1"]-p["T1"])*AREA
        require(abs(storage-.9*q["BAL"]) < .001, ("T1", t))
        for k, v in (("users", sum(use.values())), ("other", sum(other.values())),
                     ("loss", sum(leak.values())), ("pump", sum(q[k] for k in PUMPS))):
            daily[k] += .9*v
        daily["storage"] += storage
    err = daily["pump"]-sum(daily[k] for k in ("users", "other", "loss", "storage"))
    require(abs(err) < .02 and abs(daily["users"]-13200) < .001 and abs(daily["other"]-900) < .001, daily)
    return [case, "trial" if trial else "reference", engine, *daily.values(), err], districts


def simulate(tmp, case, trial, text):
    a, b = [run(tmp, text, exe) for exe in ("ep22", "ep30")]
    compare(a, b, text)
    deltas = [max(abs(a[t][k][n]-b[t][k][n]) for t in TIMES for n in a[t][k]) for k in ("N", "L")]
    for t in STEPS:
        for n in USERS:
            x, y = a[t]["N"][n], b[t]["N"][n]
            require((x < 20, x > 45, abs(x-20) <= .3) == (y < 20, y > 45, abs(y-20) <= .3),
                    f"Unstable pressure classification {n} {t}")
    first, _ = validate(case, trial, "ep22", text, a)
    second, districts = validate(case, trial, "ep30", text, b)
    return a, b, [first+deltas, second+deltas], districts
