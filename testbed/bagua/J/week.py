"""One continuous BaguaTown week, based on I2 and the final H point ledger."""
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
BAGUA = HERE.parent
sys.path[:0] = [str(BAGUA/"I"), str(BAGUA/"H")]
import ledger
from hydraulics import render, require, sections
from bagua_pumps import PUMPS, demands, dispatch, table

CFG = json.loads((BAGUA/"I/monitoring.json").read_text())
START = datetime.fromisoformat(CFG["start"])
DAY = 86400
END = 7*DAY
DATES = [(START+timedelta(days=i)).date().isoformat() for i in range(7)]
require(START.weekday() == 0 and START.isoformat() == "2026-12-14T00:00:00+08:00", "Calendar")
FACTORY = "J2032541091"
WASH = {"low": 8000, "high": 24000}  # L per hour, added to the normal shift
EVENTS = {24*d+h for d in (3, 6) for h in (12, 13)}
# Percent of Monday's metered volume for Wednesday through Sunday.
PERCENT = {
    "HOME": (99, 101, 102, 107, 105), "SHOP": (98, 102, 108, 118, 111),
    "SCHOOL": (100, 100, 98, 25, 15), "HOTEL": (97, 100, 108, 115, 110),
    "CLINIC": (102, 101, 100, 95, 94), "FOOD": (99, 100, 103, 80, 65),
    "MILL": (102, 100, 102, 72, 55), "DEPOT": (101, 102, 106, 98, 90),
    "GREEN": (90, 100, 100, 95, 90),
}


def stamp(t):
    return (START+timedelta(seconds=t)).isoformat()


def read(path):
    return ledger.parse(path.read_text(encoding="utf-8"))


def volumes(label, profiles, points, original):
    """Integer litres, on service points (including parent checks), never on meter serials."""
    history = []
    for day, date in enumerate(DATES):
        if day < 2:
            qty = {k: int(v[f"{label}_H{day+1}_L"]) for k, v in original.items()}
        else:
            targets = {n: (history[0][n]*PERCENT[k][day-2]+50)//100 for n, k in profiles.items()}
            targets[FACTORY] += WASH[label]*sum(h//24 == day for h in EVENTS)
            qty = ledger.distribute(points, targets, date)
        net, parents = Counter(), Counter()
        require(qty.keys() == points.keys(), date)
        for k, v in qty.items():
            item = points[k]
            require(v >= 0 and item["profile"] == profiles[item["node"]], k)
            if item["role"] in ("SUB", "DIRECT"):
                net[item["node"]] += v
            if item["role"] == "SUB":
                parents[item["parent_point"]] += v
        require(dict(parents) == {k: qty[k] for k, p in points.items() if p["role"] == "MASTER"}, date)
        require(net.keys() == profiles.keys() and len(net) == 91, date)
        if day < 2:
            targets = {r["node"]: int(r["net_metered_L"]) for r in read(BAGUA/"H/nodes.csv")
                       if r["load"] == label and r["day"] == f"H{day+1}"}
        require(dict(net) == targets, f"User ledger {date}")
        history.append(net)
        yield qty, net


def patterns(rows):
    values = defaultdict(list)
    for name, *part in rows["[PATTERNS]"]:
        values[name].extend(map(float, part))
    return values


def schedule(rows, label, daily):
    base = patterns(rows)
    planned = defaultdict(list)
    for node, _, q, *tag in rows["[JUNCTIONS]"]:
        if not tag or tag[0] == "OTHER":
            continue
        kind, = tag
        require(abs(float(q)*DAY-daily[0][node]) < .001, node)
        for d, net in enumerate(daily):
            curve = base[kind]
            if d >= 5 and kind in ("HOME", "HOTEL"):
                # Later weekend mornings. Move part of 06–10 use one hour right.
                curve = curve.copy()
                for h in range(10, 5, -1):
                    shift = .65*curve[h]
                    curve[h] -= shift
                    curve[h+1] += shift
            extra = [WASH[label] if node == FACTORY and 24*d+h in EVENTS else 0 for h in range(24)]
            normal = net[node]-sum(extra)
            planned[node].extend((normal*f/sum(curve)+v)/3600 for f, v in zip(curve, extra))
    return planned


def model(rows, label, name, planned, missing=False):
    """The exercise omits only a metered wash load, not its scheduled pump operation."""
    daily = patterns(rows)
    weekly = {"OTHER": daily["OTHER"]*7}
    junctions = []
    for node, z, q, *kind in rows["[JUNCTIONS]"]:
        if node in planned:
            key = "W"+node
            weekly[key] = [(v-(WASH[label]/3600 if missing and node == FACTORY and h in EVENTS else 0))
                           /float(q) for h, v in enumerate(planned[node])]
            kind = [key]
        junctions.append([node, z, q, *kind])
    other = sum(float(q) for _, _, q, *kind in junctions if kind == ["OTHER"])
    for d in range(7):
        # Same design allowance as C: unmetered fixed use plus an equal forecast loss.
        loads = [3.6*(2*other+sum(v[h] for v in planned.values())) for h in range(d*24, d*24+24)]
        # Keep V1 above the first efficiency point when both fixed units start at 19:00.
        if 810 < loads[19] < 850:
            loads[19] = 850
        speeds = dispatch(loads) if d else {p: daily["RUN"+p] for p in PUMPS}
        if d % 2:
            speeds["F1"], speeds["F2"] = speeds["F2"], speeds["F1"]
        for k in PUMPS:
            weekly.setdefault("RUN"+k, []).extend(speeds[k])
    controls = [[*r[:-1], str(24*d+int(r[-1].split(":")[0]))+":00"]
                for d in range(7) for r in rows["[CONTROLS]"]]
    result = rows.copy()
    result["[CONTROLS]"] = controls
    result["[JUNCTIONS]"] = junctions
    result["[TIMES]"] = [["DURATION", "168:00"] if r[0] == "DURATION" else r for r in rows["[TIMES]"]]
    result["[PATTERNS]"] = [[key, *(f"{v:.12f}".rstrip("0").rstrip(".") for v in seq[i:i+6])]
                            for key, seq in weekly.items() for i in range(0, 168, 6)]
    text = render(result, name, float(rows["[TANKS]"][0][2]))
    return text.replace("24h integrated", "168h integrated").replace("I/README", "J/README")


def prepare(suffix):
    label = suffix.split("-")[0]
    source = BAGUA/f"I/I2-{suffix}"
    rows = sections((source/f"BaguaTown-I2-{suffix}.inp").read_text())
    profiles = {r[0]: r[3] for r in rows["[JUNCTIONS]"] if len(r) == 4 and r[3] != "OTHER"}
    points = ledger.index(read(BAGUA/"H/points.csv"), "point")
    original = ledger.index(read(BAGUA/"H/answers/point-days.csv"), "point")
    amounts, daily = zip(*volumes(label, profiles, points, original))
    files = {"point-days.csv": table([["point", "role", "node", *[date+"_L" for date in DATES]]]+[
        [k, p["role"], p["node"], *(q[k] for q in amounts)] for k, p in points.items()]),
        "node-days.csv": table([["node", "profile", *[date+"_L" for date in DATES]]]+[
            [n, kind, *(net[n] for net in daily)] for n, kind in profiles.items()])}
    planned = schedule(rows, label, daily)
    truth, question = [model(rows, label, "BaguaTown-J-"+suffix, planned, x) for x in (False, True)]
    for text, missing in ((truth, False), (question, True)):
        parsed = sections(text)
        require(all(len(seq) == 168 for seq in patterns(parsed).values()), "Pattern length")
        for n, values in demands(parsed).items():
            if n in profiles:
                for d, net in enumerate(daily):
                    actual = sum(values[24*d:24*d+24])*3600
                    delta = sum(h//24 == d for h in EVENTS)*WASH[label] if missing and n == FACTORY else 0
                    require(abs(actual-net[n]+delta) < .001, f"{n} day {d+1} volume")
    trial = patterns(sections(question))
    diff = [(k, i) for k, seq in patterns(sections(truth)).items()
            for i, (a, b) in enumerate(zip(seq, trial[k])) if a != b]
    require(diff == [("W"+FACTORY, i) for i in sorted(EVENTS)], "Unexpected exercise change")
    return source, files, truth, question, [sum(day.values())/1000 for day in daily]
