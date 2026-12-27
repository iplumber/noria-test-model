"""K-T01: reproduce the current tank-diameter conversion outside the UI."""
import csv
import io
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from assets import MAC, compile_reader, read_layers
from shapes import check

APP = MAC/"EPANET3App"
SRC = APP/"EPANET3App"
CASE = HERE.parent/"reference/K2-high-15000"


def run(tmp):
    code = (SRC/"AppState+NetworkSHPImport.swift").read_text()
    # A change in the actual dispatch path invalidates this historical reproduction.
    check("let diameter = NetworkSHPImportRules.diameterInProject(" in code.split("private func importPoints(")[1]
          .split("private func importPipes(")[0] and "value: diameterSourceValue, source: diameterSource" in code
          and "param: .tankdiam, value: diameter)" in code, "Recheck tank conversion path")
    compile_reader(tmp)
    layers = read_layers(tmp, CASE/"32644")

    def diam(layer, key):
        row, = [r["attributes"] for r in layers[layer]["rows"] if r["attributes"]["ID"] == key]
        return row["DIAM"]

    main = tmp/"main.swift"
    main.write_text('''import Foundation
typealias Rules = NetworkSHPImportRules
let t = Rules.parseDiameterText(CommandLine.arguments[1])!
let p = Rules.parseDiameterText(CommandLine.arguments[2])!
print(Rules.diameterInProject(value: t, source: "米", projectFeet: false),
      t, Rules.diameterInProject(value: p, source: "毫米", projectFeet: false))
''')
    subprocess.run(["xcrun", "swiftc", tmp/"Types.swift", SRC/"NetworkSHPImportRules.swift",
                    SRC/"DistrictCRSTransform.swift", main, "-o", tmp/"convert"], check=True)
    args = subprocess.check_output([tmp/"convert", diam("tank", "T1"), diam("pipe", "P001")], text=True).split()
    subprocess.run(["clang", HERE/"diameter.c", "-I", APP/"EPANET3/include",
                    APP/".build/debug/libEPANET3.a", "-lc++", "-o", tmp/"probe"], check=True)
    return subprocess.check_output([tmp/"probe", CASE/"BaguaTown-K2-high-15000.inp", *args], cwd=tmp, text=True)


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        result = run(Path(d))
    print(result, end="")
    rows = list(csv.DictReader(io.StringIO(result)))
    ratio = float(rows[0]["readback"])/float(rows[0]["original"])
    if abs(ratio-1000) < 1e-6:
        print("K-T01 REPRODUCED: diameter x1000. Not a passing import.")
        if "--archive" in sys.argv:
            with (HERE/"K-T01.csv").open("x", encoding="utf-8") as f:
                f.write(result)
    else:
        print("Different result; recheck batch call site before drawing conclusions.")
