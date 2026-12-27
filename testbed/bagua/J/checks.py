"""Check actual solver states, not just the end-of-day reports."""
from collections import defaultdict
from math import pi, sqrt
from unittest.mock import patch

from week import DAY, DATES, END, PUMPS, demands, patterns, require, sections, stamp
import bagua_pumps as pumps
from hydraulics import CLOSED, DAY as DAY_HEAD, NIGHT, PRVS, SEEDS, connections, net_flows, night

SUMMARY = ["case", "engine", "date", "segments", "metered_m3", "other_m3", "leak_m3", "pumped_m3",
           "start_m", "end_m", "min_depth_m", "max_depth_m", "storage_change_m3", "error_m3",
           "est_kWh", "min_pressure_m", "max_pressure_m", "peak_pipe_mps", "max_node_error_Lps",
           "V1_h", "F1_h", "F2_h"]


def solve(tmp, text):
    rows = sections(text)
    step, = [r[2] for r in rows["[TIMES]"] if r[0] == "HYDRAULIC"]
    h, m = map(int, step.split(":"))
    # Reject missing or unexpected events in this fixed-grid fixture. The C driver
    # reports every actual step; no interpolation or removal of short steps.
    with patch.object(pumps, "TIMES", list(range(0, END+1, 3600*h+60*m))):
        a, b = [pumps.run(tmp, text, exe) for exe in ("ep22", "ep30")]
    pumps.compare(a, b, text)
    return a, b


def compare(case, model, a, b):
    for key in ("N", "L"):
        delta, t, obj = max((abs(a[t][key][k]-b[t][key][k]), t, k) for t in a for k in a[t][key])
        yield [case, model, key, len(a), len(a[0][key]), obj, stamp(t), delta]


def verify(name, text, engine, trace, dma, cuts, expected):
    rows = sections(text)
    req = demands(rows)
    z = {n: float(e) for n, e, *_ in rows["[JUNCTIONS]"]}
    links = connections(rows)
    links.update({k: (a, b) for k, a, b, *_ in rows["[PUMPS]"]})
    pipes = {k: float(d) for k, _, _, _, d, *_ in rows["[PIPES]"]}
    emit = {n: float(c) for n, c in rows["[EMITTERS]"]}
    speeds = patterns(rows)
    other = sum(float(q)*86.4 for _, _, q, *k in rows["[JUNCTIONS]"] if k == ["OTHER"])
    require(len(emit) == 8 and len(cuts) == 27 and len(dma) == 108, "I2 topology")
    require(abs(trace[0]["N"]["T1"]-float(rows["[TANKS]"][0][2])) < .00001, "Initial tank")
    times = list(trace)
    station = [["time", "dt_s", "pumped_Lps", "fixed_Lps", "leak_Lps", "INLET_Lps", "INLET2_Lps",
                "BAL_Lps", "depth_m", "est_kW"]]
    units = [["time", "pump", "on", "speed_ratio", "flow_m3h", "head_m", "eff_pct", "water_kW",
              "shaft_kW", "est_electric_kW"]]
    districts = [["time", "dma", "net_Lps", "fixed_Lps", "leak_Lps", "error_Lps"]]
    intervals = []
    for i, (t, s) in enumerate(trace.items()):
        dt = times[i+1]-t if t < END else 0
        h, date = t//3600 % 168, stamp(t)
        p, q = s["N"], s["L"]
        require(p.keys() == z.keys() | {"R01", "T1"} and q.keys() == links.keys()
                and s["S"].keys() == pipes.keys() and s["P"].keys() == PUMPS.keys(), date)
        low, high = min(p[n] for n in z), max(p[n] for n in z)
        peak = max(abs(q[k])*4000/(pi*d*d) for k, d in pipes.items())
        require(20 <= low <= high <= 70 and peak < 2 and 1 < p["T1"] < 6, f"Range {date} {low} {high} {peak}")
        require(q["INLET"] > 0 and q["INLET2"] > 0, date)
        for k in pipes:
            require(s["S"][k] == int(k not in CLOSED) and (k not in CLOSED or abs(q[k]) < .001), k)
        for k in PRVS:
            a, b = links[k]
            state, setting = s["V"][k]
            target = NIGHT if night(t) else DAY_HEAD
            require(state == (2 if engine == "ep30" else 1) and q[k] > 0 and
                    abs(setting+z[b]-target) < .001 and abs(p[b]-setting) < .001
                    and p[a]+z[a] > target+1, f"{engine} {k} {date}")
        for k, a, b, d, kind, _, loss in rows["[VALVES]"]:
            if kind == "TCV":
                v = q[k]*4000/(pi*float(d)**2)
                require(abs(p[a]+z[a]-p[b]-z[b]-float(loss)*v*abs(v)/19.62) < .0001, k)
        net = net_flows(links, q)
        use, loss, transfer = defaultdict(float), defaultdict(float), defaultdict(float)
        worst = 0.
        for n, profile in req.items():
            fixed = profile[h % len(profile)]
            leak = emit.get(n, 0)*sqrt(p[n])
            worst = max(worst, abs(net[n]-fixed-leak))
            if n in dma:
                use[dma[n]] += fixed
                loss[dma[n]] += leak
        require(worst < .001, f"Node balance {date}: {worst}")
        for k, (a, b) in cuts.items():
            transfer[a] -= q[k]
            transfer[b] += q[k]
        for area in SEEDS:
            residual = transfer[area]-use[area]-loss[area]
            require(abs(residual) < .002, f"{area} at {date}")
            districts.append([date, area, transfer[area], use[area], loss[area], residual])
        for zone in ("H", "L"):
            require(abs(sum(transfer[k]-use[k]-loss[k] for k in SEEDS if k.startswith(zone))) < .002, zone)
        power = 0.
        for k in PUMPS:
            result = pumps.pump_result(k, q[k], p["OUT"]+z["OUT"]-pumps.SUCTION, s["P"][k], speeds["RUN"+k][h])
            units.append([date, k, *result])
            power += result[-1]
        discharge, fixed, leak = sum(q[k] for k in PUMPS), sum(use.values()), sum(loss.values())
        require(abs(discharge-fixed-leak-q["BAL"]) < .002 and
                abs(discharge+transfer["WTP"]-q["BAL"]) < .002, date)
        station.append([date, dt, discharge, fixed, leak, q["INLET"], q["INLET2"], q["BAL"], p["T1"], power])
        if dt:
            change = (trace[t+dt]["N"]["T1"]-p["T1"])*pumps.AREA
            require(abs(change-q["BAL"]*dt/1000) < .001 and t+dt <= (t//DAY+1)*DAY, date)
            intervals.append(dict(t=t, pumped=discharge*dt/1000, fixed=fixed*dt/1000, leak=leak*dt/1000,
                                  bal=q["BAL"]*dt/1000, energy=power*dt/3600, low=low, high=high, peak=peak,
                                  worst=worst, **{k: s["P"][k][0]*dt/3600 for k in PUMPS}))
    summary = []
    for d, label in enumerate(DATES+["week"]):
        start, days, metered = (d*DAY, 1, expected[d]) if d < 7 else (0, 7, sum(expected))
        end = start+days*DAY
        part = [r for r in intervals if start <= r["t"] < end]
        def total(key):
            return sum(r[key] for r in part)
        depths = [trace[t]["N"]["T1"] for t in times if start <= t <= end]
        change = (depths[-1]-depths[0])*pumps.AREA
        error = total("pumped")-total("fixed")-total("leak")-change
        require(abs(total("fixed")-metered-days*other) < .001 and abs(error) < .02*days and
                abs(total("bal")-change) < .02*days, f"{engine} {label} balance {error}")
        if days == 1:
            lead, lag = ("F1", "F2") if d % 2 == 0 else ("F2", "F1")
            if "high" in name:
                require(total(lead) > total(lag) > 0, f"Rotation {label}")
            else:
                require(total("F1") == 0 and total("F2") == int(d == 5)
                        and trace[131*3600]["P"]["F2"][0] == 1, f"Saturday peak {label}")
            require(total("V1") == 24, f"V1 {label}")
        summary.append([name, engine, label, len(part), metered, other*days, total("leak"), total("pumped"),
                        depths[0], depths[-1], min(depths), max(depths), change, error, total("energy"),
                        min(r["low"] for r in part), *(max(r[k] for r in part) for k in ("high", "peak", "worst")),
                        *(total(k) for k in PUMPS)])
    return summary, station, units, districts
