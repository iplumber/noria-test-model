"""Reproduce the 168 h reference runs, monitoring packages and blind tests."""
import argparse
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from week import (BAGUA, CFG, DAY, END, EVENTS, FACTORY, HERE, WASH, patterns, prepare, read,
                  require, sections, stamp, table)
from checks import SUMMARY, compare, pumps, solve, verify
from hydraulics import CLOSED, SEEDS, partition
import monitoring


def observations(source, name, trace, ref, cuts, districts):
    base = {file: (source/file).read_text() for file in ("pressure-devices.csv", "flow-devices.csv", "devices.csv")}
    mapping = f"BaguaTown-{source.name}.scada-mapping.json"
    base[f"BaguaTown-{name}.scada-mapping.json"] = (source/mapping).read_text()
    full, training = base.copy(), base.copy()
    records = defaultdict(list)
    measured = {}
    devices = read(source/"devices.csv")
    require(len({r["device"] for r in devices}) == 33, "I2 devices")
    for kind, key in (("pressure", "N"), ("flow", "L")):
        header = ["scadaType", "scadaID", "time", "value"]
        series, fit = [header], [header]
        for r in devices:
            if r["quantity"] != kind:
                continue
            host, role, period = r["host"], r["role"], int(r["period_s"])
            require(period == CFG["period_s"][role] and DAY % period == 0, "Sampling grid")
            for t in range(0, END, period):
                value = round(trace[t][key][host], 6)
                require(abs(ref[t][key][host]-value) < .01, f"Dual-engine reading {t} {host}")
                row = [kind, r["device"], stamp(t), value]
                series.append(row)
                group = "sunday" if t >= 6*DAY else "holdout" if role == "holdout" else "fit"
                records[group].append((t, key, host, value))
                if group == "fit":
                    fit.append(row)
                if role == "balance":
                    measured[t, host] = value
        full[kind+"-series.csv"] = table(series)
        training[kind+"-series.csv"] = table(fit)
    require({k: len(v) for k, v in records.items()} == {"fit": 17280, "holdout": 432, "sunday": 2952},
            "Observation split")
    for i, t in enumerate(list(trace)[:-1]):
        net = defaultdict(float)
        for k, (left, right) in cuts.items():
            if k in CLOSED:
                continue
            pipe = CFG["meter_pipe_for_valve"].get(k, k)
            q = measured[t, pipe]
            require(abs(q-trace[t]["L"][k]) < .001, f"Meter {k}")
            net[left] -= q
            net[right] += q
        for j, area in enumerate(SEEDS):
            row = districts[1+i*len(SEEDS)+j]
            require(row[1] == area and abs(net[area]-row[2]) < .001, f"Observed {area} {t}")
    return full, training, records


def correct(text, trial, fit):
    """One unknown integer m³/h, one known site/calendar. No validation data here."""
    residuals = defaultdict(float)
    for t, key, host, value in fit:
        if key == "L" and host in ("INLET", "INLET2") and t//3600 in EVENTS:
            residuals[t] += 3.6*(value-trial[t][key][host])
    require(len(residuals) == 8 and all(t//DAY == 3 for t in residuals), "Thursday only")
    rate = round(sum(residuals.values())/len(residuals))
    rows = sections(text)
    base, pattern = next(r[2:] for r in rows["[JUNCTIONS]"] if r[0] == FACTORY)
    lines, i = [], 0
    for line in text.splitlines():
        if line.startswith(pattern+" "):
            parts = line.split()
            for j in range(1, len(parts)):
                if i in EVENTS:
                    parts[j] = f"{float(parts[j])+rate/3.6/float(base):.12f}"
                i += 1
            line = " ".join(parts)
        lines.append(line)
    require(i == 168, "Factory schedule")
    return rate, "\n".join(lines)+"\n"


def score(name, version, engine, result, observations):
    for group, samples in observations.items():
        passed = True
        for key in ("N", "L"):
            errors = [(abs(result[t][k][obj]-value), t, obj) for t, k, obj, value in samples if k == key]
            worst, t, obj = max(errors)
            passed &= worst < .01
            yield [name, version, engine, group, key, len(errors), obj, stamp(t), worst]
        require(passed == (version == "corrected"), f"Unexpected {version} score: {group}")


def build(tmp):
    files, folders = {}, []
    summary = [SUMMARY]
    deltas = [["case", "model", "quantity", "steps", "objects", "worst_id", "time", "max_abs"]]
    scores = [["case", "model", "engine", "group", "quantity", "samples", "worst_id", "time", "max_abs"]]
    answers = [["case", "node", "time", "est_m3h", "before_factor", "corrected_factor"]]
    for suffix in ("low-6000", "high-15000"):
        name = "J-"+suffix
        source, ledger, text, question, expected = prepare(suffix)
        dma, cuts = partition(sections(text))
        print(name)
        a, b = solve(tmp, text)
        deltas.extend(compare(name, "reference", a, b))
        ref, *_ = verify(name, text, "ep22", a, dma, cuts, expected)
        stats, station, units, districts = verify(name, text, "ep30", b, dma, cuts, expected)
        require(abs(ref[-1][14]-stats[-1][14]) < .05, "Weekly energy")
        summary.extend(ref+stats)
        full, training, records = observations(source, name, b, a, cuts, districts)
        full.update(ledger)
        full.update({"station.csv": table(station), "pumps.csv": table(units), "districts.csv": table(districts)})
        for folder, package, inp in (("reference", full, text), ("exercise", training, question)):
            package[f"BaguaTown-{name}.inp"] = inp
            folders.append(f"{folder}/{name}")
            files.update({f"{folder}/{name}/{k}": v for k, v in package.items()})

        trial = solve(tmp, question)
        rate, corrected = correct(question, trial[1], records["fit"])
        require(rate*1000 == WASH[suffix.split("-")[0]], "Unrecovered rate")
        corrected_run = solve(tmp, corrected)
        for kind, results in (("exercise", trial), ("corrected", corrected_run)):
            deltas.extend(compare(name, kind, *results))
            for engine, tr in zip(("ep22", "ep30"), results):
                scores.extend(score(name, kind, engine, tr, records))
                # Exercise volumes exclude the wash; all other acceptance checks still apply.
                volumes = [v-rate*sum(h//24 == d for h in EVENTS) if kind == "exercise" else v
                           for d, v in enumerate(expected)]
                verify(name, question if kind == "exercise" else corrected, engine, tr, dma, cuts, volumes)
        key = "W"+FACTORY
        before, after, target = [patterns(sections(inp))[key] for inp in (question, corrected, text)]
        require(max(abs(x-y) for x, y in zip(after, target)) < 2e-12, "Restored profile")
        for h in sorted(EVENTS):
            answers.append([name, FACTORY, stamp(3600*h), rate, f"{before[h]:.12f}", f"{after[h]:.12f}"])
    files.update({"summary.csv": table(summary), "engines.csv": table(deltas),
                  "answers/scores.csv": table(scores), "answers/correction.csv": table(answers)})
    return files, folders


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Only add missing verified files")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        pumps.compile_tools(tmp)
        files, folders = build(tmp)
        for path, content in files.items():
            if not args.write or (HERE/path).exists():
                require((HERE/path).read_bytes() == content.encode(), f"Archive mismatch: {path}")
            if args.write:
                (tmp/path).parent.mkdir(parents=True, exist_ok=True)
                (tmp/path).write_text(content, encoding="utf-8")
        with patch.object(monitoring, "HERE", HERE):
            monitoring.check_mac([(tmp if args.write else HERE)/f for f in folders])
        if args.write:
            for path, content in files.items():
                if not (HERE/path).exists():
                    (HERE/path).parent.mkdir(parents=True, exist_ok=True)
                    with (HERE/path).open("x", encoding="utf-8") as f:
                        f.write(content)
    print("PASS:", len(files), "artifacts")


if __name__ == "__main__":
    main()
