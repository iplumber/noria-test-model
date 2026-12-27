"""Isolated domestic pump fixture and actual operating envelope tests, not procurement."""
import csv
import sys
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]/"epanet3-macos-ios/scripts"))
import bagua_pumps as engine
from bagua_a2 import require

# Shanghai Maike, S/SH table 250S39A: m3/h, m, percent, shaft kW
DATA = [(324, 35, 74, 41.7), (468, 30, 79, 48.4), (576, 25, 77, 50.9)]


def bench(ratio):
    # Fourth point is on the first straight segment, not a fourth observation.
    q = [r[0]/324 for r in DATA]*8
    return f"""[TITLE]
250S39A synthetic test bench, speed ratio {ratio}
[JUNCTIONS]
J 0 {90*ratio:.6f} LOAD
[RESERVOIRS]
R 0
[PUMPS]
M R J HEAD H SPEED {ratio}
[CURVES]
H 90 35
H 110 32.5
H 130 30
H 160 25
[PATTERNS]
LOAD {" ".join(str(x) for x in q)}
[OPTIONS]
UNITS LPS
HEADLOSS H-W
ACCURACY 0.000001
[TIMES]
DURATION 24:00
HYDRAULIC TIMESTEP 0:15
PATTERN TIMESTEP 1:00
REPORT TIMESTEP 0:15
[COORDINATES]
R 0 0
J 50 0
[END]
"""


def build(tmp):
    engine.compile_tools(tmp)
    products = {}
    test = [["speed_ratio", "flow_m3h", "target_head_m", "ep22_m", "ep30_m", "eff_pct",
             "shaft_kW", "water_kW", "eff_from_power_pct"]]
    for name, speed in (("fixed", 1.), ("variable", .9)):
        text = bench(speed)
        products[f"250S39A-{name}.inp"] = text
        a, b = [engine.run(tmp, text, e) for e in ("ep22", "ep30")]
        for t in engine.TIMES:
            q, h, eta, kw = DATA[t//3600 % 3]
            q, h, kw = q*speed, h*speed**2, kw*speed**3
            require(abs(a[t]["N"]["J"]-b[t]["N"]["J"]) < .01 and
                    abs(a[t]["L"]["M"]-b[t]["L"]["M"]) < .01, t)
            for tr in (a, b):
                require(abs(tr[t]["N"]["J"]-h) < .01 and abs(tr[t]["L"]["M"]-q/3.6) < .01,
                        (t, tr[t], h, q))
            if t in (0, 3600, 7200):
                water = q*h*9.80665/3600
                test.append([speed, q, h, a[t]["N"]["J"], b[t]["N"]["J"], eta, kw, water, water/kw*100])
    products["bench.csv"] = engine.table(test)
    ranges = [["case", "object", "candidate", "quantity", "unit", "min", "max", "criterion", "outside_steps"]]
    for load in ("low-6000", "high-15000"):
        folder = HERE.parent/f"I/I2-{load}"
        text = (folder/f"BaguaTown-I2-{load}.inp").read_text()
        a, b = [engine.run(tmp, text, e) for e in ("ep22", "ep30")]
        engine.compare(a, b, text)
        steps = [b[t] for t in engine.TIMES[:-1]]

        def bounds(obj, candidate, measurement, unit, values, rule="", valid=None):
            bad = sum(not valid(v) for v in values) if valid else ""
            ranges.append([load, obj, candidate, measurement, unit, min(values), max(values), rule, bad])

        for v in ("N", "S"):
            downstream = [s["N"]["DN_"+v]*.00980665 for s in steps]
            drop = [(s["N"]["UP_"+v]-s["N"]["DN_"+v])*.00980665 for s in steps]
            bounds("PRV_"+v, "Yx741X-10", "outlet", "MPa", downstream, "0.1..0.8", lambda x: .1 <= x <= .8)
            bounds("PRV_"+v, "Yx741X-10", "pressure_difference", "MPa", drop, ">=0.05", lambda x: x >= .05)
        for kind in ("pressure", "flow"):
            with (folder/f"{kind}-devices.csv").open() as f:
                for row in csv.DictReader(f):
                    device, host = row["ID"], row["MODEL"]
                    if kind == "pressure":
                        bounds(device, "MPM6861SY", "pressure", "MPa",
                               [s["N"][host]*.00980665 for s in steps], "assumed 0..1", lambda x: 0 <= x <= 1)
                    elif host in ("P074B", "P106B"):
                        bounds(device, "Ningbo DN250 R400", "flow", "m3/h",
                               [3.6*s["L"][host] for s in steps], "Q2..Q3", lambda x: 2.52 <= x <= 630)
                    else:
                        bounds(device, "MFE600-E", "signed_velocity_DN", "m/s",
                               [4000*s["L"][host]/pi/float(row["DIAMETER"])**2 for s in steps])
        for p in engine.PUMPS:
            on = [s for s in steps if s["L"][p] > .001]
            if not on:
                continue
            bounds(p, "base", "flow", "m3/h", [3.6*s["L"][p] for s in on])
            bounds(p, "base", "head", "m", [s["N"]["OUT"]+1223.11-1227 for s in on])
    products["envelope.csv"] = engine.table(ranges)
    return products


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        products = build(Path(folder))
    for name, body in products.items():
        path = HERE/name
        if not path.exists() and sys.argv[1:] == ["--write"]:
            with path.open("x") as f:
                f.write(body)
        require(path.read_text() == body, name)
    print("PASS: pump fixtures and domestic candidate envelope")
