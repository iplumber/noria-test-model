"""Paired event fixtures, recomputed from I2 high, plus isolated limit tests."""
import sys
import subprocess
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from math import sqrt, pi

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"I"))
from hydraulics import sections, render, require, TIMES, net_flows, connections, demands
import bagua_pumps as engine

BASE = (HERE.parent/"I/I2-high-15000/BaguaTown-I2-high-15000.inp").read_text()
DAY = TIMES[:-1]
FOOD = "J2032541091"
EVENTS = {
    "N01": "leak 10-12", "N02": "loop isolation 02-05", "N03": "F1 out 07-08",
    "N04": "F2 substitutes 07-08", "N05": "partial valve", "N06": "fire 14-16",
    "N07": "factory 12-14", "N08": "pipe replacement", "N09": "restricted DDA", "N10": "restricted PDA"}


def model(case):
    r = sections(BASE)
    def get(group, key):
        row, = [v for v in r["["+group+"]"] if v[0] == key]
        return row

    def window(link, start, end):
        for h, state in ((start, "OPEN"), (end, "CLOSED")):
            r["[CONTROLS]"].append(["LINK", link, state, "AT", "TIME", f"{h}:00"])

    if case == "N01":
        # Disconnected gauge pressure is not a service observation; preserve both raw traces.
        n = "J1939924904"
        x, y = map(float, get("COORDINATES", n)[1:])
        r["[JUNCTIONS]"].append(["BREAK", get("JUNCTIONS", n)[1], "0"])
        r["[COORDINATES]"].append(["BREAK", str(x+2), str(y)])
        r["[PIPES]"].append(["FEED", n, "BREAK", "2", "100", "120", "0", "CLOSED"])
        r["[EMITTERS]"].append(["BREAK", "2.5"])
        window("FEED", 10, 12)
    if case == "N02":
        r["[CONTROLS]"].extend([["LINK", "BV120", state, "AT", "TIME", t]
                                for state, t in (("CLOSED", "2:00"), ("OPEN", "5:00"))])
    if case in ("N03", "N04"):
        for pump, value in (("RUNF1", "0"), ("RUNF2", "1" if case == "N04" else "0")):
            rows = [v for v in r["[PATTERNS]"] if v[0] == pump]
            rows[1][2] = value
    if case in ("N05", "N09", "N10"):
        r["[STATUS]"].remove(["GV103", "OPEN"])
        get("VALVES", "GV103")[5] = "35" if case == "N05" else "350"
    if case == "N10":
        r["[OPTIONS]"].extend([s.split() for s in ("DEMAND MODEL PDA", "MINIMUM PRESSURE 0",
                              "REQUIRED PRESSURE 20", "PRESSURE EXPONENT 0.5")])
    if case in ("N06", "N07"):
        node, start, rate = ("J7432437673", 14, 12) if case == "N06" else (FOOD, 12, 7)
        v = get("JUNCTIONS", node)
        old = demands(r)[node]
        pattern = [(q+(rate if start <= h < start+2 else 0))/float(v[2]) for h, q in enumerate(old)]
        v[3] = "EVENT"
        for i in range(0, 24, 6):
            r["[PATTERNS]"].append(["EVENT", *[f"{p:.12f}" for p in pattern[i:i+6]]])
    if case == "N08":
        get("PIPES", "P103")[4:6] = ["196", "140"]
    return render(r, case, float(r["[TANKS]"][0][2]))


def compute(tmp, text, products=None):
    a, b = [engine.run(tmp, text, exe) for exe in ("ep22", "ep30")]
    if "BREAK" in a[0]["N"]:
        audit = [["t_s", "connected", "ep22_pressure", "ep30_pressure", "ep22_flow", "ep30_flow"]]
        for t in TIMES:
            active = 36000 <= t < 43200
            audit.append([t, int(active), a[t]["N"]["BREAK"], b[t]["N"]["BREAK"],
                          a[t]["L"]["FEED"], b[t]["L"]["FEED"]])
            for trace in (a, b):
                require(bool(trace[t]["S"]["FEED"]) == active, t)
                if not active:
                    require(abs(trace[t]["L"]["FEED"]) < .001, t)
                else:
                    require(trace[t]["L"]["FEED"] > 10, t)
        products["isolated.csv"] = engine.table(audit)
        a, b = deepcopy(a), deepcopy(b)
        for t in TIMES:
            if not 36000 <= t < 43200:
                for trace in (a, b):
                    del trace[t]["N"]["BREAK"]
    engine.compare(a, b, text)
    return b, [max(abs(a[t][key][n]-b[t][key][n]) for t in TIMES for n in a[t][key]) for key in ("N", "L")]


def report(case, text, base, tr):
    r = sections(text)
    z = {row[0] for row in r["[JUNCTIONS]"] if len(row) == 4 and row[3] != "OTHER"}
    edges = connections(r)
    edges.update({k: (a, b) for k, a, b, *_ in r["[PUMPS]"]})
    req = demands(r)
    emit = {n: float(c) for n, c in r["[EMITTERS]"]}
    detail = [["elapsed_h", "min_user_m", "min_node", "low_users", "max_abs_dp_m", "worst_node",
               "p_factory_m", "q_factory_Lps", "q_requested_Lps", "q_delivered_Lps", "q_leak_Lps",
               "q_pumps_Lps", "q_BAL_Lps", "T1_depth_m", "delta_pumped_m3", "delta_storage_m3"]]
    pumped = leak = supplied = requested = 0.
    for t in DAY:
        p, q = tr[t]["N"], tr[t]["L"]
        net = net_flows(edges, q)
        loss = {n: c*sqrt(max(0., p[n])) for n, c in emit.items() if n in p}
        actual = 0.
        for n, series in req.items():
            demand = series[t//3600]
            fraction = sqrt(max(0., min(1., p[n]/20))) if case == "N10" else 1.
            require(abs(net[n]-loss.get(n, 0)-demand*fraction) < .002, (case, t, n, p.get(n), net[n], demand))
            actual += demand*fraction
        want = sum(v[t//3600] for v in req.values())
        flow = sum(q[k] for k in engine.PUMPS)
        delta = (tr[t+900]["N"]["T1"]-p["T1"])*144*pi
        require(abs(delta-q["BAL"]*.9) < .002 and 1 <= p["T1"] <= 6, (t, delta))
        pumped += flow*.9
        leak += sum(loss.values())*.9
        requested += want*.9
        supplied += actual*.9
        worst = max(sorted(z), key=lambda n: abs(p[n]-base[t]["N"][n]))
        low = min(sorted(z), key=p.get)
        detail.append([t/3600, p[low], low, sum(p[n] < 20 for n in z), abs(p[worst]-base[t]["N"][worst]),
                       worst, p[FOOD], net[FOOD], want, actual, sum(loss.values()), flow, q["BAL"], p["T1"],
                       .9*sum(q[k]-base[t]["L"][k] for k in engine.PUMPS), delta-.9*base[t]["L"]["BAL"]])
    stored = (tr[86400]["N"]["T1"]-tr[0]["N"]["T1"])*144*pi
    residual = pumped-supplied-leak-stored
    require(abs(residual) < .02, (case, residual))
    return engine.table(detail), [requested, supplied, leak, pumped, stored, residual,
                                  min(r[1] for r in detail[1:]), max(r[4] for r in detail[1:])]


def limits(tmp, products):
    records = [["case", "engine", "event_s", "level_m", "end_m", "net_m3", "storage_m3", "steps"]]
    for key, head, limit in (("N11", 30, 5), ("N12", 16, 1)):
        text = f"""[TITLE]
{key} storage limit
[JUNCTIONS]
J 0 0
[RESERVOIRS]
R {head}
[TANKS]
T 20 3 1 5 10 0
[PIPES]
A R J 200 100 120 0 OPEN
B J T 100 100 120 0 OPEN
[OPTIONS]
UNITS LPS
HEADLOSS H-W
[TIMES]
DURATION 24:00
HYDRAULIC TIMESTEP 0:15
REPORT TIMESTEP 0:15
[COORDINATES]
R 0 0
J 200 0
T 300 0
[END]
"""
        products[key+".inp"] = text
        inp = tmp/"limits.inp"
        inp.write_text(text)
        series = [["engine", "t_s", "depth_m", "q_B_Lps"]]
        events = []
        for exe in ("ep22", "ep30"):
            data = subprocess.check_output([tmp/exe, inp], cwd=tmp, text=True)
            depths, rates = {}, {}
            for line in data.splitlines():
                if line.startswith("T "):
                    t = int(line.split()[1])
                if line.startswith("N T "):
                    depths[t] = float(line.split()[2])
                if line.startswith("L B "):
                    rates[t] = float(line.split()[2])
            stamps = list(depths)
            event, = [t for t in stamps if t % 900]
            require(stamps == sorted(TIMES+[event]) and depths.keys() == rates.keys(), key)
            events.append(event)
            volume = sum((y-x)*rates[x]/1000 for x, y in zip(stamps, stamps[1:]))
            change = (depths[86400]-3)*25*pi
            require(abs(volume-change) < .02 and all(abs(depths[t]-limit) < .001 and abs(rates[t]) < .001
                    for t in stamps if t >= event), (exe, key, volume, change))
            records.append([key, exe, event, depths[event], depths[86400], volume, change, len(stamps)])
            series.extend([exe, t, depths[t], rates[t]] for t in stamps)
        require(abs(events[0]-events[1]) <= 2, events)
        products[key+".csv"] = engine.table(series)
    products["limits.csv"] = engine.table(records)


def build(tmp):
    engine.compile_tools(tmp)
    base, _ = compute(tmp, BASE)
    products = {}
    summary = [["case", "event", "request_m3", "delivered_m3", "leak_m3", "pumped_m3", "storage_m3",
                "balance_error_m3", "min_user_m", "peak_abs_dp_m", "engine_m", "engine_Lps"]]
    for key, event in EVENTS.items():
        print(key, flush=True)
        text = model(key)
        result, error = compute(tmp, text, products)
        detail, metrics = report(key, text, base, result)
        if key in ("N03", "N04"):
            for t in range(25200, 28800, 900):
                q = result[t]["L"]
                require(abs(q["F1"]) < .001 and ((q["F2"] > 80) == (key == "N04")), key)
            require(metrics[7] > 3 if key == "N03" else metrics[7] < .01, key)
        if key in ("N06", "N07"):
            require(abs(metrics[0]-14100-(86.4 if key == "N06" else 50.4)) < .001, key)
        if key in ("N09", "N10"):
            require(metrics[6] < 20 and ((metrics[0]-metrics[1] > 5) == (key == "N10")), key)
        products[key+".inp"] = text
        products[key+".csv"] = detail
        summary.append([key, event, *metrics, *error])
    products["summary.csv"] = engine.table(summary)
    limits(tmp, products)
    return products


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        files = build(Path(folder))
    for name, data in files.items():
        path = HERE/name
        if not path.exists() and sys.argv[1:] == ["--write"]:
            with path.open("x") as f:
                f.write(data)
        require(path.read_text() == data, name)
