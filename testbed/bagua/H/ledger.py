"""Synthetic service points, meter installations and cumulative register replay."""
import csv
from collections import Counter, defaultdict
from hashlib import sha256
from io import StringIO

START = "2026-12-14T00:00+08:00"
MID = "2026-12-15T00:00+08:00"
SWAP = "2026-12-15T12:00+08:00"
END = "2026-12-16T00:00+08:00"
DAYS = ("H1", "H2")
HOTEL = "J2032644252"
GROUP_NODE = "J2032541116"
# Index is resident count, including vacant services.
SIZES = (1200, 7200, 8600, 5000, 1600, 400)
# Ningbo Water Meter: code (local), published model/series, DN, R, Q1/Q2 (L/h), Q3 (m3/h).
SPECS = [
    ("R15", "LXSGY-15GW", 15, 100, 25, 40, 2.5),
    ("R20", "LXSGY-20GW", 20, 100, 40, 64, 4),
    ("R25", "LXSGY-25GW", 25, 100, 63, 100.8, 6.3),
    ("R32", "LXSGY-32GW", 32, 100, 100, 160, 10),
    ("U40", "ultrasonic", 40, 400, 62.5, 100, 25),
    ("U50", "ultrasonic", 50, 400, 100, 160, 40),
    ("U80", "ultrasonic", 80, 400, 157.5, 252, 63),
    ("U100", "ultrasonic", 100, 400, 250, 400, 100),
    ("U125", "ultrasonic", 125, 400, 400, 640, 160),
]


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def seed(key):
    return int.from_bytes(sha256(key.encode("ascii")).digest()[:8], "big")


def split(total, weights):
    """Integer largest remainder allocation, with stable ID tie-breaks."""
    divisor = sum(weights.values())
    whole, left = {}, {}
    for k, weight in weights.items():
        whole[k], left[k] = divmod(total*weight, divisor)
    for key in sorted(left, key=lambda k: (-left[k], k))[:total-sum(whole.values())]:
        whole[key] += 1
    ensure(sum(whole.values()) == total, "Allocation")
    return whole


def services(profiles, zones, weights):
    homes = {n: weights[n] for n, kind in profiles.items() if kind == "HOME"}
    by_zone = {z: {n: w for n, w in homes.items() if zones[n] == z} for z in ("high", "low")}
    counts = split(24000, {z: sum(w.values()) for z, w in by_zone.items()})
    ensure(counts == {"high": 17195, "low": 6805}, "G2 population weights")
    amounts = {n: qty for z, w in by_zone.items() for n, qty in split(counts[z], w).items()}
    people = [size for size, qty in enumerate(SIZES) for _ in range(qty)]
    order = sorted(range(len(people)), key=lambda i: seed(f"household:{i}"))
    points = [["point", "account", "role", "parent_point", "node", "district", "profile", "residents"]]
    household = group = business = 0
    for node, kind in sorted(profiles.items()):
        if kind == "HOME":
            # Every fifth service is direct. Balance the rest across compounds.
            qty = amounts[node]
            members = qty - (qty+4)//5
            groups = (members+179)//180
            parents = []
            for _ in range(groups):
                group += 1
                parents.append(f"C{group:04}")
                points.append([parents[-1], "", "MASTER", "", node, zones[node], kind, ""])
            sub = 0
            for i in range(qty):
                size = people[order[household]]
                household += 1
                parent = parents[sub % groups] if i % 5 else ""
                sub += bool(parent)
                points.append([f"P{household:05}", f"A{household:05}", "SUB" if parent else "DIRECT",
                               parent, node, zones[node], kind, size])
        elif kind != "OTHER":
            business += 1
            points.append([f"B{business:03}", f"N{business:03}", "DIRECT", "", node, zones[node], kind, ""])
    ensure(household == 24000 and business == 24, "Account counts")
    return points


def parse(text):
    return list(csv.DictReader(StringIO(text)))


def index(records, key):
    by_id = {r[key]: r for r in records}
    ensure(len(by_id) == len(records) and "" not in by_id, f"Duplicate or blank {key}")
    return by_id


def validate_points(points, profiles, zones):
    accounts = set()
    population = Counter()
    parents = set()
    for key, r in points.items():
        parent, node = r["parent_point"], r["node"]
        ensure(r["district"] == zones[node] and r["profile"] == profiles[node] != "OTHER", key)
        if r["role"] == "MASTER":
            ensure(not parent and not r["account"] and not r["residents"] and profiles[node] == "HOME", key)
            continue
        ensure(r["account"] and r["account"] not in accounts, key)
        accounts.add(r["account"])
        ensure(r["role"] == ("SUB" if parent else "DIRECT"), key)
        if parent:
            ensure(points[parent]["role"] == "MASTER" and points[parent]["node"] == node, key)
            parents.add(parent)
        if r["profile"] == "HOME":
            population[int(r["residents"])] += 1
    ensure(parents == {k for k, r in points.items() if r["role"] == "MASTER"}, "Unused master")
    ensure(len(accounts) == 24024 and population == dict(enumerate(SIZES)) and
           sum(i*n for i, n in population.items()) == 47800, "Occupancy")


def distribute(points, targets, day):
    """Distribute only the metered portion. Do not bill emitter flow or OTHER."""
    weights = defaultdict(dict)
    for point, r in points.items():
        if r["role"] != "MASTER":
            people = int(r["residents"] or 1)
            weights[r["node"]][point] = people*(65+seed(day+point) % 71)
    ensure(weights.keys() == targets.keys(), "Service coverage")
    litres = Counter()
    for node, w in weights.items():
        litres.update(split(targets[node], w))
    for point, r in points.items():
        if r["parent_point"]:
            litres[r["parent_point"]] += litres[point]
    return litres


def installations(points, high, factors):
    occupied = sorted((p for p, r in points.items() if int(r["residents"] or 0) > 0), key=seed)
    swaps, estimates = set(occupied[:12]), set(occupied[12:48])
    rows = [["meter", "point", "spec", "from_time", "to_time", "peak_hour_m3h"]]
    for key, rec in points.items():
        peak = max(v[key] for v in high)*factors[rec["profile"]]/24000
        spec = next(s[0] for s in SPECS if s[-1] >= 1.25*peak)
        if rec["residents"]:
            ensure(spec == "R15", "Domestic flow outside screening limit")
        rows.append(["M"+key, key, spec, START, SWAP if key in swaps else END, peak])
        if key in swaps:
            rows.append(["X"+key, key, spec, SWAP, END, peak])
    return rows, estimates


def registers(meters, estimates, volumes, morning_fraction):
    """Generate independent cumulative readings; two alternative loads share meter IDs."""
    first, second = volumes
    header = ["meter", "sample_time", "arrival_time", "quality", "register_L"]
    records = []
    for meter, rec in meters.items():
        point = rec["point"]
        at_noon = round(second[point]*morning_fraction)
        if rec["from_time"] == SWAP:
            opening = seed(meter) % 31
            values = [(SWAP, opening), (END, opening+second[point]-at_noon)]
        else:
            opening = 10000+seed(meter) % 800000
            closing = opening+first[point]
            values = [(START, opening), (MID, closing)]
            if rec["to_time"] == SWAP:
                values.append((SWAP, closing+at_noon))
            else:
                values.append((END, closing+second[point]))
        for time, litres in values:
            if point in estimates and time == MID:
                records.append([meter, time, time, "ESTIMATE", litres-max(1, first[point]//4)])
                records.append([meter, time, "2026-12-15T09:00+08:00", "CORRECTION", litres])
            else:
                records.append([meter, time, time, "ACTUAL", litres])
    return [header, *sorted(records, key=lambda r: (r[2], r[0]))]


def replay(points, meters, records):
    """Rebuild each day from the exported event stream, without the generation targets."""
    values = {}
    adjustments = []
    last = START
    for row in records:
        k, t, arrival = row["meter"], row["sample_time"], row["arrival_time"]
        quality, value = row["quality"], int(row["register_L"])
        ensure(k in meters and last <= arrival and t <= arrival and value >= 0, f"Bad event {k} {t}")
        last = arrival
        if quality == "CORRECTION":
            old, status = values.get((k, t), (None, None))
            ensure(status == "ESTIMATE" and t == MID and arrival > t, f"Correction {k}")
            adjustments.append([k, t, arrival, old, value, value-old, old-value])
        else:
            ensure(quality in ("ACTUAL", "ESTIMATE") and (k, t) not in values, f"Duplicate reading {k}")
        values[k, t] = value, quality
    spans = defaultdict(list)
    for k, r in meters.items():
        spans[r["point"]].append((r["from_time"], r["to_time"], k))
    ensure(spans.keys() == points.keys(), "Meter coverage")
    daily = [Counter(), Counter()]
    changes = []
    for point, intervals in spans.items():
        intervals.sort()
        bounds = [(a, b) for a, b, _ in intervals]
        ensure(bounds in ([(START, END)], [(START, SWAP), (SWAP, END)]), f"Meter gap/overlap {point}")
        segments = []
        for start, end, meter in intervals:
            times = [start, MID, end] if start == START else [start, end]
            ensure(all((meter, t) in values for t in times), f"Missing reading {meter}")
            readings = [values.pop((meter, t)) for t in times]
            ensure(all(s != "ESTIMATE" for _, s in readings), f"Unresolved reading {point}")
            for t, (a, _), (b, _) in zip(times, readings, readings[1:]):
                ensure(b >= a, f"Register decreased: {meter} {t}")
                daily[int(t >= MID)][point] += b-a
                if t >= MID:
                    segments.append(b-a)
        if len(intervals) == 2:
            changes.append([point, intervals[0][2], intervals[1][2], SWAP,
                            *segments, daily[1][point]])
    ensure(not values and len(changes) == 12 and len(adjustments) == 36, "Event coverage")
    totals = []
    for litres in daily:
        parents, loads = Counter(), Counter()
        for key, r in points.items():
            if r["role"] == "MASTER":
                continue
            if r["residents"] == "0":
                ensure(litres[key] == 0, f"Vacant account {key}")
            loads[r["node"]] += litres[key]
            if r["parent_point"]:
                parents[r["parent_point"]] += litres[key]
        for key, qty in parents.items():
            ensure(qty == litres[key], f"Master mismatch {key}")
        totals.append(loads)
    return daily, totals, changes, adjustments
