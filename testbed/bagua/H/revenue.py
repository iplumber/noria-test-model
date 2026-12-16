"""Generate high-load revenue snapshots and test the Mac CSV import core in isolation."""
import argparse
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from ledger import END, HOTEL, MID, ensure, index, parse, seed

HERE = Path(__file__).resolve().parent
APP = HERE.parents[3]/"epanet3-macos-ios/EPANET3App/EPANET3App"
sys.path.insert(0, str(APP.parents[1]/"scripts"))
from bagua_a2 import sections
from bagua_pumps import table

HEADER = ["用水编号", "x", "y", "关联节点", "水表类型", "口径", "水表钢号", "户名",
          "用水性质", "分区", "母表编号", "抄表时间", "实用吨数", "表位", "计量角色"]


def fixtures():
    points = index(parse((HERE/"points.csv").read_text()), "point")
    meters = index(parse((HERE/"meters.csv").read_text()), "meter")
    specs = index(parse((HERE/"specs.csv").read_text()), "spec")
    usage = index(parse((HERE/"answers/point-days.csv").read_text()), "point")
    rows = sections((HERE/"reference/BaguaTown-H1-high-15000.inp").read_text())
    coords = {k: (float(x), float(y)) for k, x, y in rows["[COORDINATES]"]}
    # Stable synthetic offsets in the project CRS, not 4549 or a surveyed address.
    locations = {}
    occupied = set()
    for key, r in points.items():
        east, north = coords[r["node"]]
        salt = 0
        while True:
            value = seed(f"{key}:{salt}")
            x = f"{east+(value % 9001-4500)/100:.2f}"
            y = f"{north+((value//9001) % 9001-4500)/100:.2f}"
            if (x, y) not in occupied:
                occupied.add((x, y))
                locations[key] = (x, y)
                break
            salt += 1
    snapshots = {}
    for day, cutoff in [("H1", MID), ("H2", END)]:
        devices = {m["point"]: (k, m["spec"]) for k, m in meters.items()
                   if m["from_time"] < cutoff <= m["to_time"]}
        ensure(devices.keys() == points.keys(), "Incomplete snapshot")
        data = []
        for key, r in points.items():
            meter, code = devices[key]
            spec = specs[code]
            model = spec["model_or_family"]
            title = "宁波水表"+("大口径超声" if model == "ultrasonic" else model)
            account = r["account"] or key
            label = "东北度假酒店" if r["node"] == HOTEL else "模拟"+account
            litres = int(usage[key][f"high_{day}_L"])
            data.append([account, *locations[key], r["node"], title, spec["dn_mm"], meter, label,
                         r["profile"], r["district"], r["parent_point"], cutoff[:10]+" 00:00:00",
                         f"{litres/1000:.3f}", key, r["role"]])
        snapshots[day] = data
    sample = [r for r in snapshots["H1"] if r[0] == "C0001" or r[10] == "C0001"]
    # Independent direct accounts: one OK, one missing y and one duplicate (oldest first).
    good, missing, duplicate = [r.copy() for r in snapshots["H1"] if r[-1] == "DIRECT"][:3]
    missing[2] = ""
    later = next(r for r in snapshots["H2"] if r[0] == duplicate[0])
    return {"H1-high.csv": table([HEADER, *snapshots["H1"]]),
            "H2-high.csv": table([HEADER, *snapshots["H2"]]),
            "sample.csv": table([HEADER, *sample]),
            "pending.csv": table([HEADER, good, missing, duplicate, later])}


def swift_check(folder):
    # Exclude only the trailing persistence extensions; run the original parser and merge logic.
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        sources = [HERE/"ImportCheck.swift", APP/"DistrictCRSTransform.swift", APP/"WaterMeterCSVImportModels.swift"]
        for name in ("ENPMeterRecord.swift", "WaterMeterCSVImportCore.swift"):
            body, marker, _ = (APP/name).read_text().partition("\nextension ENPDatabase {")
            ensure(marker, "Review new Mac source layout: "+name)
            (tmp/name).write_text(body)
            sources.append(tmp/name)
        exe = tmp/"import-check"
        subprocess.run(["xcrun", "swiftc", *sources, "-o", exe], check=True)
        subprocess.run([exe, folder], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Check with Swift, then add missing snapshots")
    args = parser.parse_args()
    dest = HERE/"revenue"
    files = fixtures()
    for name, text in files.items():
        path = dest/name
        if not args.write or path.exists():
            ensure(path.read_bytes() == text.encode(), "Changed snapshot: "+name)
    if args.write:
        with TemporaryDirectory() as folder:
            for name, text in files.items():
                (Path(folder)/name).write_text(text, encoding="utf-8")
            swift_check(folder)
        dest.mkdir(exist_ok=True)
        for name, text in files.items():
            if not (dest/name).exists():
                with (dest/name).open("x", encoding="utf-8") as out:
                    out.write(text)
    else:
        swift_check(dest)
