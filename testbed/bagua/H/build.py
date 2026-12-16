"""Rebuild the BaguaTown H meter ledgers, daily INPs and blind exercises."""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import ledger
from ledger import DAYS, GROUP_NODE, HOTEL, ensure, index, parse, split

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"G"))
import check as dma
from bagua_a2 import VOLUMES, sections
from bagua_pumps import CASES, TIMES, compare, compile_tools, demands, run, table


def profiles(rows):
    return {r[0]: r[3] for r in rows["[JUNCTIONS]"] if len(r) == 4}


def weights(rows):
    # Fixed-point weights preserve G2's input precision before rounding to whole litres.
    return {r[0]: round(float(r[2])*10**12) for r in rows["[JUNCTIONS]"]}


def allocate(rows, label):
    kinds, w = profiles(rows), weights(rows)
    first = {}
    for kind, volume in VOLUMES[label].items():
        if kind != "OTHER":
            first.update(split(volume*1000, {n: w[n] for n in kinds if kinds[n] == kind}))
    second = first.copy()
    ensure(first[HOTEL] == (70000 if label == "low" else 300000), "Hotel basis")
    second[HOTEL] += first[HOTEL]//5
    return first, second


def model(base, name, loads):
    lines = base.splitlines()
    lines[1] = name+" | Synthetic meter allocation (baseline class, not actual supply)"
    lines[4] = "; Metered demand excludes OTHER and emitter flow. See H/README.md."
    for i in range(lines.index("[JUNCTIONS]")+1, lines.index("[RESERVOIRS]")):
        row = lines[i].split()
        if row and row[0] in loads:
            row[2] = f"{loads[row[0]]/86400:.12f}"
            lines[i] = " ".join(row)
    return "\n".join(lines)+"\n"


def check_inputs(base_rows, rows, loads, expected):
    """Check each hourly allocation, not only the city total."""
    kinds = profiles(base_rows)
    actual, original = demands(rows), demands(base_rows)
    ensure(kinds == profiles(rows) and rows["[EMITTERS]"] == base_rows["[EMITTERS]"], "G2 profiles/leaks")
    ensure(loads.keys() == {n for n in kinds if kinds[n] != "OTHER"}, "Metered nodes")
    for n, profile in original.items():
        if n not in loads:
            ensure(profile == actual[n], f"Changed unmetered demand {n}")
        else:
            ensure(abs(loads[n]-expected[n]) < 1e-6, f"Ledger allocation {n}")
            ratio = loads[n]/(sum(profile)*3600)
            ensure(len(profile) == len(actual[n]) == 24 and
                   all(abs(new-old*ratio) < 1e-8 for old, new in zip(profile, actual[n])), f"Profile {n}")


def archive_ledger(files, bases, zones):
    kinds = profiles(bases["high"])
    ensure(kinds == profiles(bases["low"]), "Different G2 sites")
    files["points.csv"] = table(ledger.services(kinds, zones, weights(bases["high"])))
    points = index(parse(files["points.csv"]), "point")
    ledger.validate_points(points, kinds, zones)
    factors = defaultdict(list)
    for kind, *values in bases["high"]["[PATTERNS]"]:
        factors[kind].extend(map(float, values))
    ensure(bases["low"]["[PATTERNS]"] == bases["high"]["[PATTERNS]"], "Patterns")
    targets = {label: allocate(rows, label) for label, rows in bases.items()}
    volumes = {label: [ledger.distribute(points, target, day) for day, target in zip(DAYS, pair)]
               for label, pair in targets.items()}
    meters, estimates = ledger.installations(points, volumes["high"], {k: max(v) for k, v in factors.items()})
    files["specs.csv"] = table([["spec", "model_or_family", "dn_mm", "R", "Q1_Lph", "Q2_Lph", "Q3_m3h"],
                               *ledger.SPECS])
    files["meters.csv"] = table(meters)
    devices = index(parse(files["meters.csv"]), "meter")
    corrected = [["load", "meter", "sample_time", "arrival_time", "estimated_L", "actual_L",
                  "H1_delta_L", "H2_delta_L"]]
    changes = [["load", "point", "old_meter", "new_meter", "exchange_time", "before_L", "after_L", "H2_L"]]
    node_rows = [["load", "day", "node", "district", "profile", "accounts", "residents", "master_count",
                  "master_check_L", "sub_L", "direct_L", "net_metered_L", "rounding_vs_G2_L", "growth_L"]]
    totals = {}
    daily = [["point", "low_H1_L", "low_H2_L", "high_H1_L", "high_H2_L"]]
    consumption = []
    for label, rows in bases.items():
        stream = "readings-"+label+".csv"
        raw = ledger.registers(devices, estimates, volumes[label], sum(factors["HOME"][:12])/24)
        files[stream] = table(raw)
        usage, loads, swapped, revised = ledger.replay(points, devices, parse(files[stream]))
        ensure(usage == volumes[label] and tuple(loads) == targets[label], "Replay differs from generation")
        changes.extend([label, *r] for r in swapped)
        corrected.extend([label, *r] for r in revised)
        consumption.extend(usage)
        base_load = demands(rows)
        for day, litres, net in zip(DAYS, usage, loads):
            by_node = defaultdict(Counter)
            for p, rec in points.items():
                stats = by_node[rec["node"]]
                stats["accounts"] += bool(rec["account"])
                stats["residents"] += int(rec["residents"] or 0)
                stats["masters"] += rec["role"] == "MASTER"
                stats[rec["role"]] += litres[p]
            for node, s in sorted(by_node.items()):
                rounding = loads[0][node]-sum(base_load[node])*3600
                ensure(abs(rounding) < 1 and s["SUB"] == s["MASTER"] and
                       s["SUB"]+s["DIRECT"] == net[node], f"Site reconciliation {node}")
                node_rows.append([label, day, node, zones[node], kinds[node], s["accounts"], s["residents"],
                                  s["masters"], s["MASTER"], s["SUB"], s["DIRECT"], net[node], rounding,
                                  net[node]-loads[0][node]])
        totals[label] = usage, loads
    daily.extend([p, *(v[p] for v in consumption)] for p in points)
    files["answers/point-days.csv"] = table(daily)
    files["answers/replacements.csv"] = table(changes)
    files["answers/corrections.csv"] = table(corrected)
    files["nodes.csv"] = table(node_rows)
    return points, totals


def simulate(tmp, text, zones, case, expected, baseline, stats, daily):
    rows = sections(text)
    traces = {e: run(tmp, text, e) for e in dma.ENGINES}
    compare(*traces.values(), text)
    for e, trace in traces.items():
        _, totals, (source, peak, residual) = dma.verify(rows, zones, trace, e, False, expected)
        for area, values in totals.items():
            daily.append([case, e, area, *values[:3]])
        stats.append([case, e, expected, source, sum(x[2] for x in totals.values()), peak, residual])
        if baseline:
            # H1 may differ only by allocation to whole litres.
            for kind in ("N", "L"):
                delta = max(abs(trace[t][kind][k]-baseline[e][t][kind][k]) for t in TIMES for k in trace[t][kind])
                ensure(delta < .001, f"G2 to H1 drift {e} {kind}: {delta}")
    return traces


def build(tmp):
    files = {}
    sources = {label: (HERE.parent/f"G/reference/BaguaTown-G2-{label}-{size}.inp").read_text()
               for label, size, *_ in CASES}
    zones = dma.district_map()
    bases = {k: sections(v) for k, v in sources.items()}
    points, accounting = archive_ledger(files, bases, zones)
    master = next(p for p, r in points.items() if r["node"] == GROUP_NODE and r["role"] == "MASTER")
    stats = [["case", "engine", "fixed_m3", "supply_m3", "leak_m3", "peak_mps", "node_error_Lps"]]
    daily = [["case", "engine", "district", "net_m3", "fixed_use_m3", "leak_m3"]]
    answers = [["case", "cause", "node", "extra_L", "restore_Lps", "engine", "max_error_Lps", "sensor", "time"]]
    for label, size, *_ in CASES:
        usage, loads = accounting[label]
        base = sources[label]
        baseline = {e: run(tmp, base, e) for e in dma.ENGINES}
        other = VOLUMES[label]["OTHER"]/2
        for i, day in enumerate(DAYS):
            name = f"BaguaTown-{day}-{label}-{size}"
            net = loads[i]
            fixed = sum(net.values())/1000+other
            ensure(fixed == size-other+(i*loads[0][HOTEL]/5000), "Fixed water budget")
            node = GROUP_NODE if i == 0 else HOTEL
            extra = usage[0][master] if i == 0 else loads[0][HOTEL]-net[HOTEL]
            cause = "double_count_"+master if i == 0 else "stale_hotel_volume"
            truth = model(base, name, net)
            check_inputs(bases[label], sections(truth), net, allocate(bases[label], label)[i])
            print(name, "metered", sum(net.values())/1000, "m3")
            reference = simulate(tmp, truth, zones, "reference/"+name, fixed,
                                 baseline if i == 0 else None, stats, daily)
            files["reference/"+name+".inp"] = truth
            obs = table([dma.COLUMNS, *dma.readings(reference["ep30"])])
            files["exercise/"+name+"-observations.csv"] = obs
            wrong = net.copy()
            wrong[node] += extra
            bad = model(base, name, wrong)
            files["exercise/"+name+".inp"] = bad
            faulty = simulate(tmp, bad, zones, "exercise/"+name, fixed+extra/1000, None, stats, daily)
            restore = f"{net[node]/86400:.12f}"
            source_line, = [r for r in sections(bad)["[JUNCTIONS]"] if r[0] == node]
            repaired = bad.replace(" ".join(source_line), " ".join([*source_line[:2], restore, source_line[3]]))
            ensure(repaired == truth and extra != 0, "Exercise must differ by exactly one demand")
            for e in dma.ENGINES:
                ensure(all(x[0] < .01 for x in dma.score(reference[e], obs)), f"Repair rejected {name}")
                _, flow = dma.score(faulty[e], obs)
                ensure(flow[0] > .01, f"Undetected fault {name}")
                answers.append([name, cause, node, extra, restore, e, *flow])
    files["answers/key.csv"] = table(answers)
    files["summary.csv"] = table(stats)
    files["districts.csv"] = table(daily)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Only add missing files after all checks pass")
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        compile_tools(tmp)
        files = build(tmp)
    for name, text in files.items():
        path = HERE/name
        if not args.write or path.exists():
            ensure(path.read_bytes() == text.encode("ascii"), f"Changed archive {name}")
    if args.write:
        for name, text in files.items():
            path = HERE/name
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("x", encoding="ascii") as f:
                    f.write(text)
    print(f"PASS: {len(files)} artifacts")


if __name__ == "__main__":
    main()
