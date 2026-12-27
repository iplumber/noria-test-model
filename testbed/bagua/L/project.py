"""Assemble and independently reconstruct the L field-to-model exercise."""
import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE/k) for k in ("K", "H", "I")]
import assets
import build as gis
import ledger
import monitoring
import shapes
from assets import pumps, records, sections
from hydraulics import partition
from ledger import index
from shapes import check

LOADS = ("low-6000", "high-15000")
START = datetime.fromisoformat(ledger.START)


def csv(path, rows):
    path.write_text(pumps.table(rows))


def points(path, name, data):
    """Supplemental layers are not hydraulic junctions."""
    features = [r["path"] for r in data]
    shp, shx = shapes.geometry(features)
    shapes.check_index(shp, shx, len(data))
    schema = {key: max(len(r[key].encode()) for r in data) for key in data[0] if key != "path"}
    dbf = shapes.dbf(schema, data)
    for ext, body in dict(shp=shp, shx=shx, dbf=dbf, prj=shapes.PRJ[32644].encode(), cpg=b"UTF-8\n").items():
        (path/f"{name}.{ext}").write_bytes(body)


def assemble(folder, suffix):
    load = suffix.split("-")[0]
    k = BASE/f"K/reference/K2-{suffix}"
    i = BASE/f"I/I2-{suffix}"
    h = BASE/"H"
    files = {"runtime.inc": k/"runtime.inc", "mapping.csv": BASE/"K/mapping.csv",
             "boundaries.csv": BASE/"I/boundaries.csv", "nodes.csv": BASE/"I/nodes.csv",
             "isolators.csv": BASE/"E/assets.csv", "readings.csv": h/f"readings-{load}.csv",
             "network.scada-mapping.json": i/f"BaguaTown-I2-{suffix}.scada-mapping.json"}
    for name in ("points", "meters", "specs"):
        files[name+".csv"] = h/(name+".csv")
    for name in ("devices", "pressure-devices", "flow-devices", "pressure-series", "flow-series"):
        files[name+".csv"] = i/(name+".csv")
    for name, source in files.items():
        (folder/name).write_bytes(source.read_bytes())
    for src in (k/"32644").rglob("*"):
        if src.is_file() and src.suffix in (".dbf", ".shp", ".shx", ".prj", ".cpg"):
            dest = folder/"gis"/src.relative_to(k/"32644")
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(src.read_bytes())
    # Remove all user demand from the supplied junction layer. Preserve non-billed loads.
    layers, _ = assets.export((k/f"BaguaTown-K2-{suffix}.inp").read_text())
    for item in layers["junction"]:
        if item["PATTERN"] != "OTHER":
            item["DEMAND"] = "0"
    assets.write_layers(folder/"gis", {"junction": layers["junction"]}, 32644)
    dma = {r["node"]: r["dma"] for r in records(folder/"nodes.csv")}
    billing = index(records(h/"revenue/H1-high.csv"), "表位")
    users = index(records(folder/"points.csv"), "point")
    check(users.keys() == billing.keys(), "Point IDs")
    devices = {r["point"]: r["meter"] for r in records(folder/"meters.csv") if r["from_time"] == ledger.START}
    daily, _, _, _ = ledger.replay(users, index(records(folder/"meters.csv"), "meter"), records(folder/"readings.csv"))
    service = []
    for key, row in billing.items():
        r = users[key]
        check(row["水表钢号"] == devices[key] and row["用水编号"] == (r["account"] or key)
              and row["母表编号"] == r["parent_point"] and row["关联节点"] == r["node"], key)
        if load == "high":
            check(round(float(row["实用吨数"])*1000) == daily[0][key], key)
        row["实用吨数"] = f"{daily[0][key]/1000:.3f}"
        service.append(dict(ID=key, ACCOUNT=row["用水编号"], METER=devices[key], ROLE=r["role"],
                            NODE=r["node"], DMA=dma[r["node"]], path=[(float(row["x"]), float(row["y"]))]))
    csv(folder/"revenue.csv", [list(next(iter(billing.values())))]+[list(r.values()) for r in billing.values()])
    extra = folder/"overlays"
    extra.mkdir()
    points(extra, "services", service)
    points(extra, "instruments", [dict(ID=r["ID"], HOST=r["MODEL"], KIND=kind,
          path=[(float(r["X"]), float(r["Y"]))]) for kind in ("pressure", "flow")
          for r in records(folder/f"{kind}-devices.csv")])
    iso = index(records(folder/"isolators.csv"), "id")
    points(extra, "equipment", [dict(ID=r["ID"], NODE1=r["NODE1"], NODE2=r["NODE2"],
           KIND=iso[r["ID"]]["type"] if r["ID"] in iso else r.get("TYPE", "pump"),
           path=[monitoring.midpoint(r["path"])]) for key in ("pump", "valve") for r in layers[key]])
    (folder/"START.md").write_bytes((HERE/"START.md").read_bytes())


def check_overlays(tmp, folder, layers, billing, dma):
    paths = sorted((folder/"overlays").glob("*.shp"))
    raw = json.loads(subprocess.check_output([tmp/"readgis", *paths]))
    def layer(name, count):
        group = raw[name]
        check(group["epsg"] == 32644 and len(group["rows"]) == count, name)
        for row in group["rows"]:
            check(not row["problems"], name)
            yield row["attributes"], row["path"][0]
    xy = {r["attributes"]["ID"]: r["path"][0] for r in layers["junction"]["rows"]}
    for r, pos in layer("services", 24159):
        b = billing[r["ID"]]
        check([r[k] for k in ("METER", "ACCOUNT", "ROLE", "NODE")] ==
              [b[k] for k in ("水表钢号", "用水编号", "计量角色", "关联节点")], r)
        check(r["DMA"] == dma[r["NODE"]] and pos == [float(b["x"]), float(b["y"])] and
              max(abs(x-y) for x, y in zip(pos, xy[r["NODE"]])) <= 45.001, r)
    catalog = index(records(folder/"pressure-devices.csv")+records(folder/"flow-devices.csv"), "ID")
    for r, pos in layer("instruments", 33):
        b = catalog[r["ID"]]
        check(r["HOST"] == b["MODEL"] and pos == [float(b["X"]), float(b["Y"])], r)
    assets_by_id = {r["attributes"]["ID"]: r for k in ("pump", "valve") for r in layers[k]["rows"]}
    for r, pos in layer("equipment", 8):
        original = assets_by_id[r["ID"]]
        check(all(r[k] == original["attributes"][k] for k in ("NODE1", "NODE2"))
              and tuple(pos) == monitoring.midpoint(original["path"]), r)


def reconstruct(tmp, folder):
    """Use the delivered raw archive only, without reading source or answer INPs."""
    layers = assets.read_layers(tmp, folder/"gis")
    check(layers.keys() == shapes.SCHEMA.keys() and all(r["epsg"] == 32644 for r in layers.values()), "GIS")
    junctions = {r["attributes"]["ID"]: r["attributes"] for r in layers["junction"]["rows"]}
    users = index(records(folder/"points.csv"), "point")
    meters = index(records(folder/"meters.csv"), "meter")
    zones = index(records(folder/"nodes.csv"), "node")
    dma = {n: r["dma"] for n, r in zones.items()}
    ledger.validate_points(users, {n: r["PATTERN"] for n, r in junctions.items()},
                           {n: r["pressure_zone"] for n, r in zones.items()})
    daily, totals, _, _ = ledger.replay(users, meters, records(folder/"readings.csv"))
    billing = index(records(folder/"revenue.csv"), "表位")
    check(users.keys() == billing.keys() and len(totals[0]) == 91, "Coverage")
    check_overlays(tmp, folder, layers, billing, dma)
    counts = Counter()
    for key, r in billing.items():
        m, p = meters[r["水表钢号"]], users[key]
        check(m["point"] == key and m["from_time"] == ledger.START and p["node"] == r["关联节点"]
              and r["计量角色"] == p["role"] and r["母表编号"] == p["parent_point"]
              and round(float(r["实用吨数"])*1000) == daily[0][key], key)
        if p["role"] != "MASTER":
            counts[p["node"]] += 1
    allocation = [["node", "dma", "profile", "accounts", "litres", "demand_Lps"]]
    for n, r in junctions.items():
        if r["PATTERN"] == "OTHER":
            check(n not in totals[0], n)
            continue
        check(float(r["DEMAND"]) == 0 and bool(r["PATTERN"]) == (n in totals[0]), n)
        if n in totals[0]:
            litres = totals[0][n]
            r["DEMAND"] = f"{litres/86400:.12f}"
            allocation.append([n, dma[n], r["PATTERN"], counts[n], litres, r["DEMAND"]])
    text = assets.reconstruct(layers, (folder/"runtime.inc").read_text()).replace("BaguaTown K GIS", "BaguaTown L")
    assigned, cuts = partition(sections(text))
    check(all(dma[n] == d for n, d in assigned.items()), "DMA assignment")
    check(cuts == {r["link"]: (r["from_dma"], r["to_dma"]) for r in records(folder/"boundaries.csv")}, "DMA cuts")
    return text, allocation


def compare(folder, trace):
    catalog = index(records(folder/"devices.csv"), "device")
    mapping = json.loads((folder/"network.scada-mapping.json").read_text())
    result = [["device", "host", "role", "samples", "max_abs", "unit"]]
    for kind, key, field in (("flow", "L", "epanetLinkIdByFlowModelId"), ("pressure", "N", "epanetNodeIdByPressureModelId")):
        devices = index(records(folder/f"{kind}-devices.csv"), "ID")
        samples = {d: {} for d in devices}
        for r in records(folder/f"{kind}-series.csv"):
            d = r["scadaID"]
            t = (datetime.fromisoformat(r["time"])-START).total_seconds()
            check(t not in samples[d] and r["scadaType"] == kind, d)
            samples[d][t] = float(r["value"])
        for d, obs in samples.items():
            info = catalog.pop(d)
            host = mapping[field][devices[d]["MODEL"]]
            check(host == info["host"] and set(obs) == set(range(0, 86400, int(info["period_s"]))), d)
            err = max(abs(trace[t][key][host]-v) for t, v in obs.items())
            check(err < .01, d)
            result.append([d, host, info["role"], len(obs), err, info["unit"]])
    check(not catalog, "Missing device")
    return result


def build(tmp):
    assets.compile_reader(tmp)
    pumps.compile_tools(tmp)
    out = tmp/"output"
    out.mkdir()
    summary = [["case", "net_user_m3", "supplied_m3", "max_engine_m", "max_engine_Lps", "samples", "sha256"]]
    for suffix in LOADS:
        name = "L-"+suffix
        src, test, ref = tmp/name, tmp/"test"/name, out/"answers"/name
        src.mkdir()
        ref.mkdir(parents=True)
        assemble(src, suffix)
        archive = out/(name+".zip")
        with ZipFile(archive, "w") as z:
            for p in sorted(src.rglob("*")):
                if p.is_file():
                    z.writestr(ZipInfo(p.relative_to(src).as_posix()), p.read_bytes(), compress_type=ZIP_DEFLATED)
        with ZipFile(archive) as z:
            check(z.testzip() is None and not any(n.endswith((".inp", ".enp")) for n in z.namelist()), name)
            z.extractall(test)
        text, allocation = reconstruct(tmp, test)
        original = (BASE/f"I/I2-{suffix}/BaguaTown-I2-{suffix}.inp").read_text()
        baseline = gis.run(tmp, original)
        result = gis.verify(tmp, original, text, baseline)
        comparisons = compare(test, baseline[1])
        compare(test, baseline[0])
        csv(ref/"allocation.csv", allocation)
        csv(ref/"comparison.csv", comparisons)
        (ref/"network.inp").write_text(text)
        summary.append([name, sum(r[4] for r in allocation[1:])/1000, *result[1:4],
                        sum(r[3] for r in comparisons[1:]), hashlib.sha256(archive.read_bytes()).hexdigest()])
        print(name, "PASS", flush=True)
    csv(out/"summary.csv", summary)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as root:
        out = build(Path(root))
        files = {HERE/p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
        for p, body in files.items():
            if p.exists() or not args.write:
                check(p.read_bytes() == body, str(p))
        for p, body in files.items():
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open("xb") as stream:
                    stream.write(body)
        print("PASS", len(files), "artifacts")
