"""Build, independently balance and score the BaguaTown DMA fixtures."""
import argparse
import csv
import sys
from io import StringIO
from math import isfinite, pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "epanet3-macos-ios/scripts"))
from bagua_a2 import INLETS, VOLUMES, require, sections
from bagua_pumps import CASES, TIMES, compare, compile_tools, demands, run, table
from bagua_zones import CLOSED, DAY, NIGHT, clock, connections, net_flows, night

ENGINES = ("ep22", "ep30")
DISTRICTS = ("high", "low")
PRVS = ("PRV_N", "PRV_S")
TIE = "TIE01 J1939924933 J1939924923 150 32 100 0 OPEN".split()
MISSING = "J1939924925"
SENSORS = {"L": (*INLETS.values(), *PRVS, "P032", "P041", "P051"),
           "N": ("DN_N", "DN_S", "J7433588793", "J7432437673")}
COLUMNS = ["time", *[v+"_Lps" for v in SENSORS["L"]], *[v+"_m" for v in SENSORS["N"]]]


def district_map():
    with (HERE.parent/"D/zones.csv").open() as f:
        zones = {r["node"]: r["zone"] for r in csv.DictReader(f)}
    # Membership follows connectivity, not the interpolated elevation at the valve.
    zones.update(dict.fromkeys(["UP_N", "UP_S", "NGV103", "NGV104", "NBV120"], "high"))
    zones.update(dict.fromkeys(["DN_N", "DN_S"], "low"))
    require([list(zones.values()).count(z) for z in DISTRICTS] == [74, 34], "District inventory")
    return zones


def boundaries(rows, zones):
    area = {**zones, **dict.fromkeys(INLETS, "source")}
    signs = {}
    for link, (a, b) in connections(rows).items():
        if area[a] != area[b]:
            signs[link] = tuple(int(area[b] == z)-int(area[a] == z) for z in DISTRICTS)
    require(signs.keys()-{"TIE01"} == CLOSED | set(PRVS) | set(INLETS.values()), "DMA cuts")
    require(all(signs[v] == (1, 0) for v in INLETS.values())
            and all(signs[v] == (-1, 1) for v in (*PRVS, "TIE01") if v in signs), "Boundary direction")
    return signs


def render(base, mode, exercise=False):
    rows = sections(base)
    if mode != "G1":
        emitters = []
        for r in rows["[JUNCTIONS]"]:
            if r[3:] == ["OTHER"]:
                fixed = float(r[2])/2
                r[2] = f"{fixed:.12f}"
                if not (exercise and mode == "G2" and r[0] == MISSING):
                    emitters.append([r[0], f"{fixed/sqrt(40):.12f}"])
        rows["[OPTIONS]"].append(["EMITTER", "EXPONENT", "0.5"])
        rows["[EMITTERS]"] = emitters
    if mode == "G2fixed":
        del rows["[CONTROLS]"]
        for v in rows["[VALVES]"]:
            if v[0] in PRVS:
                v[5] = f"{float(v[5])+DAY-NIGHT:.2f}"
    if mode == "G3" and not exercise:
        rows["[PIPES]"].append(TIE)
    title = mode + (" calibration" if exercise else " reference")
    lines = ["[TITLE]", base.splitlines()[1].replace("F1 reference", title+" F1 baseline"),
             *base.splitlines()[2:4], "; Synthetic DMA study. Baseline is not actual supply."]
    for key in rows:
        if key in ("[TITLE]", "[END]", "[EMITTERS]"):
            continue
        lines.extend(["", key, *(" ".join(r) for r in rows[key])])
        if key == "[PATTERNS]" and "[EMITTERS]" in rows:
            lines.extend(["", "[EMITTERS]", *(" ".join(r) for r in rows["[EMITTERS]"])])
    return "\n".join(lines)+"\n\n[END]\n"


def verify(rows, zones, trace, engine, fixed, expected_use):
    req = demands(rows)
    z = {n: float(e) for n, e, *_ in rows["[JUNCTIONS]"]}
    links, signs = connections(rows), boundaries(rows, zones)
    dn = {k: float(d) for k, _, _, _, d, *_ in rows["[PIPES]"]}
    coeff = {n: float(c) for n, c in rows.get("[EMITTERS]", [])}
    require(req.keys() == zones.keys() and coeff.keys() <= req.keys(), "Unknown junction")
    series = {area: [] for area in DISTRICTS}
    residual = vmax = supplied = 0.
    for t, step in trace.items():
        p, q = step["N"], step["L"]
        require(q.keys() == links.keys() and p.keys() == req.keys() | INLETS.keys()
                and step["S"].keys() == dn.keys(), "Trace inventory")
        require(all(20 <= p[n] <= 70 for n in req), f"Pressure at {t}")
        require(all(q[k] > 0 for k in INLETS.values()) and q.get("TIE01", 1) > 0, "Flow reversal")
        for k, d in dn.items():
            require(step["S"][k] == int(k not in CLOSED) and (k not in CLOSED or abs(q[k]) < .001),
                    f"Pipe status {k} at {t}")
            vmax = max(vmax, abs(q[k])*4000/(pi*d*d))
        target = DAY if fixed or not night(t) else NIGHT
        for v in PRVS:
            a, b = links[v]
            status, setting = step["V"][v]
            require(q[v] > 0 and status == (2 if engine == "ep30" else 1)
                    and abs(setting+z[b]-target) < .001 and abs(p[b]-setting) < .001
                    and p[a]+z[a] > target+1, f"{engine} PRV {v} at {t}")
        net = net_flows(links, q)
        use = {n: profile[t//3600 % 24] for n, profile in req.items()}
        leak = {n: coeff.get(n, 0)*sqrt(p[n]) for n in req}
        for n in req:
            residual = max(residual, abs(net[n]-use[n]-leak[n]))
            require(residual < .001, f"{engine} junction {n} at {t}: {residual}")
        source = sum(q[k] for k in INLETS.values())
        supplied += .9*source if t < 86400 else 0
        require(abs(source-sum(use.values())-sum(leak.values())) < .002, f"City at {t}")
        # Keep the hydraulic solution fixed. Change only the accounting boundary.
        for i, area in enumerate(DISTRICTS):
            actual = sum(q[k]*s[i] for k, s in signs.items())
            booked = sum(q[k]*s[i] for k, s in signs.items() if k != "TIE01")
            demand, loss = [sum(x[n] for n in req if zones[n] == area) for x in (use, leak)]
            bias = booked-demand-loss
            require(abs(actual-demand-loss) < .002 and
                    abs(bias-(1 if i == 0 else -1)*q.get("TIE01", 0)) < .002, f"{area} at {t}")
            series[area].append((actual, demand, loss, booked, bias))
        require(abs(sum(x[-1][4] for x in series.values())) < .002, "Uncancelled DMA errors")
    totals = {k: [sum(col)*.9 for col in zip(*samples[:-1])] for k, samples in series.items()}
    require(vmax < 2 and abs(sum(r[1] for r in totals.values())-expected_use) < .001,
            f"Demand or velocity: {expected_use}, {vmax}")
    require(abs(supplied-sum(r[1]+r[2] for r in totals.values())) < .02, "Daily city balance")
    for area, (actual, demand, loss, booked, bias) in totals.items():
        require(abs(actual-demand-loss) < .02 and abs(booked-actual-bias) < .02, area)
    return series, totals, [supplied, vmax, residual]


def minimum_night(samples):
    hours = []
    for h in (2, 3, 4):
        flow, use, loss, *_ = [sum(col)/4 for col in zip(*samples[h*4:h*4+4])]
        hours.append((flow, clock(h*3600), use, loss))
    return min(hours)


def readings(trace):
    for t in TIMES:
        yield [clock(t), *(trace[t][k][v] for k in SENSORS for v in SENSORS[k])]


def score(trace, csv_text):
    header, *data = csv.reader(StringIO(csv_text))
    require(header == COLUMNS and [r[0] for r in data] == [clock(t) for t in TIMES], "Sensors/times")
    errors = []
    for sample, row in zip(readings(trace), data):
        require(len(row) == len(header), "Missing or extra observation")
        for name, measured, value in zip(header[1:], row[1:], sample[1:]):
            error = abs(float(measured)-value)
            require(isfinite(error), name)
            errors.append((error, name, row[0]))
    # Same numerical threshold in m and L/s; report separately.
    return [max(item for item in errors if item[1].endswith(unit)) for unit in ("_m", "_Lps")]


def fault(reference, exercise, mode):
    good, bad = sections(reference), sections(exercise)
    del good["[TITLE]"], bad["[TITLE]"]
    section, key = ("[EMITTERS]", MISSING) if mode == "G2" else ("[PIPES]", "TIE01")
    missing, = [r for r in good[section] if r[0] == key]
    good[section].remove(missing)
    require(good == bad, "Unintended exercise change")
    return section, " ".join(missing)


def check_allocation(base, rows, mode, exercise):
    original = demands(sections(base))
    current = demands(rows)
    coefficients = {n: float(c) for n, c in rows.get("[EMITTERS]", [])}
    other = {r[0] for r in sections(base)["[JUNCTIONS]"] if r[3:] == ["OTHER"]}
    active = other if mode != "G1" else set()
    if mode == "G2" and exercise:
        active = active-{MISSING}
    require(len(other) == 8 and active == coefficients.keys(), "Emitter inventory")
    for n, values in original.items():
        if n not in other or mode == "G1":
            require(values == current[n], f"Changed demand at {n}")
            continue
        require(len(values) == len(current[n]) == 24 and
                all(abs(old-2*new) < 1e-9 for old, new in zip(values, current[n])), n)
        if n in active:
            require(abs(coefficients[n]*sqrt(40)-values[0]/2) < 1e-9, f"Emitter rating at {n}")


def build(tmp):
    files = {}
    zones = district_map()
    files["zones.csv"] = table([["node", "district"], *zones.items(), *[(n, "source") for n in INLETS]])
    summary = [["case", "engine", "supply_m3", "peak_mps", "node_error_Lps", "delta_m", "delta_Lps"]]
    daily = [["case", "engine", "district", "net_m3", "fixed_use_m3", "leak_m3", "booked_net_m3",
              "book_error_m3", "mnf_Lps", "mnf_start", "mnf_use_Lps", "mnf_leak_Lps"]]
    series = [["case", "district", "time", "net_Lps", "fixed_use_Lps", "leak_Lps", "booked_net_Lps",
               "book_error_Lps", "INLET_Lps", "INLET2_Lps", "PRV_N_Lps", "PRV_S_Lps", "TIE01_Lps"]]
    answers = [["case", "restore_section", "restore_row", "engine", "max_flow_error_Lps", "sensor", "time"]]
    for label, volume, *_ in CASES:
        suffix = f"{label}-{volume}"
        base = (HERE.parent/f"F/reference/BaguaTown-F1-{suffix}.inp").read_text()
        leakage = {}
        for mode in ("G1", "G2", "G2fixed", "G3"):
            name = f"BaguaTown-{mode}-{suffix}"
            ref = render(base, mode)
            for exercise in ([False, True] if mode in ("G2", "G3") else [False]):
                case = ("exercise/" if exercise else "reference/")+name
                print(case)
                text = render(base, mode, True) if exercise else ref
                files[case+".inp"] = text
                rows = sections(text)
                check_allocation(base, rows, mode, exercise)
                if mode == "G3" and not exercise:
                    cuts = [["link", "from", "to", "high_sign", "low_sign", "role"]]
                    for k, signs in boundaries(rows, zones).items():
                        role = "closed" if k in CLOSED else "unregistered_G3_only" if k == "TIE01" else "meter"
                        cuts.append([k, *connections(rows)[k], *signs, role])
                    require(files.setdefault("boundaries.csv", table(cuts)) == table(cuts), "Different cuts")
                traces = {e: run(tmp, text, e) for e in ENGINES}
                a, b = traces.values()
                compare(a, b, text)
                deltas = [max(abs(a[t][k][v]-b[t][k][v]) for t in TIMES for v in a[t][k]) for k in ("N", "L")]
                obs = f"exercise/{name}-observations.csv"
                if mode in ("G2", "G3") and not exercise:
                    files[obs] = table([COLUMNS, *readings(b)])
                if exercise:
                    section, line = fault(ref, text, mode)
                    repaired = text.replace(section+"\n", section+"\n"+line+"\n", 1)
                for engine, trace in traces.items():
                    expected = volume-(0 if mode == "G1" else VOLUMES[label]["OTHER"]/2)
                    samples, totals, stats = verify(rows, zones, trace, engine, mode == "G2fixed", expected)
                    summary.append([case, engine, *stats, *deltas])
                    for area, data in samples.items():
                        daily.append([case, engine, area, *totals[area], *minimum_night(data)])
                        if engine == "ep30" and not exercise:
                            for t, values in zip(TIMES, data):
                                q = trace[t]["L"]
                                series.append([name, area, clock(t), *values, q["INLET"], q["INLET2"],
                                               q["PRV_N"], q["PRV_S"], q.get("TIE01", 0.)])
                    if mode == "G2" and not exercise:
                        leakage[engine] = samples
                    if mode == "G2fixed":
                        for t, x, y in zip(TIMES, samples["low"], leakage[engine]["low"]):
                            require(x[1] == y[1] and (x[2] > y[2] if night(t) else abs(x[2]-y[2]) < .001),
                                    f"Pressure contrast at {t}")
                    if mode in ("G2", "G3"):
                        pressure, flow = score(trace, files[obs])
                        if exercise:
                            require(flow[0] > .01, f"Fault not detected: {name}")
                            restored = score(run(tmp, repaired, engine), files[obs])
                            require(all(e < .01 for e, *_ in restored), f"Repair rejected: {name}")
                            answers.append([name, section, line, engine, *flow])
                        else:
                            require(max(pressure[0], flow[0]) < .01, f"Reference rejected: {name}")
    files.update({"summary.csv": table(summary), "daily.csv": table(daily),
                  "series.csv": table(series), "answers/key.csv": table(answers)})
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Only add verified files; never replace")
    mode.add_argument("--score", type=Path, nargs=2, metavar=("MODEL.inp", "OBS.csv"))
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        compile_tools(tmp)
        if args.score:
            model, obs = (p.read_text(encoding="utf-8-sig") for p in args.score)
            passed = True
            for engine in ENGINES:
                for error, sensor, time in score(run(tmp, model, engine), obs):
                    print(engine, "PASS" if error < .01 else "FAIL", sensor, time, f"{error:.6f}")
                    passed &= error < .01
            return int(not passed)
        files = build(tmp)
    for name, text in files.items():
        path = HERE/name
        if path.exists() or not args.write:
            require(path.read_bytes() == text.encode("ascii"), f"Archive mismatch: {name}")
    if args.write:
        for name, text in files.items():
            path = HERE/name
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("x", encoding="ascii") as f:
                    f.write(text)
    print(f"PASS: {len(files)} artifacts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
