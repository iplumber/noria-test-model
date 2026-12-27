"""Isolated defects and a combined exercise. Never solve the dirty geometry."""
from collections import defaultdict
from copy import deepcopy
from math import dist

from assets import read_layers, reconstruct, write_layers
from shapes import PRJ, check

# Case, layer, original ID, field, injected value, diagnosis, expected desktop behavior.
CASES = {
    "D01": ("junction", "J2032644252", "DEMAND", "", "blank_demand", "空需水可能按零写入，酒店日量少 300 m³"),
    "D02": ("junction", "J7432437673", "ELEV", "", "blank_elevation", "保留缺失，不应视作海拔零米"),
    "D03": ("pipe", "P104", "DIAM", "0.15", "diameter_range", "同列混入米值，按毫米读取仍是合法数字"),
    "D04": ("pipe", "P002", "ID", "P001", "duplicate", "默认取消整批；若跳过所有重复，两条记录都跳过"),
    "D05": ("pipe", "P103", "NODE1", "J_NOT_FOUND", "missing_NODE1", "缺端点跳过该管，食品厂节点无源"),
    "D06": ("pipe", "P010", "path", "+6 m E", "far_NODE1", "起点东移 6 m，编号正确仍连通，应记录偏差"),
    "D07": ("pipe", "P076", "DIAM", "DN12O", "unparsed_diameter", "混入字母 O，跳过该管，酒店节点无源"),
    "D08": ("pipe", "*", "prj", "missing", "missing_crs", "缺少投影说明，默认不导入该层"),
    "D09": ("pipe", "*", "prj", "32644", "wrong_crs", "实际为经纬度，错误标成米；先查范围再换算"),
    "D10": ("pipe", "P037", "LENGTH", "2240", "length_discrepancy", "正管长优先，几何不变也会错十倍"),
}
MIX = ("D01", "D02", "D03", "D05", "D06", "D10")


def diagnose(decoded):
    """Apply independent engineering checks alongside the real Swift rule output."""
    issues, graph = [], defaultdict(set)
    nodes = {r["attributes"]["ID"] for r in decoded["junction"]["rows"]}
    sources = {r["attributes"]["ID"] for r in decoded["reservoir"]["rows"]}
    for kind, layer in decoded.items():
        if layer.get("epsg") is None:
            issues.append((kind, "*", "missing_crs"))
            continue
        if any(not (560000 < x < 580000 and 4780000 < y < 4790000)
               for row in layer["rows"] for x, y in row["path"]):
            issues.append((kind, "*", "wrong_crs"))
            continue
        for r in layer["rows"]:
            a, path = r["attributes"], r["path"]
            key = a["ID"]
            issues.extend((kind, key, flag) for flag in r["problems"])
            if kind == "junction":
                for field, flag in (("DEMAND", "blank_demand"), ("ELEV", "blank_elevation")):
                    if not a[field]:
                        issues.append((kind, key, flag))
            if kind == "pipe":
                if any(not flag.startswith("far_") for flag in r["problems"]):
                    continue
                if not 50 <= float(a["DIAM"]) <= 1000:
                    issues.append((kind, key, "diameter_range"))
                # Do not report the length symptom twice when one endpoint moved.
                length = sum(dist(p, q) for p, q in zip(path, path[1:]))
                if not r["problems"] and abs(float(a["LENGTH"])-length) > .5:
                    issues.append((kind, key, "length_discrepancy"))
                if a["STATUS"] != "CLOSED":
                    graph[a["NODE1"]].add(a["NODE2"])
                    graph[a["NODE2"]].add(a["NODE1"])
    if any(issue in ("duplicate", "missing_crs", "wrong_crs") for _, _, issue in issues):
        return sorted(issues), "not_evaluated"
    reachable, todo = set(), list(sources)
    while todo:
        n = todo.pop()
        reachable.add(n)
        todo.extend(graph[n]-reachable)
    return sorted(issues), "|".join(sorted(nodes-reachable))


def exercises(tmp, out, clean, reference, runtime):
    answer = [["case", "layer", "record", "field", "original", "injected", "diagnosis", "expected_behavior"]]
    report = [["case", "defects", "no_source_nodes", "swift_far_ends", "repair"]]
    check(diagnose(reference) == ([], ""), "Clean network must pass before injection")
    expected_inp = reconstruct(reference, runtime)
    for case in [*CASES, "D11"]:
        layers = deepcopy(clean)
        expected = []
        edits = []
        for code in MIX if case == "D11" else (case,):
            kind, ident, field, value, flag, behavior = CASES[code]
            if field == "prj":
                old = "4326" if case == "D09" else "32644"
                record = "*"
            else:
                index, = [i for i, r in enumerate(layers[kind]) if r["ID"] == ident]
                record = index+1
                row = layers[kind][index]
                old = row[field]
                if field == "path":
                    x, y = old[0]
                    row[field] = [(x+6, y), *old[1:]]
                    old = f"{x} {y}"
                else:
                    row[field] = value
                edits.append((kind, index, field))
            expected.append((kind, value if field == "ID" else ident, flag))
            answer.append([case, kind, record, field, old, value, flag, behavior])
        folder = out/"exercise"/case
        write_layers(folder, layers, 32644, case)
        raw = read_layers(tmp, folder)
        issues, stranded = diagnose(raw)
        check(issues == sorted(expected), f"{case}: {issues}")
        wanted = {"D05": "J2032541091", "D07": "J2032644252", "D11": "J2032541091",
                  "D04": "not_evaluated", "D08": "not_evaluated", "D09": "not_evaluated"}
        check(stranded == wanted.get(case, ""), f"{case} stranded: {stranded}")
        far = sum(flag.startswith("far_") for r in raw["pipe"]["rows"] for flag in r["problems"])
        # Restore only the damaged cells from the known baseline in temporary storage.
        # For D09 relabel the geographic layer, then run the real forward projection.
        fixed = tmp/("fixed-"+case)
        for kind, index, field in edits:
            layers[kind][index][field] = clean[kind][index][field]
        write_layers(fixed, layers, 32644, case)
        if case in ("D08", "D09"):
            (fixed/"pipe.prj").write_text(PRJ[4326 if case == "D09" else 32644])
        repaired = read_layers(tmp, fixed)
        check(diagnose(repaired) == ([], ""), f"{case}: failed to repair")
        check(reconstruct(repaired, runtime) == expected_inp, f"{case}: repaired INP differs")
        for k in reference:
            a, b = reference[k]["rows"], repaired[k]["rows"]
            check(len(a) == len(b), k)
            for x, y in zip(a, b):
                check(x["attributes"] == y["attributes"] and len(x["path"]) == len(y["path"])
                      and all(dist(p, q) < .001 for p, q in zip(x["path"], y["path"])), (case, k))
        report.append([case, len(issues), stranded, far, "PASS"])
    return answer, report
