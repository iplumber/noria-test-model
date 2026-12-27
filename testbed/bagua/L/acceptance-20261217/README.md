# L 高档 K-T01 与 147 表专项复验｜2026-12-17

本机 arm64，产品仓库 main 376c178 含本地改动，使用 EPANET3App/.build/debug 开发库。通过 AppState 批导、保存、关闭数据库及新 AppState.loadENP 重开。窗口工具无法绑定指定 agent-ui-debug 应用，界面向导、地图和发布版待验。

[四份 ENP 与原始探针](evidence.zip) · [运行输出](results.txt) · [输入、库与证据指纹](SHA256SUMS)

## 结果

用 L-high-15000 副本，从零节点 LPS 或 GPM 工程写入 EPSG:32644 的节点、水库、水塔、管段四层。每次 112 节点、148 管，容差 0.5 m。水塔分别由米、毫米新增，中间改为 30 m，再用另一单位覆盖回 24 m。所有内存设值通过。未恢复泵阀、池水深范围、控制及用水分配，证据 ENP 仅供查验导入和持久化，勿用作求解基准。

| 工程 | T1 新增及最终覆盖 | 重开 T1 | 重开 P001 | 结论 |
|---|---:|---:|---:|---|
| LPS 两种顺序 | 24 m | 24 m | 146 mm | 通过 |
| GPM 两种顺序 | 78.74015748 ft | 78.7402 ft | 5.748 in | 精度检查失败，退出 2 |

K-T01 历史千倍放大在本批接口未复现。英制 P001 保存前为 5.748031496 in。T1 和 P001 绝对差分别为 0.00004252 ft、0.00003150 in，超过本探针预设的 0.00001 对应单位。独立查询 ENP 的 nodes.diameter 与 links.diameter 也得到舍入值。保留失败，产品允许精度待核。英制仅检查尺寸换算。初次探针只给引擎设置 GPM，遗漏界面流量单位，得到 24、146，已改由 InpOptionsParser 同步单位后重做四组。

营收 sample.csv 全部 147 行均存在于 L 高档 revenue.csv。手动指定母表编号，32644 坐标原样写入。两组 LPS 通过程序重开逐表核对。GPM 在尺寸断言处停止，另用 SQLite 只读检查全部四份文件，完整性均为 ok，表号集合、钢号、坐标、节点、母表和日量逐条相符。C0001 与 146 只分表各合计 39.039 m³，净量只计分表。向导仍有 4549 提示逻辑，32644 需确认。

另跑 H/revenue.py 与 L/project.py。两日各 24159 表、净量 13200 和 13260 m³、12 次换表，待处理样本 1 条入库候选、2 组待处理。L 双档 9 份成果匹配。两档双引擎最大水头量差低档 0.00005040 m、高档 0.00007468 m，流量差低档 0.00044772 L/s、高档 0.00031477 L/s。此处复算用原始资料重建的完整模型。

## 复验

在 testModel/testbed 下逐行运行。先核对指纹，库若变化应单列新版本。每次使用空临时目录，归档 ENP 仅作证据。ENP 内有时间等动态字段，比较对象值。

```sh
shasum -a 256 -c bagua/L/acceptance-20261217/SHA256SUMS
python3 -B bagua/H/revenue.py
python3 -B bagua/L/project.py
trial=$(mktemp -d /private/tmp/noria-accept.XXXXXX)
unzip -q bagua/L/acceptance-20261217/evidence.zip Accept.swift -d "$trial"
unzip -q bagua/L/L-high-15000.zip -d "$trial/L"
cp bagua/H/revenue/sample.csv "$trial/sample.csv"
python3 -B - "$trial" <<'PY'
import sys
from pathlib import Path
gis = Path(sys.argv[1]) / "L/gis"
for source in gis.glob("tank.*"):
    for name, value in [("mm", b"24000.000"), ("change", b"   30.000")]:
        data = source.read_bytes()
        if source.suffix == ".dbf":
            assert data.count(b"   24.000") == 1
            data = data.replace(b"   24.000", value)
        (gis / (name + source.suffix)).write_bytes(data)
PY
env CLANG_MODULE_CACHE_PATH="$trial"/cache SWIFT_MODULE_CACHE_PATH="$trial"/cache xcrun swiftc -target arm64-apple-macosx15.0 -parse-as-library -I ../../epanet3-macos-ios/EPANET3App/.build/debug -Xcc -fmodule-map-file=../../epanet3-macos-ios/EPANET3App/.build/out/Intermediates.noindex/GeneratedModuleMaps/EPANET3.modulemap -L ../../epanet3-macos-ios/EPANET3App/.build/debug -lEPANET3AppUI -lEPANET3Bridge -lEPANET3Renderer -lEPANET3 -lc++ -lsqlite3 -lz ../../epanet3-macos-ios/EPANET3App/.build/debug/NoriaAgentCore.o "$trial"/Accept.swift -o "$trial"/accept ../../epanet3-macos-ios/EPANET3App/build/libepanet22-arm64.a
"$trial/accept" "$trial" LPS m
"$trial/accept" "$trial" LPS mm
"$trial/accept" "$trial" GPM m
"$trial/accept" "$trial" GPM mm
```

独立查库可在同一终端运行以下命令。

```sh
python3 -B - "$trial" <<'PY'
import sys
import sqlite3,csv,json
from pathlib import Path
base=Path(sys.argv[1])
rows={r['用水编号']:r for r in csv.DictReader(open(base/'sample.csv'))}
for path in sorted(base.glob('verified-*.enp')):
 db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
 print(path.name,db.execute('pragma integrity_check').fetchone())
 for table in ('nodes','links'):
  print([r[:14] for r in db.execute('select * from '+table) if r[1] in ('T1','P001')])
 meters=list(db.execute('select * from meters'))
 assert len(meters)==len(rows)==147 and {m[0] for m in meters}==set(rows)
 net=0
 for m in meters:
  r=rows[m[0]]
  ext=json.loads(m[-1])['ext']
  assert m[2:5]==(r['关联节点'],float(r['x']),float(r['y'])) and m[8]==r['水表钢号']
  assert ext.get('parentAssessmentMeterId','')==r['母表编号'] and ext['dailyUsageRemote']==float(r['实用吨数'])
  if r['计量角色']=='SUB': net+=round(ext['dailyUsageRemote']*1000)
 print(len(meters),net)
 db.close()
PY
```

