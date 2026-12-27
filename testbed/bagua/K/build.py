"""Regenerate the GIS testbed in a temporary directory; default: verify archive."""
import argparse
from collections import defaultdict
from math import cos, dist, hypot, radians
from pathlib import Path
from tempfile import TemporaryDirectory

from assets import (BAGUA, HERE, MAPPING, compile_reader, export, pumps, read_layers, reconstruct,
                    records, sections, write_layers)
from faults import exercises
from shapes import SCHEMA, check, lonlat


def controls():
    """Independent existing OSM pairs. Rounded projected coordinates are not survey marks."""
    worst = 0.
    pairs = {}
    for r in records(BAGUA/"common/streets.csv"):
        x, y = float(r["easting_m"]), float(r["northing_m"])
        lon, lat = lonlat(x, y)
        error = hypot((lon-float(r["lon"]))*cos(radians(lat)), lat-float(r["lat"]))*111320
        worst = max(worst, error)
        pairs["J"+r["node"]] = (x, y, r["lon"], r["lat"], error)
    check(worst < .01, f"OSM projection check {worst}")
    result = [["id", "easting_m", "northing_m", "osm_lon", "osm_lat", "approx_error_m"]]
    for key in ("J1939924901", "J7432437673", "J2032644252", "J2032541091", "J7771908337"):
        result.append([key, *pairs[key]])
    return result


def check_geometry(layers, data, crs):
    check(layers.keys() == data.keys(), "Layer inventory")
    worst = 0.
    for k, items in layers.items():
        layer = data[k]
        check(layer["epsg"] == crs and len(items) == len(layer["rows"]), k)
        for original, raw in zip(items, layer["rows"]):
            a = raw["attributes"]
            check(a.keys() == SCHEMA[k].keys() and not raw["problems"], original["ID"])
            for field, spec in SCHEMA[k].items():
                left, right = original[field], a[field]
                if left and isinstance(spec, tuple):
                    check(float(left) == float(right), (k, field, left, right))
                else:
                    check(left == right, (k, field, left, right))
            check(len(original["path"]) == len(raw["path"]), a["ID"])
            worst = max(worst, max(dist(x, y) for x, y in zip(original["path"], raw["path"])))
    check(worst < .001, f"Projection deviation {worst} m")
    return worst


def canonical(text):
    """Compare all hydraulic inputs, retaining vertex order within each link."""
    def value(x):
        try:
            return float(x)
        except ValueError:
            return x
    rows = sections(text)
    del rows["[TITLE]"]
    vertices = defaultdict(list)
    for k, x, y in rows.pop("[VERTICES]"):
        vertices[k].append((float(x), float(y)))
    rows["[COORDINATES]"].sort()
    result = {k: [[value(x) for x in r] for r in group] for k, group in rows.items()}
    result["[VERTICES]"] = dict(vertices)
    return result


def run(tmp, text):
    a, b = [pumps.run(tmp, text, exe) for exe in ("ep22", "ep30")]
    pumps.compare(a, b, text)
    return a, b


def delta(a, b, code):
    check(list(a) == list(b) and len(a) == 97 and list(a)[-1] == 86400, "Actual times")
    return max(abs(a[t][code][k]-b[t][code][k]) for t in a for k in a[t][code])


def verify(tmp, original, rebuilt, baseline):
    inputs, readback = canonical(original), canonical(rebuilt)
    check(inputs == readback, [key for key in inputs if inputs[key] != readback.get(key)])
    traces = run(tmp, rebuilt)
    for before, after in zip(baseline, traces):
        check(before == after, "Same-engine GIS round trip changed hydraulic states")
    a, b = traces
    rates = [sum(b[t]["L"][k] for k in (pumps.PUMPS if "[PUMPS]" in inputs else ("INLET", "INLET2")))
             for t in list(b)[:-1]]
    pumped = sum(rates)*.9
    check(5900 < pumped < 6100 or 14900 < pumped < 15100, "Day volume")
    return [len(b), pumped, delta(a, b, "N"), delta(a, b, "L"), "identical", "identical"]


def build(tmp, out):
    compile_reader(tmp)
    pumps.compile_tools(tmp)
    summary = [["case", "crs", "nodes", "links", "bends", "max_xy_m", "times", "ep30_supplied_m3",
                "max_engines_m", "max_engines_Lps", "ep22_vs_source", "ep30_vs_source"]]
    anchors = controls()
    for stage in ("K1", "K2"):
        for suffix in ("low-6000", "high-15000"):
            source = (BAGUA/f"A2/BaguaTown-A2-{suffix}.inp" if stage == "K1"
                      else BAGUA/f"I/I2-{suffix}/BaguaTown-I2-{suffix}.inp")
            original = source.read_text()
            layers, runtime = export(original)
            baseline = run(tmp, original)
            name = stage+"-"+suffix
            folder = out/"reference"/name
            folder.mkdir(parents=True)
            params = folder/"runtime.inc"
            params.write_text(runtime, encoding="ascii")
            inp = None
            for crs in (32644, 4326):
                path = folder/str(crs)
                write_layers(path, layers, crs)
                decoded = read_layers(tmp, path)
                error = check_geometry(layers, decoded, crs)
                rebuilt = reconstruct(decoded, params.read_text(encoding="ascii"))
                check(inp is None or inp == rebuilt, f"{name}: CRS changed INP")
                inp = rebuilt
                print(name, crs)
                rows = sections(inp)
                counts = [len(rows["[COORDINATES]"]), sum(len(rows.get(k, [])) for k in
                          ("[PIPES]", "[PUMPS]", "[VALVES]")), len(rows["[VERTICES]"])]
                summary.append([name, crs, *counts, error, *verify(tmp, original, inp, baseline)])
                if name == "K1-high-15000" and crs == 32644:
                    coords = {r["ID"]: r["path"][0] for r in layers["junction"]}
                    for key, x, y, *_ in anchors[1:]:
                        check(coords[key] == (x, y), key)
                    answers, report = exercises(tmp, out, layers, decoded, runtime)
            (folder/f"BaguaTown-{name}.inp").write_text(inp, encoding="ascii")
    mapping = [["layer", "target", "column"]]+[[k, field, col] for k, v in MAPPING.items() for field, col in v.items()]
    for file, contents in (("mapping.csv", mapping), ("summary.csv", summary), ("anchors.csv", anchors),
                           ("answers/defects.csv", answers), ("answers/retest.csv", report)):
        (out/file).parent.mkdir(parents=True, exist_ok=True)
        (out/file).write_text(pumps.table(contents), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Add missing files after validation; never overwrite")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        out = tmp/"archive"
        build(tmp, out)
        files = {f.relative_to(out): f for f in out.rglob("*") if f.is_file()}
        for path, file in files.items():
            if not args.write or (HERE/path).exists():
                check((HERE/path).read_bytes() == file.read_bytes(), f"Archive mismatch: {path}")
        check(not (HERE/"exercise/D08/pipe.prj").exists(), "D08 requires missing PRJ")
        if args.write:
            for path, file in files.items():
                dest = HERE/path
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with dest.open("xb") as f:
                        f.write(file.read_bytes())
    print("PASS:", len(files), "artifacts")


if __name__ == "__main__":
    main()
