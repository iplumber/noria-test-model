"""Instructor-only evidence, computed against the actual rounded delivery records."""
import csv
import io
from collections import defaultdict
from datetime import datetime
from math import sqrt
from statistics import mean

from cases import (AM, CUTS, DMA, EMIT, KIND, METERS, NIGHT, SEEDS, STEPS, USERS, WINDOWS,
                   clock, demands, require, sections, table)

START = datetime.fromisoformat("2026-12-14T00:00:00+08:00")


def readings(package, ref, test):
    samples, errors = defaultdict(dict), defaultdict(dict)
    rows = [["device", "time", "observed", "simulated", "sim_minus_obs", "delta_m3", "running_m3"]]
    summary = [["device", "window", "count", "mean_signed", "min_signed", "max_signed", "max_abs",
                "worst_at", "MAE", "RMSE", "delta_m3"]]
    for kind, key in (("pressure", "N"), ("flow", "L")):
        for r in csv.DictReader(io.StringIO(package[kind+"-series.csv"])):
            device, value = r["scadaID"], float(r["value"])
            t = (datetime.fromisoformat(r["time"])-START).total_seconds()
            require(t in STEPS and t not in samples[device] and r["scadaType"] == kind, device)
            t = int(t)
            require(value == round(ref[t][key][device[2:]], 6), "Observation not from reference")
            samples[device][t] = value
    for device, obs in samples.items():
        require(list(obs) == STEPS, device)
        flow = device.startswith("Q_")
        total = 0.
        for t, value in obs.items():
            simulated = test[t]["L" if flow else "N"][device[2:]]
            delta = errors[device][t] = simulated-value
            total += delta*.9
            rows.append([device, clock(t), value, simulated, delta, delta*.9 if flow else "", total if flow else ""])
        for label, window in WINDOWS.items():
            v = [errors[device][t] for t in window]
            worst = max(window, key=lambda t: abs(errors[device][t]))
            summary.append([device, label, len(v), mean(v), min(v), max(v), max(map(abs, v)), clock(worst),
                            mean(map(abs, v)), sqrt(mean(d*d for d in v)), .9*sum(v) if flow else ""])
    return samples, errors, {"residuals.csv": table(rows), "meters.csv": table(summary)}


def intervals(times):
    """Half-open intervals; never wrap 24:00 back into the same date."""
    spans = []
    for t in times:
        if spans and spans[-1][1] == t:
            spans[-1][1] += 900
        else:
            spans.append([t, t+900])
    return "|".join(clock(a)+"-"+clock(b) for a, b in spans), max([b-a for a, b in spans] or [0])//60


def pressure(case, ref, test, samples):
    rows = [["model", "node", "dma", "instrumented", "min_m", "min_at", "max_m", "low_min",
             "longest_low_min", "low_intervals", "category", "near_20", "night_high_min", "night_high_intervals"]]
    for label, trace in (("reference", ref), ("trial", test)):
        counts = defaultdict(int)
        for n in USERS:
            values = {t: trace[t]["N"][n] for t in STEPS}
            low = [t for t in STEPS if values[t] < 20]
            high = [t for t in NIGHT if DMA[n].startswith("L") and values[t] > 45]
            near = abs(min(values.values())-20) <= .30
            group = ("none" if not low else "all" if len(low) == 96 else
                     "peak_only" if set(low) <= set(AM) else "other")
            counts[group] += 1
            counts["near"] += int(near)
            counts["high"] += bool(high)
            observed = "P_"+n in samples
            require(observed or not (low or high or near), f"Missing critical observation: {n}")
            periods, longest = intervals(low)
            rows.append([label, n, DMA[n], int(observed), min(values.values()), clock(min(values, key=values.get)),
                         max(values.values()), len(low)*15, longest, periods, group, int(near),
                         15*len(high), intervals(high)[0]])
        expected = {"AB06-A": (6, 3, 1, 5, 0), "AB06-C": (0, 1, 0, 2, 0)}.get(case, (0, 0, 0, 0, 0))
        if case == "AB06-B" and label == "reference":
            expected = (0, 0, 0, 0, 3)
        require(tuple(counts[k] for k in ("all", "peak_only", "other", "near", "high")) == expected,
                f"{case} {label} pressure counts: {counts}")
    return table(rows)


def balances(case, texts, ref, test, samples):
    before, after = [demands(sections(text)) for text in texts]
    rows = [["time", "dma", "observed_net_Lps", "simulated_net_Lps", "delta_net_Lps",
             "delta_user_Lps", "delta_leak_Lps", "closure_Lps"]]
    summary = [["window", "dma", "delta_net_m3", "delta_user_m3", "delta_leak_m3", "closure_m3"]]
    totals = defaultdict(float)
    for t in STEPS:
        obs, sim, use, loss = [defaultdict(float) for _ in range(4)]
        for link, meter in METERS.items():
            a, b = CUTS[link]
            for values, rate in ((obs, samples["Q_"+meter][t]), (sim, test[t]["L"][meter])):
                values[a] -= rate
                values[b] += rate
        for n, d in DMA.items():
            diff = after[n][t//3600]-before[n][t//3600]
            if abs(diff) > 1e-10:
                require(case == "AB01" and t in AM and KIND[n] == "HOME"
                        and ((d == "H3" and diff > 0) or (d in ("L1", "L2") and diff < 0)), n)
            use[d] += diff
            loss[d] += EMIT.get(n, 0)*(sqrt(test[t]["N"][n])-sqrt(ref[t]["N"][n]))
        require(abs(sum(use.values())) < 1e-8, "Not conserved")
        if case == "AB01" and t in AM:
            require(use["L1"] < 0 and use["L2"] < 0 and use["H3"] > 0, "Transfer")
        for d in SEEDS:
            diff = sim[d]-obs[d]
            err = diff-use[d]-loss[d]
            require(abs(err) < .002, f"{case}: {d} {t} measured closure")
            rows.append([clock(t), d, obs[d], sim[d], diff, use[d], loss[d], err])
            for label, window in WINDOWS.items():
                if t in window:
                    for i, value in enumerate((diff, use[d], loss[d], err)):
                        totals[label, d, i] += .9*value
    for label in WINDOWS:
        for d in SEEDS:
            summary.append([label, d, *(totals[label, d, i] for i in range(4))])
    if case == "AB01":
        require(abs(totals["day", "H3", 1]-138.70707) < .001, "Moved volume")
    return {"dma-series.csv": table(rows), "dma.csv": table(summary)}


def answers(case, package, texts, ref, test):
    samples, e, files = readings(package, ref, test)
    files["service.csv"] = pressure(case, ref, test, samples)
    files.update(balances(case, texts, ref, test, samples))
    changes = [["section", "object", "attribute", "start", "end", "reference", "trial"]]
    left, right = map(sections, texts)
    require(left.keys() == right.keys(), "Changed sections")
    for key in left:
        if key not in ("[PATTERNS]", "[CONTROLS]", "[VALVES]"):
            require(left[key] == right[key], key)
    # Report the edited inputs, not just the differences of their hydraulic consequences.
    for key in ("[VALVES]", "[CONTROLS]", "[PATTERNS]"):
        require(len(left[key]) == len(right[key]), key)
        if key == "[PATTERNS]":
            continue
        for a, b in zip(left[key], right[key]):
            if a == b:
                continue
            idx = 5 if key == "[VALVES]" else 2
            require(a[:idx]+a[idx+1:] == b[:idx]+b[idx+1:], key)
            start = 0 if idx == 5 else int(a[-1].split(":")[0])
            end = next(h for h in (7, 8, 12, 23, 24) if h > start)
            changes.append([key, a[0] if idx == 5 else a[1], "setting_m", clock(start*3600),
                            clock(end*3600), a[idx], b[idx]])
    for (a, *x), (b, *y) in zip(left["[PATTERNS]"], right["[PATTERNS]"]):
        require(a == b and (not a.startswith("RUN") or x == y), "Pump scheduling")
    q1, q2 = demands(left), demands(right)
    for n in USERS:
        for h in range(24):
            if q1[n][h] != q2[n][h]:
                changes.append(["[PATTERNS]", n, "demand_Lps", clock(h*3600), clock((h+1)*3600),
                                f"{q1[n][h]:.12f}", f"{q2[n][h]:.12f}"])
    require(len(changes)-1 == {"AB01": 144, "AB02": 1, "AB06-B": 4}.get(case, 0), case)
    files["changes.csv"] = table(changes)
    if case in ("AB00", "AB06-A", "AB06-C"):
        require(texts[0] == texts[1] and max(abs(v) for r in e.values() for v in r.values()) < .000001, case)
    if case == "AB01":
        for device, sign in (("Q_P074B", -1), ("Q_P106B", -1), ("Q_INLET", 1), ("Q_P046", 1)):
            require(min(sign*e[device][t] for t in AM) > 1 and
                    max(abs(e[device][t]) for t in STEPS if t not in AM) < .03, device)
    if case == "AB02":
        a, b = [sum(e[k][t] for t in AM)*.9 for k in ("Q_P074B", "Q_P106B")]
        require(a < -90 and b > 90 and abs(a+b) < .2 and
                all(abs(e["P_DN_N"][t]+.5) < .001 for t in AM), "False correspondence")
    if case == "AB06-B":
        require(all(abs(e["P_DN_N"][t]+6) < .001 and abs(e["P_DN_S"][t]+6) < .001 for t in NIGHT),
                "Night controls")
    return files
