"""Rebuild from SHP, test billing guardrails, compare raw events and both engines."""
from pathlib import Path
import json
import sqlite3
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from allocate import HERE, CASES, aggregate, generate, inputs, litres, require, rows, unique

L = HERE.parent
sys.path.insert(0, str(L))
import project as lab

EQUIPMENT = L/"dev-handoff-20261217/retest-20261217/update/equipment-saved.enp"


def small_cases():
    sample = rows((L.parent/"H/revenue/sample.csv").read_bytes())
    expected = {"J1939924903": 39039}
    require(len(sample) == 147 and aggregate(sample)[0] == expected, "147 rows")
    print("sample: 147 meters, 146 billed, 39039 L including zero-volume accounts")
    # Each mutation is independent. No production CSV is modified.
    for name, change in [
        ("duplicate", lambda a: a.append(a[1])),
        ("missing master", lambda a: a.pop(0)),
        ("unbalanced", lambda a: a[0].update(实用吨数="39.040")),
        ("no node", lambda a: a[1].update(关联节点="")),
        ("negative", lambda a: a[1].update(实用吨数="-0.116")),
        ("mixed period", lambda a: a[1].update(抄表时间="2026-12-16 00:00:00")),
        ("wrong profile", lambda a: a[1].update(用水性质="SHOP")),
        ("unknown role", lambda a: a[1].update(计量角色="")),
        ("self parent", lambda a: a[1].update(母表编号=a[1]["用水编号"])),
    ]:
        test = [r.copy() for r in sample]
        change(test)
        try:
            aggregate(test)
        except ValueError as exc:
            print("blocked", name, str(exc))
        else:
            raise ValueError("missed "+name)


def check_enp(path, case, assigned):
    bills, _, _ = inputs(case)
    amounts, _, profiles, _ = aggregate(bills)
    pending = unique(bills, "用水编号")
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    try:
        require(db.execute("pragma integrity_check").fetchone() == ("ok",), "SQLite")
        for key, node, serial, props in db.execute("select meter_id,node_id,serial_no,properties from meters"):
            row = pending.pop(key)
            ext = json.loads(props)["ext"]
            require((node, serial, ext.get("parentAssessmentMeterId",""), ext["useCategory"],
                     ext["readDate"], litres(str(ext["dailyUsageRemote"]))) ==
                    (row["关联节点"],row["水表钢号"],row["母表编号"],row["用水性质"],
                     row["抄表时间"],litres(row["实用吨数"])), key)
        require(not pending, "missing meters")
        junctions = {k:(q,p) for k,q,p in db.execute("select id,base_demand,demand_pattern from nodes")}
        for k,v in amounts.items():
            q,profile = junctions[k]
            expected = v/86400 if assigned else 0
            require(profile == profiles[k] and abs(q-expected)<1e-8, k)
        require(len(junctions)==112, "node count")
        reference = lab.sections((L/"answers"/case/"network.inp").read_text())
        for k, _, q, *pattern in reference["[JUNCTIONS]"]:
            if k not in amounts:
                value, profile = junctions[k]
                require(abs(value-float(q))<1e-8 and (profile or "")=="".join(pattern), k)
        other = [q for q,p in junctions.values() if p=="OTHER"]
        require(len(other)==8 and abs(sum(other)*86.4-CASES[case][1])<1e-6, "OTHER")
        print(path.name, "24159 meters matched, 91 nodes", "assigned" if assigned else "zero before allocation",
              "OTHER m3", CASES[case][1])
    finally:
        db.close()


def check_export(path, case):
    require(case in CASES, "unknown case")
    text = path.read_text(encoding="utf-8-sig")
    with TemporaryDirectory() as d:
        tmp = Path(d)
        lab.pumps.compile_tools(tmp)
        baseline = lab.gis.run(tmp, (L/"answers"/case/"network.inp").read_text())
        for engine, ref, trace in zip(("2.2","3.0"), baseline, lab.gis.run(tmp,text)):
            for key in ("N","L"):
                require(all(ref[t][key].keys()==trace[t][key].keys() for t in ref), key)
                error = lab.gis.delta(ref,trace,key)
                print(case,engine,key,"97 states, max error",error)
                require(error<0.01, "export mismatch")
    print("PASS export hydraulics")


def check_case(tmp, out, case):
    raw = tmp/case
    with ZipFile(L/(case+".zip")) as z:
        z.extractall(raw)
    layers = lab.assets.read_layers(tmp,raw/"gis")
    before = lab.assets.reconstruct(layers,(raw/"runtime.inc").read_text()).replace("BaguaTown K GIS","BaguaTown L")
    before_rows = lab.sections(before)["[JUNCTIONS]"]
    require(sum(bool(p) and p!=["OTHER"] and float(q)==0 for _,_,q,*p in before_rows)==91,
            "expected 91 unassigned nodes")
    after = generate(case,before,out)
    # Only now consult the event-based reconstruction and the independent I2 baseline.
    replay, table = lab.reconstruct(tmp,raw)
    expected = rows((out/case/"expected.csv").read_bytes())
    require(after == replay and expected == rows(lab.pumps.table(table).encode()), "raw reading replay")
    require(after == (L/"answers"/case/"network.inp").read_text() and
            expected == rows((L/"answers"/case/"allocation.csv").read_bytes()), "existing references")
    ref = "I2-"+case[2:]
    text = (L.parent/"I"/ref/("BaguaTown-"+ref+".inp")).read_text()
    traces = lab.gis.run(tmp,text)
    result = lab.gis.verify(tmp,text,after,traces)
    for trace in traces:
        require(sum(r[3] for r in lab.compare(raw,trace)[1:])==2952, "SCADA")
    require(result[0]==97 and max(result[2:4])<.01, "engine comparison")
    print(case,"91/91 billing = reading replay, 2952 observations per engine, I2 comparison",result)


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--export":
        check_export(Path(sys.argv[3]),sys.argv[2])
    elif len(sys.argv)==4 and sys.argv[1]=="--enp":
        check_enp(Path(sys.argv[3]),sys.argv[2],True)
        print("PASS meter and node fields only; rerun hydraulics separately")
    else:
        require(len(sys.argv)==2,"provide a new output directory")
        root = Path(sys.argv[1])
        root.mkdir()
        small_cases()
        check_enp(EQUIPMENT,"L-high-15000",False)
        with TemporaryDirectory() as d:
            tmp = Path(d)
            lab.assets.compile_reader(tmp)
            lab.pumps.compile_tools(tmp)
            for case in CASES:
                check_case(tmp,root,case)
        print("PASS")
