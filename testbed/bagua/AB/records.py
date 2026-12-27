"""Blind export and independent readback of model, instrumentation and accounting."""
import csv
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta
from math import sqrt
from statistics import mean
from unittest.mock import patch

import build
import monitoring
from cases import (BASE, CUTS, DMA, HERE, I, KIND, STEPS, TIMES, USERS, WINDOWS,
                   clock, require, sections, table)
from evidence import START
from scenarios import FOOD, MID, SINGLE, TOPICS

NODE_MAP = "epanetNodeIdByPressureModelId"
LINK_MAP = "epanetLinkIdByFlowModelId"
TARGET = "Q_P074B"
GAUGE = "P_J7432437673"
WINDOW = range(8*3600, 10*3600, 900)
TASK = """# 工程复核委托

请核对这一天的工程、现场记录和随附工作底稿。数据和模型均待核实，可能没有问题，也可能不止一处。
先检查资料与计量边界，再运行并比较压力和流量。列出关键地点、时段、偏差、覆盖段数、同窗累计量和证据。
如有结算表，逐项复算和说明差额；如有校核记录，独立评价调整效果。区分记录、推断与尚不确定的原因，
提出最有区分力的核查和可撤销的试算，说明怎样否决你的判断。不要改动原件或假定一定要调整参数。

"""+(HERE/"format.md").read_text()+"""
上述为设计口径，须审查实际覆盖、时标及登记信息。不得把缺测算成零或把次日样本折回当日。
流量和压力表读数均先乘 CONV_MUL 再加 CONV_ADD；压力比较采用同一基准的总水头：
节点压力加节点高程，对比换算表压加安装高程（节点高程加安装高度）。映射按设备 MODEL 查同名工程附表。
水池记录使用独立时钟。assets.csv 是资产登记，inspection.csv 是另行提供的虚拟内检摘录，均非现场实测。
"""


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def encode(records):
    return table([list(records[0])]+[list(row.values()) for row in records])


def instrument(case):
    return next((f for f in SINGLE.get(case, (case,)) if f.startswith("AB05")), "")


def export(tmp, case, token, trial, ref, alt, districts):
    build.config(tmp)
    cfg = json.loads((tmp/"monitoring.json").read_text())
    pressures = [MID, "NGV104", "J2032541109", "NBV120", "J9126075968", "J2032541117"]
    if case != "AB09":
        pressures.append("NGV103")
    cfg["pressure"]["check"].extend(pressures)
    cfg["flow"]["check"].extend(["P103", "P104", "P120", "P064"])
    (tmp/"monitoring.json").write_text(json.dumps(cfg))
    with patch.object(monitoring, "HERE", tmp):
        files, _ = monitoring.export("I2", BASE, CUTS, ref, alt, districts)
    stem = "BaguaTown-"+token
    files[stem+".inp"] = trial
    files["task.md"] = TASK
    files["nodes.csv"] = table([["node", "dma", "demand_class", "service_point"]]+[
        [n, DMA.get(n, "WTP"), KIND.get(n, ""), int(n in USERS)] for n, *_ in BASE["[COORDINATES]"]])
    files["boundaries.csv"] = (I/"boundaries.csv").read_text()
    files["storage.csv"] = table([["elapsed", "T1_depth_m"]]+[[clock(t), ref[t]["N"]["T1"]] for t in TIMES])
    fields = "pipe corridor material laid_year dn_mm effective_mm".split()
    files["assets.csv"] = table([fields]+[[r[k] for k in fields] for r in rows((I.parent/"F/materials.csv").read_text())])
    files["inspection.csv"] = table([["pipe", "date", "record", "internal_surface"],
        ["P064", "2026-09-04", "TV-12", "局部薄层附着"], ["P104", "2026-09-09", "TV-16", "衬里连续"],
        ["P120", "2026-10-08", "TV-27", "轻微沉积"]]+(
        [["P103", "2026-11-18", "TV-31", "长段内衬剥落，表面粗糙；通径复测约148 mm"]] if case == "AB04-C" else []))
    files["devices.csv"] = files["devices.csv"].replace("EPANET3_synthetic,complete", "synthetic,unverified")
    mapping = json.loads(files.pop("BaguaTown-I2.scada-mapping.json"))
    fault = instrument(case)
    if fault == "AB05-H":
        mapping[NODE_MAP][FOOD] = "J1939924904"
    files[stem+".scada-mapping.json"] = json.dumps(mapping, indent=2, sort_keys=True)+"\n"
    for kind in ("pressure", "flow"):
        devices = rows(files[kind+"-devices.csv"])
        for dev in devices:
            if fault == "AB05-B" and dev["ID"] == TARGET:
                dev["CONV_MUL"] = "1.25"
            if fault == "AB05-C" and dev["ID"] == GAUGE:
                dev["安装高度"] = "3.5"
        files[kind+"-devices.csv"] = encode(devices)
        data = []
        for r in rows(files[kind+"-series.csv"]):
            stamp = datetime.fromisoformat(r["time"])
            t = (stamp-START).total_seconds()
            if fault in ("AB05-D", "AB05-E"):
                r["time"] = (stamp+timedelta(minutes=15 if fault == "AB05-D" else 60)).isoformat()
            if r["scadaID"] == TARGET:
                if fault == "AB05-A":
                    r["value"] = str(-float(r["value"]))
                if t in WINDOW and fault == "AB05-F":
                    continue
                if t in WINDOW and fault == "AB05-G":
                    r["value"] = data[-1]["value"]
            data.append(r)
        files[kind+"-series.csv"] = encode(data)
    permitted = build.PUBLIC | {stem+".inp", stem+".scada-mapping.json", "assets.csv", "inspection.csv"}
    if case == "AB10":
        files["worklog.md"] = ("校核前 P104 的 C 为 135，GV103 为 OPEN（TCV 初值 1），其余同现文件。"
                               "只用 P_J2032541091 在 [08:00,10:00) 的表压选参，交付的是调整后工程。"
                               "请独立核验其他时段及未参与选参的测点。\n")
        permitted.add("worklog.md")
    if case.startswith("AB11"):
        files["statement.csv"], _ = statement(case, files)
        permitted.add("statement.csv")
    require(set(files) == permitted and ";" not in trial, "Unexpected public content")
    for path, body in files.items():
        require(not any(s in path+body for s in (*TOPICS, "private/", "reference.inp", "../",
                                                 ".py", "I2-high", "answer.md")), path)
    return files


def statement(case, files):
    q = {(r["scadaID"][2:], datetime.fromisoformat(r["time"])): float(r["value"])
         for r in rows(files["flow-series.csv"])}
    def volume(pipe, start=0, end=96, absolute=False):
        rates = [q[pipe, START+timedelta(seconds=900*i)] for i in range(start, end)]
        return .9*sum(map(abs, rates) if absolute else rates)
    daily = volume("INLET")+volume("INLET2")
    l1 = volume("P074B")+volume("P015")-volume("P032")+volume("P035")+volume("P055")
    sw = volume("TRUNK", 32, 48)-volume("BAL", 32, 48)
    peak = volume("INLET", 32, 48)+volume("INLET2", 32, 48)
    require(abs(sw-volume("INLET2", 32, 48)) < .01, "SW junction")
    metrics = [
        ("两路合计入配水网", "00:00", "24:00", daily, daily+volume("TRUNK"), "INLET+INLET2+TRUNK"),
        ("L1净流入", "00:00", "24:00", l1, l1+volume("P032")-volume("P032", absolute=True),
         "P074B+P015-|P032|+P035+P055"),
        ("SW侧进入配水网", "08:00", "12:00", sw, volume("TRUNK", 32, 48), "TRUNK"),
        ("两路合计入配水网", "08:00", "12:00", peak, peak+volume("INLET", 48, 49)+volume("INLET2", 48, 49),
         "INLET+INLET2 (include 12:00)")]
    public = [["item", "start", "end_exclusive", "reported_m3"]]
    private = [public[0]+["correct_m3", "reported_minus_correct_m3", "reported_method"]]
    for i, (label, start, end, correct, wrong, method) in enumerate(metrics):
        bad = case == "AB11-"+chr(65+i)
        require(abs(correct-wrong) > 1, label)
        value = round(wrong if bad else correct, 6)
        public.append([label, start, end, value])
        private.append(public[-1]+[correct, value-correct, method if bad else "ok"])
    return table(public), table(private)


def audit(case, token, files, ref, trial):
    """Compute observable errors using the delivered clock, calibration and resolved host."""
    fault = instrument(case)
    shift = {"AB05-D": 900, "AB05-E": 3600}.get(fault, 0)
    binding = json.loads(files[f"BaguaTown-{token}.scada-mapping.json"])
    nodes = sections(files[f"BaguaTown-{token}.inp"])["[JUNCTIONS]"]
    ground = {n: float(z) for n, z, *_ in nodes}
    readings = defaultdict(dict)
    expected = []
    residuals = [["device", "time", "raw", "host", "observed_node_basis", "simulated", "sim_minus_obs",
                  "delta_m3", "running_matched_m3"]]
    meters = [["device", "window", "matched", "expected", "mean_signed", "min_signed", "max_signed",
               "max_abs", "worst_at", "MAE", "RMSE", "delta_m3"]]
    clean = [["device", "time", "reference_raw"]]
    edits = [["device", "field", "source_time", "reference", "delivered"]]
    for kind, key, mapkey in (("pressure", "N", NODE_MAP), ("flow", "L", LINK_MAP)):
        for r in rows(files[kind+"-series.csv"]):
            dev = r["scadaID"]
            t = int((datetime.fromisoformat(r["time"])-START).total_seconds())
            require(t not in readings[dev] and r["scadaType"] == kind, dev)
            readings[dev][t] = float(r["value"])
        for d in rows(files[kind+"-devices.csv"]):
            dev, n = d["ID"], d["MODEL"]
            src = binding[mapkey][n]
            mul, add, mount = float(d["CONV_MUL"]), float(d["CONV_ADD"]), float(d["安装高度"] or 0)
            # Translate measured head to the resolved node's datum. A wrong
            # binding cannot change the physical elevation of the instrument.
            offset = float(d["地面高程"])-ground[src] if key == "N" else 0.
            for field, old, new in (("host", n, src), ("multiplier", 1, mul), ("height_m", 0, mount)):
                if old != new:
                    edits.append([dev, field, "00:00-24:00", old, new])
            v, total = {}, 0.
            missing = set(WINDOW) if fault == "AB05-F" and dev == TARGET else set()
            require(set(readings[dev]) == {t+shift for t in STEPS if t not in missing}, dev)
            for s in STEPS:
                true = round(ref[s][key][n], 6)
                clean.append([dev, clock(s), true])
                t = s+shift
                if s in missing:
                    edits.append([dev, "raw", clock(s), true, "missing"])
                    continue
                raw = readings[dev][t]
                if raw != true:
                    require(dev == TARGET and ((fault == "AB05-A" and raw == -true) or
                            (fault == "AB05-G" and s in WINDOW and raw == round(ref[27900]["L"][n], 6))), dev)
                    edits.append([dev, "raw", clock(s), true, raw])
                if shift:
                    edits.append([dev, "time", clock(s), clock(s), clock(t)])
                calibrated = raw*mul+add
                expected.append([dev, t, raw, calibrated, mount, src])
                if t >= 86400:
                    continue
                measured = calibrated+mount+offset
                sim = trial[t][key][src]
                delta = v[t] = sim-measured
                if key == "N":
                    measured_head = calibrated+float(d["地面高程"])+mount
                    require(abs(delta-((sim+ground[src])-measured_head)) < 1e-9, dev)
                if fault == "AB05-H" and dev == "P_"+FOOD:
                    require(abs(offset+20.10) < 1e-9 and delta > 0, "Cross-elevation residual")
                total += .9*delta
                residuals.append([dev, clock(t), raw, src, measured, sim, delta,
                                  .9*delta if key == "L" else "", total if key == "L" else ""])
            for label, times in {**WINDOWS, "02-05": STEPS[8:20], "08-10": STEPS[32:40],
                                 "12-14": STEPS[48:56], "18-22": STEPS[72:88]}.items():
                hours = [t for t in times if t in v]
                vals = [v[t] for t in hours]
                if not hours:
                    meters.append([dev, label, 0, len(times)]+[""]*8)
                    continue
                worst = max(hours, key=lambda t: abs(v[t]))
                meters.append([dev, label, len(hours), len(times), mean(vals), min(vals), max(vals),
                               abs(v[worst]), clock(worst), mean(map(abs, vals)), sqrt(mean(x*x for x in vals)),
                               .9*sum(vals) if key == "L" else ""])
    require(len(readings) == (56 if case == "AB09" else 57), "Inventory")
    require(("P_NGV103" in readings) == (case != "AB09"), "Intermediate gauge")
    count = {"AB05-A": 96, "AB05-B": 1, "AB05-C": 1, "AB05-D": 57*96, "AB05-E": 57*96,
             "AB05-F": 8, "AB05-G": 8, "AB05-H": 1}.get(fault, 0)
    require(len(edits) == count+1, (case, "instrument edits", len(edits)-1))
    if case.startswith("AB05"):
        affected = {r[0] for r in meters[1:] if r[1] == "day" and (r[7] >= .01 or r[2] < 96)}
        require(affected == ({GAUGE} if fault.endswith("C") else {"P_"+FOOD} if fault.endswith("H")
                else set(readings) if shift else {TARGET}), affected)
    result = {"meters.csv": table(meters), "residuals.csv": table(residuals),
              "observations.csv": table(clean), "instrument.csv": table(edits)}
    if case.startswith("AB11"):
        published, result["ledger.csv"] = statement(case, files)
        require(published == files["statement.csv"], "Accounting mismatch")
    return result, table(expected)
