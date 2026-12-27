"""Recreate the blind packages and private keys, verify first, never overwrite."""
import argparse
import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cases import (BASE, CUTS, DMA, HERE, I, IDS, KIND, METERS, ORIGINAL, PRVS, STEPS, TIMES, USERS, Z,
                   clock, head, model, require, run, simulate, table)
from evidence import answers
import monitoring
from bagua_pumps import compile_tools

PUBLIC = {"task.md", "nodes.csv", "boundaries.csv", "devices.csv", "storage.csv",
          "pressure-devices.csv", "flow-devices.csv", "pressure-series.csv", "flow-series.csv"}
EXTRA = ["J1939924923", "J1939924935", "J1939924936", "J2032541116", "J2032541124",
         "J2032541131", "J2032541195", "J2032541207", "J7771904528", "J7771908318",
         "S1939924952_7432437718_0", "J7771908337", "S2032541127_12145307105_0"]


def config(tmp):
    cfg = json.loads((I/"monitoring.json").read_text())
    for key in ("pressure", "flow"):
        cfg[key]["check"].extend(cfg[key].pop("holdout"))
    cfg["pressure"]["check"].extend(EXTRA)
    cfg["period_s"] = {"check": 900, "balance": 900}
    (tmp/"monitoring.json").write_text(json.dumps(cfg))


def package(tmp, case, token, text, ref, alt, districts):
    # Only geometry and device IDs are taken from the common layout. All observations
    # are reference-engine states, including the three formerly hourly instruments.
    with patch.object(monitoring, "HERE", tmp):
        files, _ = monitoring.export("I2", BASE, CUTS, ref, alt, districts)
    stem = "BaguaTown-"+token
    files[stem+".scada-mapping.json"] = files.pop("BaguaTown-I2.scada-mapping.json")
    files[stem+".inp"] = text
    files["task.md"] = (HERE/("pressure.md" if case.startswith("AB06") else "flow.md")).read_text()
    files["task.md"] += "\n"+(HERE/"format.md").read_text()
    files["boundaries.csv"] = (I/"boundaries.csv").read_text()
    ledger = list(csv.DictReader(io.StringIO(files["boundaries.csv"])))
    require(len(ledger) == len(CUTS) and
            {r["link"]: (r["from_dma"], r["to_dma"]) for r in ledger} == CUTS and
            {r["link"]: r["flow_device"] for r in ledger if r["state"] != "closed"}
            == {k: "Q_"+v for k, v in METERS.items()}, "Boundary labels and meter direction")
    files["nodes.csv"] = table([["node", "dma", "demand_class", "service_point"]]+[
        [n, DMA.get(n, "WTP"), KIND.get(n, ""), int(n in USERS)] for n, *_ in BASE["[COORDINATES]"]])
    files["storage.csv"] = table([["elapsed", "T1_depth_m"]]+[[clock(t), ref[t]["N"]["T1"]] for t in TIMES])
    for kind in ("pressure", "flow"):
        require(len(files[kind+"-series.csv"].splitlines()) == 1+23*len(STEPS), kind)
    require(set(files) == PUBLIC | {stem+".inp", stem+".scada-mapping.json"}, "Unexpected attachment")
    for filename, body in files.items():
        require(not any(secret in filename+body for secret in (*IDS, "I2-high", "../", "reference.inp",
                                                                 "answers/", "build.py", "cases.py")), filename)
    require(";" not in text, "INP comment")
    return files


def pack(files):
    # Keep metadata constant, including modification times. No directory entries or links.
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for filename, content in sorted(files.items()):
            archive.writestr(zipfile.ZipInfo(filename), content.encode(), compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def schedules(case):
    rows = [["model", "valve", "start", "end", "outlet_head_m", "setting_m"]]
    for trial in (False, True):
        for valve in PRVS:
            downstream = next(r[2] for r in BASE["[VALVES]"] if r[0] == valve)
            for start, end in zip((0, 7, 8, 12, 23), (7, 8, 12, 23, 24)):
                value = head(case, trial, valve, start)
                rows.append(["trial" if trial else "reference", valve, clock(start*3600), clock(end*3600),
                             value, value-Z[downstream]])
    return table(rows)


def build(tmp):
    compile_tools(tmp)
    config(tmp)
    products = {}
    index = [["case", "package_id", "zip_sha256", "reference_sha256", "trial_sha256"]]
    traces = [["case", "model", "engine", "users_m3", "other_m3", "leak_m3", "pumped_m3",
               "storage_change_m3", "error_m3", "max_engine_diff_m", "max_engine_diff_Lps"]]
    folders = []
    common = {}
    for case, token in IDS.items():
        print(case, flush=True)
        truth, trial = [model(case, flag) for flag in (False, True)]
        a, b, stats, districts = simulate(tmp, case, False, truth)
        if case == "AB00":
            for exe, trace in (("ep22", a), ("ep30", b)):
                src = run(tmp, ORIGINAL, exe)
                for key in ("N", "L"):
                    require(max(abs(src[t][key][k]-trace[t][key][k]) for t in TIMES for k in src[t][key])
                            < .001, f"Neutral patterns altered baseline: {exe} {key}")
        traces.extend(stats)
        files = package(tmp, case, token, trial, b, a, districts)
        for filename in PUBLIC-{"storage.csv", "pressure-series.csv", "flow-series.csv", "task.md"}:
            require(common.setdefault(filename, files[filename]) == files[filename], filename)
        data = pack(files)
        products["delivery/"+token+".zip"] = data
        folder = tmp/token
        folder.mkdir()
        folders.append(folder)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            require(set(archive.namelist()) == set(files) and archive.testzip() is None, token)
            for filename in archive.namelist():
                (folder/filename).write_bytes(archive.read(filename))
        delivered = {p.name: p.read_text() for p in folder.iterdir()}
        require(delivered == files, "ZIP readback")
        test_text = delivered[f"BaguaTown-{token}.inp"]
        _, test, stats, _ = simulate(tmp, case, True, test_text)
        traces.extend(stats)
        evidence = answers(case, delivered, (truth, test_text), b, test)
        evidence["reference.inp"] = truth
        evidence["schedule.csv"] = schedules(case)
        for file, body in evidence.items():
            products[f"private/{case}/{file}"] = body.encode()
        index.append([case, token, *(hashlib.sha256(x).hexdigest() for x in (data, truth.encode(), trial.encode()))])
    products["private/index.csv"] = table(index).encode()
    products["private/engines.csv"] = table(traces).encode()
    return products, folders


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Only add missing verified artifacts")
    args = parser.parse_args()
    with TemporaryDirectory() as root:
        files, folders = build(Path(root))
        for path, data in files.items():
            if (HERE/path).exists() or not args.write:
                require((HERE/path).read_bytes() == data, f"Archive mismatch: {path}")
        monitoring.check_mac(folders)
        if args.write:
            for path, data in files.items():
                dest = HERE/path
                if not dest.exists():
                    dest.parent.mkdir(exist_ok=True, parents=True)
                    with dest.open("xb") as stream:
                        stream.write(data)
    print("PASS:", len(IDS), "blind packages;", len(files), "artifacts")


if __name__ == "__main__":
    main()
