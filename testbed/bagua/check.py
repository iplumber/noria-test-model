"""Rebuild in a temporary directory, then check every junction at all 97 times."""
import hashlib
import json
from collections import Counter, defaultdict
from math import isfinite, pi
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from build import FILE, ROOT, SOURCE, build
from layout import length


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def check(cli, tmp):
    build(tmp)
    for name in (FILE, "demand.csv", "routes.csv"):
        require((tmp / name).read_bytes() == (ROOT / "water" / name).read_bytes(),
                f"Rebuild differs: {name}")
    inp = tmp / FILE
    sections = defaultdict(list)
    for line in inp.read_text().splitlines():
        line = line.partition(";")[0].strip()
        if line.startswith("["):
            section = line
        elif line:
            sections[section].append(line.split())
    junctions = {row[0]: row[1:] for row in sections["[JUNCTIONS]"]}
    pipes = {row[0]: row[1:] for row in sections["[PIPES]"]}
    require(len(junctions) == len(sections["[JUNCTIONS]"]) == 101, "Junction count")
    require(len(pipes) == len(sections["[PIPES]"]) == 143, "Pipe count")
    coords = {n: (float(x), float(y)) for n, x, y in sections["[COORDINATES]"]}
    bends = defaultdict(list)
    for p, x, y in sections["[VERTICES]"]:
        bends[p].append((float(x), float(y)))
    neighbors = defaultdict(set)
    for p, (a, b, metres, dn, c, _, state) in pipes.items():
        route = [coords[a], *bends[p], coords[b]]
        require(abs(float(metres) - length(route)) < 0.006, f"Length: {p}")
        require(min(float(metres), float(dn), float(c)) > 0 and state == "OPEN", p)
        require(a != b and b not in neighbors[a], f"Unexpected loop or duplicate {p}")
        neighbors[a].add(b)
        neighbors[b].add(a)
    reached, stack = {SOURCE}, [SOURCE]
    while stack:
        new = neighbors[stack.pop()] - reached
        reached.update(new)
        stack.extend(new)
    require(reached == set(coords) == set(junctions) | {SOURCE}, "Disconnected network")
    patterns = defaultdict(list)
    for k, *values in sections["[PATTERNS]"]:
        patterns[k].extend(map(float, values))
    volumes = Counter()
    for _, base, *pattern in junctions.values():
        if pattern:
            volumes[pattern[0]] += 86.4 * float(base)
        else:
            require(float(base) == 0, "Missing demand profile")
    expected = dict(HOME=3600, SHOP=540, SCHOOL=300, HOTEL=420, CLINIC=240, WORKS=360, OTHER=540)
    require(patterns.keys() == volumes.keys() == expected.keys(), "Demand classes")
    for k, volume in expected.items():
        require(abs(volumes[k] - volume) < 0.001, f"Volume: {k}")
        require(len(patterns[k]) == 24 and abs(sum(patterns[k]) - 24) < 1e-6, k)

    times = list(range(0, 86401, 900))
    sample = dict(sampleTimes=times, nodeIds=list(junctions), linkIds=list(pipes))
    ids, out = tmp / "ids.json", tmp / "result.json"
    ids.write_text(json.dumps(sample))
    subprocess.run([cli, "--write-hydraulic-ref", inp, ids, out], check=True)
    data = json.loads(out.read_text())
    require(data["sha256"] == hashlib.sha256(inp.read_bytes()).hexdigest(), "Input digest")
    require((data["flowUnits"], data["pressureUnits"]) == ("LPS", "m"), "Units")
    require(data["sampleTimes"] == times, "Time axis")
    pressure, flow = data["pressure"], data["flow"]
    for values in [*pressure.values(), *flow.values()]:
        require(len(values) == len(times) and all(map(isfinite, values)), "Incomplete results")
    error = 0
    for i, t in enumerate(times):
        balance = Counter()
        for p, (a, b, *_) in pipes.items():
            balance[a] -= flow[p][i]
            balance[b] += flow[p][i]
        for n, (_, base, *pattern) in junctions.items():
            factor = patterns[pattern[0]][(t // 3600) % 24] if pattern else 1
            error = max(error, abs(balance[n] - factor * float(base)))
    # 24:00 is the next day's boundary, not a 97th interval.
    daily = sum(flow["INLET"][:-1]) * 0.9
    readings = [(v, n, i / 4) for n in junctions for i, v in enumerate(pressure[n])]
    vmax = max((max(map(abs, flow[p])) * 4000 / (pi * float(row[3]) ** 2), p)
               for p, row in pipes.items())
    print(f"{len(times)} samples, {sum(float(row[2]) for row in pipes.values()):.2f} m of pipe")
    print(f"Supply {daily:.4f} m3, max junction imbalance {error:.7g} L/s")
    print("Pressure extrema (m, ID, hour):", min(readings), max(readings))
    print("Max velocity (m/s, pipe):", vmax)
    print("Inlet min/max (L/s, hour):", min((v, i / 4) for i, v in enumerate(flow["INLET"])),
          max((v, i / 4) for i, v in enumerate(flow["INLET"])))
    print("Flow reversals (>0.01 L/s each way):", sum(min(q) < -0.01 and max(q) > 0.01
                                                       for q in flow.values()))
    require(error < 0.001 and abs(daily - 6000) < 0.1, "Water balance")
    require(min(readings)[0] >= 20 and max(readings)[0] <= 70 and vmax[0] < 2, "Case A bounds")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        check(sys.argv[1], Path(directory))
