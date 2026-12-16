"""Verify I1 and I2; by default regenerate in temporary storage and compare only."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from hydraulics import CLOSED, HERE, TIMES, layout, partition, periodic, require, run, verify
from bagua_a2 import VOLUMES
from bagua_pumps import CASES, compare, compile_tools, table
from monitoring import check_mac, export


def build(tmp):
    files, names = {}, []
    summary = [["case", "engine", "pumped_m3", "fixed_m3", "leak_m3", "start_depth_m", "storage_change_m3",
                "swing_m3", "min_m", "max_m", "peak_mps", "estimated_kWh", "max_node_error_Lps",
                "city_error_m3", "max_delta_m", "max_delta_Lps"]]
    station = [["case", "time", "pumped_Lps", "fixed_Lps", "leak_Lps", "INLET_Lps", "INLET2_Lps",
                "BAL_Lps", "depth_m", "estimated_kW"]]
    pumps = [["case", "time", "pump", "on", "speed_ratio", "flow_m3h", "head_m", "pump_eff_pct",
              "water_kW", "shaft_kW", "electric_kW"]]
    zones = [["case", "time", "dma", "net_Lps", "fixed_Lps", "leak_Lps", "residual_Lps"]]
    members = [["node", "pressure_zone", "dma", "present_in"]]
    common = {}
    for stage in ("I1", "I2"):
        for label, volume, *_ in CASES:
            suffix = f"{label}-{volume}"
            name = f"{stage}-{suffix}"
            names.append(name)
            rows = layout(stage, suffix)
            dma, cuts = partition(rows)
            for n, group in sorted(dma.items()):
                if n not in common:
                    members.append([n, "high" if group.startswith("H") else "low", group,
                                    "both" if stage == "I1" else "I2"])
                require(common.setdefault(n, group) == group, f"Changed DMA {n}")
            text, b = periodic(tmp, rows, name)
            a = run(tmp, text, "ep22")
            print(name)
            compare(a, b, text)
            deltas = [max(abs(a[t][k][v]-b[t][k][v]) for t in TIMES for v in a[t][k]) for k in ("N", "L")]
            expected = volume-(VOLUMES[label]["OTHER"]/2 if stage == "I2" else 0)
            ref, *_ = verify(name, text, a, "ep22", expected, dma, cuts)
            stats, history, units, districts = verify(name, text, b, "ep30", expected, dma, cuts)
            require(abs(ref[11]-stats[11]) < .05, f"Power mismatch {name}")
            summary.extend([ref+deltas, stats+deltas])
            station.extend(history)
            pumps.extend(units)
            zones.extend(districts)
            samples, meters = export(name, rows, cuts, b, a, districts)
            files[f"{name}/BaguaTown-{name}.inp"] = text
            files.update({f"{name}/{path}": data for path, data in samples.items()})
            inventory = [["link", "from_dma", "to_dma", "state", "flow_device"]]
            for k, (left, right) in cuts.items():
                state = "closed" if k in CLOSED else "regulating" if k.startswith("PRV") else "open"
                inventory.append([k, left, right, state, "Q_"+meters[k] if k in meters else ""])
            require(files.setdefault("boundaries.csv", table(inventory)) == table(inventory), "Distinct DMA cuts")
    files.update({"summary.csv": table(summary), "station.csv": table(station), "pumps.csv": table(pumps),
                  "districts.csv": table(zones), "nodes.csv": table(members)})
    return names, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Only add missing verified artifacts")
    args = parser.parse_args()
    with TemporaryDirectory() as d:
        tmp = Path(d)
        compile_tools(tmp)
        names, files = build(tmp)
        for path, data in files.items():
            dest = HERE/path
            if dest.exists() or not args.write:
                require(dest.read_bytes() == data.encode(), f"Archive mismatch: {path}")
            if args.write:
                (tmp/path).parent.mkdir(parents=True, exist_ok=True)
                (tmp/path).write_text(data, encoding="utf-8")
        check_mac([(tmp if args.write else HERE)/name for name in names])
        if args.write:
            for path, data in files.items():
                dest = HERE/path
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with dest.open("x", encoding="utf-8") as f:
                        f.write(data)
    print("PASS:", len(files), "artifacts")


if __name__ == "__main__":
    main()
