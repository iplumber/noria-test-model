"""Convert A2/I2 assets to layers, then reconstruct from desktop-decoded data."""
import csv
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from shapes import PRJ, SCHEMA, check, encode

HERE = Path(__file__).resolve().parent
BAGUA = HERE.parent
MAC = HERE.parents[3]/"epanet3-macos-ios"
sys.path.insert(0, str(MAC/"scripts"))
from bagua_a2 import sections
import bagua_pumps as pumps

MAPPING = {
    "junction": {"编号": "ID", "高程": "ELEV", "基本需水量": "DEMAND"},
    "reservoir": {"编号": "ID", "水库水位": "HEAD"},
    "tank": {"编号": "ID", "底高程": "BOTTOM", "直径": "DIAM"},
    "pipe": {"编号": "ID", "上游节点": "NODE1", "下游节点": "NODE2", "管径": "DIAM",
             "粗糙系数": "ROUGH", "管长": "LENGTH"},
}
RUNTIME = ("[STATUS]", "[CONTROLS]", "[CURVES]", "[ENERGY]", "[PATTERNS]", "[OPTIONS]", "[TIMES]", "[REPORT]")


def compile_reader(tmp):
    src = MAC/"EPANET3App/EPANET3App"
    # Only dependencies of the reader: omit district persistence, point-device
    # editing and INP file I/O. Leave the actual reader and CRS rules intact.
    district = (src/"DistrictImportSHP.swift").read_text()
    devices = (src/"PointDeviceSHPImport.swift").read_text()
    options = (src/"InpOptionsParser.swift").read_text()
    start = options.index("    static func isUSCustomary(")
    types = (district[:district.index("enum DistrictImportSHP {")]
             + devices[:devices.index("    static func tolerance(")]+"}\n"
             + "struct InpOptionsParser {\n"+next(l for l in options.splitlines() if "let usFlowUnits:" in l)
             + "\n"+options[start:options.index("\n    }", start)]+"\n    }\n}\n")
    (tmp/"Types.swift").write_text(types)
    subprocess.run(["xcrun", "swiftc", "-suppress-warnings", src/"NetworkImportSHP.swift",
                    src/"NetworkSHPImportRules.swift", src/"DistrictCRSTransform.swift",
                    tmp/"Types.swift", HERE/"ReadGIS.swift", "-o", tmp/"readgis"], check=True)


def records(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fragment(rows, keys):
    return "".join(key+"\n"+"".join(" ".join(r)+"\n" for r in rows[key])+"\n"
                   for key in keys if rows.get(key))


def export(text):
    rows = sections(text)
    xy = {k: (float(x), float(y)) for k, x, y in rows["[COORDINATES]"]}
    bends = defaultdict(list)
    for k, x, y in rows["[VERTICES]"]:
        bends[k].append((float(x), float(y)))
    site = {r["node"]: r["site"] for r in records(BAGUA/"A2/demand.csv")}
    mats = {r["pipe"]: r for r in records(BAGUA/"F/materials.csv")} if "[TANKS]" in rows else {}
    emit = dict(rows.get("[EMITTERS]", []))
    layers = defaultdict(list)

    def add(layer, *values):
        check(len(values) == len(SCHEMA[layer]), layer)
        item = dict(zip(SCHEMA[layer], values))
        key = item["ID"]
        item["path"] = ([xy[item["NODE1"]], *bends[key], xy[item["NODE2"]]]
                        if "NODE1" in item else [xy[key]])
        layers[layer].append(item)

    for n, z, q, *p in rows["[JUNCTIONS]"]:
        add("junction", n, z, q, p[0] if p else "", site.get(n, ""), emit.get(n, ""))
    for r in rows["[RESERVOIRS]"]:
        add("reservoir", *r)
    for r in rows.get("[TANKS]", []):
        add("tank", *r)
    for r in rows["[PIPES]"]:
        mat = mats.get(r[0], {})
        if mat:
            check(float(mat["effective_mm"]) == float(r[4]) and float(mat["hw_c"]) == float(r[5]), r[0])
        add("pipe", *r, mat.get("dn_mm", ""), mat.get("material", ""), mat.get("laid_year", ""))
    for k, a, b, head, curve, pattern, speed in rows.get("[PUMPS]", []):
        check((head, pattern) == ("HEAD", "PATTERN"), k)
        add("pump", k, a, b, curve, speed)
    for r in rows.get("[VALVES]", []):
        add("valve", *r)
    return dict(layers), fragment(rows, RUNTIME)


def write_layers(folder, layers, crs, fault=""):
    for kind, features in layers.items():
        dest = folder/"links" if kind in ("pump", "valve") else folder
        dest.mkdir(exist_ok=True, parents=True)
        parts = encode(kind, features, crs, kind == "pipe" and fault == "D07")
        if kind == "pipe" and fault == "D08":
            del parts["prj"]
        if kind == "pipe" and fault == "D09":
            # A geographically plausible number pair is not a valid UTM coordinate here.
            parts = encode(kind, features, 4326)
            parts["prj"] = PRJ[32644].encode()
        for ext, data in parts.items():
            (dest/f"{kind}.{ext}").write_bytes(data)


def read_layers(tmp, folder):
    ordered = [folder/f"{k}.shp" for k in MAPPING]+[folder/"links"/f"{k}.shp" for k in ("pump", "valve")]
    decoded = json.loads(subprocess.check_output([tmp/"readgis", *(p for p in ordered if p.exists())]))
    for kind, layer in decoded.items():
        check(layer["picks"] == MAPPING.get(kind, {}), f"{kind}: {layer['picks']}")
    return {k: decoded[k] for k in SCHEMA if k in decoded}


def reconstruct(decoded, runtime):
    """No source INP argument. Decode assets, geometry and emitters from GIS only."""
    rows = defaultdict(list)
    for kind, layer in decoded.items():
        check(layer["epsg"] in (32644, 4326), kind)
        for item in layer["rows"]:
            a, path = item["attributes"], item["path"]
            k = a["ID"]
            check(not item["problems"], (kind, k, item["problems"]))
            if "NODE1" in a:
                rows["[VERTICES]"].extend([k, f"{x:.3f}", f"{y:.3f}"] for x, y in path[1:-1])
            else:
                x, y = path[0]
                rows["[COORDINATES]"].append([k, f"{x:.3f}", f"{y:.3f}"])
            if kind == "junction":
                r = [k, a["ELEV"], a["DEMAND"]]
                if a["PATTERN"]:
                    r.append(a["PATTERN"])
                if a["EMITTER"]:
                    rows["[EMITTERS]"].append([k, a["EMITTER"]])
            elif kind == "pump":
                r = [k, a["NODE1"], a["NODE2"], "HEAD", a["CURVE"], "PATTERN", a["PATTERN"]]
            else:
                r = [a[field] for field in SCHEMA[kind] if field not in ("DN_MM", "MATERIAL", "LAID_YEAR")]
            check(all(r), f"Incomplete record {k}")
            rows["["+kind.upper()+"S]"].append(r)
    params = sections(runtime)
    check(params.keys() <= set(RUNTIME), "Unexpected asset in runtime fragment")
    rows.update(params)
    keys = ["[JUNCTIONS]", "[RESERVOIRS]", "[TANKS]", "[PIPES]", "[PUMPS]", "[VALVES]",
            "[EMITTERS]", *RUNTIME, "[COORDINATES]", "[VERTICES]"]
    return ("[TITLE]\nBaguaTown K GIS reconstruction | EPSG:32644 | synthetic 24h\n"
            "; Streets (c) OpenStreetMap contributors, ODbL. Copernicus GLO-30 DSM.\n\n"
            + fragment(rows, keys)+"[END]\n")
