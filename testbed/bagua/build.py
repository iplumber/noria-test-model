"""Build the 24-hour, fixed-head BaguaTown A case offline (Python 3.9+)."""
import csv
from collections import Counter
from math import hypot
from pathlib import Path

from layout import INLET, LANES, RADIALS, RINGS, ROOT, SPURS, layout, length

HEAD = 1258.0
SOURCE = "R01"
FEED = f"J{INLET}"
FILE = "BaguaTown-A-24h.inp"

# Relative hourly weights, 00:00 through 23:00 China Standard Time.
# Normalize each class separately; volumes include an explicit unmetered allowance.
PROFILES = {
    "HOME": (3600, [45,34,28,25,24,29,45,91,165,180,135,108,109,133,118,95,87,95,115,148,172,160,127,76]),
    "SHOP": (540, [20,15,12,12,12,15,20,30,50,85,124,150,155,165,150,134,125,134,156,172,184,141,85,45]),
    "SCHOOL": (300, [4,4,4,4,4,4,10,50,150,155,132,150,187,120,68,131,150,142,76,37,25,16,9,6]),
    "HOTEL": (420, [60,43,38,35,34,36,58,108,175,185,140,100,85,78,72,68,71,78,92,110,125,160,179,124]),
    "CLINIC": (240, [69,61,60,60,64,69,86,127,143,149,138,123,116,119,113,110,114,112,114,111,101,94,85,78]),
    "WORKS": (360, [15,15,15,15,15,20,28,70,156,177,184,175,167,95,136,159,171,170,119,86,48,36,25,17]),
    "OTHER": (540, [1] * 24),
}
SITES = {
    "SCHOOL": {"J1939924928": 5, "J2032541122": 3, "J1939924906": 2},
    "CLINIC": {"J1939924917": 3, "J1939924936": 1},
    "HOTEL": {"J1939924940": 2, "J1939924935": 3, "J1939924964": 2, "J2032541195": 1},
    "WORKS": {"J7771908230": 3, "J7771908232": 2, "J2032541091": 4},
    "OTHER": {"J1939924975": 3, "J1939924921": 2, "J1939924925": 2, "J1939924979": 2,
              "J1939924956": 3, "J1939924966": 3, "J1939924901": 2, "J2032541129": 1},
}


def place_demands(nodes, pipes):
    frontage = Counter()
    for a, b, path, _ in pipes:
        frontage[a] += length(path) / 2
        frontage[b] += length(path) / 2
    result = {}
    for n, (x, y, _) in nodes.items():
        radius = hypot(x - 567985, y - 4784897)
        density = 0.45 if radius > 1150 else (1.35 if radius < 800 else 1)
        weights = {
            "HOME": density * frontage[n],
            "SHOP": frontage[n] * max(0, 1 - radius / 650),
            **{k: places.get(n, 0) for k, places in SITES.items()},
        }
        kind = next((k for k in SITES if weights[k]), "SHOP" if radius < 200 else "HOME")
        result[n] = ("NONE", 0) if n == FEED else (kind, weights[kind])
    for kind, (volume, _) in PROFILES.items():
        targets = {n: w for n, (k, w) in result.items() if k == kind}
        if not targets or (kind in SITES and targets != SITES[kind]):
            raise ValueError(f"Check sites: {kind}")
        total = sum(targets.values())
        for n, w in targets.items():
            result[n] = kind, volume * w / total
    return result


def pipe_spec(a, b, street, nodes):
    # Nominal diameters used as hydraulic diameters in this synthetic case.
    if FEED in (a, b):
        return 400, 135
    if street in RINGS[4]:
        return 250, 130
    if street in RINGS[3]:
        return 200, 120
    if street in RINGS[2]:
        return 150, 110
    if street in RINGS[1]:
        return 100, 105
    if street in RADIALS:
        if street == 183586151:
            return 300, 130
        if any(hypot(nodes[n][0] - 567985, nodes[n][1] - 4784897) > 1300 for n in (a, b)):
            return 125, 130
        return 200 if street in (192717245, 183589746, 192717271) else 150, 120
    if street in LANES + SPURS:
        return (125 if street in (192717250, 832449751, 192717254) else 100), 130
    raise ValueError(street)


def write_csv(folder, name, fields, rows):
    with (folder / name).open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields.split())
        writer.writerows(rows)


def build(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    nodes, pipes = layout()
    demand = place_demands(nodes, pipes)
    out = ["[TITLE]", "BaguaTown A - synthetic fixed-head supply; 24 h",
           "; Streets (c) OpenStreetMap contributors, ODbL. Modified Copernicus DEM.",
           "; WGS 84 / UTM zone 44N (EPSG:32644), metres.",
           "", "[JUNCTIONS]", "; ID elevation_m base_Lps pattern"]
    ledger = []
    for n, (x, y, z) in nodes.items():
        k, volume = demand[n]
        suffix = f" {k}" if volume else ""
        out.append(f"{n} {z:.2f} {volume / 86.4:.8f}{suffix}")
        ledger.append((n, x, y, z, k, round(volume, 6)))
    write_csv(folder, "demand.csv", "node east_m north_m elevation_m class daily_m3", ledger)
    x, y, z = nodes[FEED]
    nodes[SOURCE] = (x - 60, y + 45, HEAD)
    out.extend(["", "[RESERVOIRS]", f"{SOURCE} {HEAD}", "", "[PIPES]",
                f"INLET {SOURCE} {FEED} 75 400 135 0 OPEN"])
    bends, routes = [], []
    for i, (a, b, path, streets) in enumerate(pipes, 1):
        pid = f"P{i:03d}"
        dn, c = pipe_spec(a, b, streets[0], nodes)
        out.append(f"{pid} {a} {b} {length(path):.2f} {dn} {c} 0 OPEN")
        routes.append((pid, a, b, "|".join(map(str, streets))))
        bends.extend(f"{pid} {x:.2f} {y:.2f}" for x, y, _ in path[1:-1])
    write_csv(folder, "routes.csv", "pipe start end corridor_ways", routes)
    out.extend(["", "[PATTERNS]"])
    for k, (_, weights) in PROFILES.items():
        if len(weights) != 24:
            raise ValueError(k)
        factors = [f"{w * 24 / sum(weights):.8f}" for w in weights]
        for i in range(0, 24, 6):
            out.append(k + " " + " ".join(factors[i:i + 6]))
    out.extend(["", "[OPTIONS]", "UNITS LPS", "HEADLOSS H-W", "ACCURACY 0.0001",
                "", "[TIMES]", "DURATION 24:00", "HYDRAULIC TIMESTEP 0:15",
                "PATTERN TIMESTEP 1:00", "REPORT TIMESTEP 0:15",
                "", "[REPORT]", "NODES ALL", "LINKS ALL", "", "[COORDINATES]"])
    out.extend(f"{n} {x:.2f} {y:.2f}" for n, (x, y, _) in nodes.items())
    out.extend(["", "[VERTICES]", *bends, "", "[END]"])
    (folder / FILE).write_text("\n".join(out) + "\n", encoding="ascii")


if __name__ == "__main__":
    build(ROOT / "water")
