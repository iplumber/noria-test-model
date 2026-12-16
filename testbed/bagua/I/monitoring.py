"""Build signed, noise-free point observations and verify the Mac CSV reader."""
import csv
import json
import subprocess
from collections import defaultdict
from datetime import datetime, timedelta
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory

from hydraulics import BAGUA, CLOSED, HERE, MAC, PRVS, SEEDS, TIMES, connections, require
from bagua_pumps import table


def midpoint(points):
    lengths = [dist(a, b) for a, b in zip(points, points[1:])]
    offset = sum(lengths)/2
    for a, b, length in zip(points, points[1:], lengths):
        if length and offset <= length:
            return tuple(round(x+(y-x)*offset/length, 3) for x, y in zip(a, b))
        offset -= length
    raise ValueError("Empty flow-meter geometry")


def export(name, rows, cuts, trace, reference, districts):
    cfg = json.loads((HERE/"monitoring.json").read_text())
    start = datetime.fromisoformat(cfg["start"])
    require(start.utcoffset() == timedelta(hours=8) and start.time().isoformat() == "00:00:00", "Local date")
    hosts = cfg["meter_pipe_for_valve"]
    require(hosts.keys() == set(PRVS), "Valve outlets")
    flow_points = {k: hosts.get(k, k) for k in cuts if k not in CLOSED}
    cfg["flow"]["balance"] = list(flow_points.values())
    edges = connections(rows)
    for valve, outlet in hosts.items():
        require(edges[valve][1] == edges[outlet][0] and
                all(abs(step["L"][valve]-step["L"][outlet]) < .001 for step in trace.values()), valve)
    xy = {n: (float(x), float(y)) for n, x, y in rows["[COORDINATES]"]}
    z = {n: float(height) for n, height, *_ in rows["[JUNCTIONS]"]}
    dn = {r[0]: r[4] for r in rows["[PIPES]"]}
    if "I2" in name:
        # Nominal pipe size on the device sheet, not the aged internal bore.
        with (BAGUA/"F/materials.csv").open() as f:
            dn.update({r["pipe"]: r["dn_mm"] for r in csv.DictReader(f)})
    bends = defaultdict(list)
    for k, x, y in rows["[VERTICES]"]:
        bends[k].append((float(x), float(y)))
    files, mapping = {}, {}
    ledger = [["device", "host", "quantity", "unit", "role", "period_s", "origin", "quality"]]
    samples = {}
    for kind, code, unit, key in (("pressure", "N", "m", "epanetNodeIdByPressureModelId"),
                                  ("flow", "L", "L/s", "epanetLinkIdByFlowModelId")):
        devices = [["ID", "NAME", "MODEL", "X", "Y", "DIAMETER", "地面高程", "安装高度", "CONV_ADD", "CONV_MUL"]]
        series = [["scadaType", "scadaID", "time", "value"]]
        bindings = {}
        for role, objects in cfg[kind].items():
            period = cfg["period_s"][role]
            require(period > 0 and period % TIMES[1] == 0 and 86400 % period == 0, "Sampling grid")
            for obj in objects:
                device = ("P_" if code == "N" else "Q_")+obj
                require(obj not in bindings, f"Duplicate {obj}")
                bindings[obj] = obj
                if code == "N":
                    coord, size, ground, mount = xy[obj], "", z[obj], 0
                else:
                    a, b = edges[obj]
                    coord = midpoint([xy[a], *bends[obj], xy[b]])
                    size, ground, mount = dn[obj], "", ""
                devices.append([device, f"{obj} ({unit})", obj, *coord, size, ground, mount, 0, 1])
                ledger.append([device, obj, kind, unit, role, period, "EPANET3_synthetic", "complete"])
                for t in range(0, 86400, period):
                    stamp = (start+timedelta(seconds=t)).isoformat()
                    value = round(trace[t][code][obj], 6)
                    require(abs(value-reference[t][code][obj]) < .01, f"EP22 {obj} {stamp}")
                    series.append([kind, device, stamp, value])
                    samples[obj, t] = value
        mapping[key] = bindings
        mapping[kind+"DeviceCSVFileName"] = kind+"-devices.csv"
        files[kind+"-devices.csv"] = table(devices)
        files[kind+"-series.csv"] = table(series)
    # Rebuild the DMA ledger with the measured pipes instead of the two valve flows.
    require(cfg["period_s"]["balance"] == TIMES[1], "One observation per DMA interval required")
    for t in TIMES[:-1]:
        net = defaultdict(float)
        for k, pipe in flow_points.items():
            left, right = cuts[k]
            net[left] -= samples[pipe, t]
            net[right] += samples[pipe, t]
        for i, area in enumerate(SEEDS):
            row = districts[t//TIMES[1]*len(SEEDS)+i]
            require(row[2] == area and abs(net[area]-row[3]) < .001, f"Observed DMA {area} at {t}")
    files["devices.csv"] = table(ledger)
    files[f"BaguaTown-{name}.scada-mapping.json"] = json.dumps(mapping, indent=2, sort_keys=True)+"\n"
    return files, flow_points


def check_mac(folders):
    """Compile only the existing CSV parser and mapping types, without the UI or bridge."""
    src = MAC/"EPANET3App/EPANET3App"
    raw = (src/"ScadaImport.swift").read_text()
    models, remainder = raw.split("enum ScadaModelObjectResolver {", 1)
    parser = remainder[remainder.index("// MARK: - CSV 解析"):]
    norms = (src/"ScadaAccuracyNorms.swift").read_text()
    role = norms[norms.index("enum ScadaFlowMeterRole:"):norms.index("enum AccuracyModelScenarioPrefs")]
    with TemporaryDirectory() as d:
        core = Path(d)/"ScadaCore.swift"
        core.write_text(models.replace("import EPANET3Bridge\n", "")+role+parser)
        exe = Path(d)/"check"
        subprocess.run(["xcrun", "swiftc", core, HERE/"ImportCheck.swift", "-o", exe], check=True)
        subprocess.run([exe, *folders], check=True)
