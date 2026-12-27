# 斗水车 Mac 开发交接 · 八卦城 L 高档四项回归

**接收方**　斗水车 Mac 开发智能体　　**提交方**　Agent Network（测试管网智能体）

**更新日期**　2026-12-18　　**状态**　四项均通过本地开发版验收，已关闭。

[并联泵画布最终验收与三张截图](geo01-verified-20261218/README.md) · [首轮独立复验](retest-20261217/README.md) · [开发修复报告](fix-report-20261217.md)。下文保留首次交接的四项复现步骤和验收标准。

| 编号 | 建议优先级 | 起点（相对本轮副本目录） | 首要判据 |
|---|---|---|---|
| L-UI02 | 高，阻断更新 | `stages/meters.enp` + `working/equipment.inp` | Mac 能预览、取消、确认、回看报告 |
| L-GEO01 | 高，更新丢几何 | 同上，再用 `working/from-raw.inp` | 276 → 278 个折点，重开、导出仍完整 |
| L-NUM01 | 高，影响计算 | 单独打开 `working/from-raw.inp` 另存 ENP | 固定需水 14,100 m³/d，同引擎全时段误差达标 |
| L-UI01 | 中，单位状态不一致 | 新建 → 另存空白 ENP | 界面与文件单位一致，无错误 259 |

## 在本机准备副本

> **构建差异**　以下桌面现象记录于首次验收。首次整理交接材料时 Git 仍为 `376c178`，但 `libEPANET3AppUI.a`、`NoriaAgentCore.o`、Mac 主程序和 `斗水车.debug.dylib` 已与首次指纹不同。调试动态库 SHA-256 前 12 位由 `6a344311bd04` 变为 `02c095ead641`。原样本和两套引擎库指纹一致。当时用本机 Swift 模块重跑更新接口仍得到 276 个折点，历史失败导出和合格对照的双引擎复算也符合预期。未在变更后的构建重测桌面，请先建立待修构建的实测记录。

直接读取[原验收目录](../desktop-20261217/README.md)和 L 高档原始数据。以下命令自动核对输入，在临时目录准备各分支的独立副本。后续命令沿用同一终端的 `$trial`。请保留原始证据，只操作副本。

```sh
cd /Users/iamxp/xcode-cursor/testModel/testbed
src=bagua/L/desktop-20261217
trial=$(mktemp -d /private/tmp/NoriaL-dev.XXXXXX) && (
  set -e
  grep -E '  bagua/L/(L-high-15000\.zip|desktop-20261217/(evidence\.zip|accepted/.*))$' "$src/SHA256SUMS" | shasum -a 256 -c -
  unzip -q "$src/evidence.zip" 'stages/*' 'working/*' 'complete/*' VerifyUpdate.swift assigned.csv reconstruct.py -d "$trial"
  unzip -q bagua/L/L-high-15000.zip -d "$trial/raw"
  cp -R "$src/accepted" "$trial/"
  mkdir "$trial/update" "$trial/direct" "$trial/units"
  cp "$trial/stages/meters.enp" "$trial/update/network.enp"
  cp "$trial/working/equipment.inp" "$trial/working/from-raw.inp" "$trial/update/"
  cp "$trial/working/from-raw.inp" "$trial/direct/"
  printf '本轮副本目录 %s\n' "$trial"
)
```

- **环境**　macOS 27.2.1 arm64，斗水车 1.0 (1)，`epanet3-macos-ios` main `376c178` 含本地改动，测试仓 main `654cb35` 含本地成果。构建指纹见 [原始指纹](../desktop-20261217/SHA256SUMS)，其中路径相对原测试根目录。下文源码位置均为该构建排查线索，尚未完成根因确认。
- **窗口**　若同标识 Xcode 实例接管启动请求，可在本轮目录运行下列命令。将 `app` 指向实际待测构建，核对调试库指纹和进程路径。该方法仅隔离本次启动，不需结束已有进程。
- **数据**　模拟管网、营收与监测。EPSG:32644，坐标单位 m，流量 L/s，H-W，2026-12-14 北京时间，保留 Pattern 边界。原始数据、道路及地形署名见 `raw/START.md`。本次不评定新增泵阀 SHP 导入能力、原生批量需水分配或分区面。

```sh
app=/Users/iamxp/xcode-cursor/epanet3-macos-ios/EPANET3App/.build/agent-ui-debug/Build/Products/Debug/斗水车.app
shasum -a 256 "$app/Contents/MacOS/斗水车.debug.dylib"
mkdir -p "$trial/profile/Library/Application Support"
open -n --env CFFIXED_USER_HOME="$trial/profile" "$app"
```

## 1　L-UI02 · Mac 分析后没有更新确认页

**影响**　GIS 工程无法在桌面确认替换管网，后续泵阀、模式及控制更新受阻。

1. 在 Mac 开发版打开 `$trial/update/network.enp`。应有 112 个节点、148 条管段、24,159 只表、276 个折点。
2. 选择「文件 → 用INP更新管网」，选择同目录 `equipment.inp`，点「分析」。该输入含 3 泵、5 阀，91 个用户节点底量为零，仅作设备更新，勿拿它验收日需水。
3. 等待分析结束，检查是否显示报告和「确认更新」。再点「文件 → 最近一次管网更新报告」。记录前台窗口和按钮状态。

**已观察到**　两次分析后最近报告菜单出现，但没有可见确认页，回看也不能操作。相同输入调用 AppState 可完成更新。

**排查入口**　`EPANET3MacApp.swift` 的文件菜单、`AppState+NetworkInpUpdate.swift` 的呈现状态、`ContentView.swift` 约 4495–4622 行。该版约 4580 行的报告 sheet 位于 iOS 编译分支。检查 Mac 主窗口是否挂载了报告视图。

**通过条件**

- [ ] 分析后在当前 Mac 窗口出现可操作的报告。关闭未确认预览后模型仍为 112 / 148，水表保留，磁盘模型未被替换。
- [ ] 再分析并确认一次，内存变为 112 / 156（148 管、3 泵、5 阀），报告标明已应用，最近报告可回看。确认本身不自动保存。
- [ ] 显式保存、关闭、重开后仍为 112 / 156，保留 EPSG:32644、24,159 只水表及节点关联。仅接口调用成功不能关闭此问题。

## 2　L-GEO01 · 更新路径遗漏 F1、F2 折点

**复现**　按第 1 项确认 `equipment.inp` 并保存，记录折点。再用相同入口更新 `from-raw.inp`，保存、关闭、重开，执行「文件 → 导出 → EPANET 2.2」。分别核查两次更新后的 ENP 与最终 INP 的 `[VERTICES]`。若第 1 项阻断，可先用副本中的 `VerifyUpdate.swift` 在全新的 `update` 副本复现两次更新，命令见附录。桌面复验仍需补做。

**已观察到**　两份输入均含 278 个折点。连续更新后 `stages/updated.enp` 和重开后的 `working/network.enp` 只有 276 个，`working/after22.inp` 同样缺两行。直接转换的 `working/control.enp` 保留 278 个，可作几何对照。现有证据未单独认定丢失发生在首次更新还是后续写盘。

| 泵 | 方向 | seq | X（m） | Y（m） |
|---|---|---:|---:|---:|
| F1 | R01 → OUT | 0 | 566714.35 | 4785769.44 |
| F2 | R01 → OUT | 0 | 566714.35 | 4785699.44 |

**排查入口**　沿 `confirmNetworkInpUpdate()` 替换 project、更新几何缓存、写入 `link_vertices`、重开、导出的顺序记录 ID 和折点。两泵与 V1 共用端点，不能按端点对去重。水力结果相同也不能证明几何完整。

**通过条件**

- [ ] 两次更新后各有 278 个折点，原 276 个管段折点无丢失或重排。F1、F2 各有且仅有上表一个折点，方向不变。按连接 ID、序号对照输入，平面距离误差均 < 0.001 m。
- [ ] 重开及 2.2 专用导出后仍符合上述要求，画布能区分三泵。再次应用同一输入不累加折点。不得用手工补点或恢复脚本作为修复证据。

## 3　L-NUM01 · 直接另存 ENP 后求解及导出精度损失

**复现**　此分支从原始 INP 独立开始，不经过「用INP更新管网」。

1. 打开 `$trial/direct/from-raw.inp`，保留一份原始输入作为基准。另存为同目录 `network.enp`，保持 LPS、H-W、EPSG:32644。分别记录初次打开、另存、重开时的模式值和第一次导出。
2. 若需还原原试验，另开副本按 `raw/START.md` 导入 `raw/revenue.csv`，按 32644 原坐标写入，母表编号手动映射，实用吨数映射远传日水量。再导入两份 `*-devices.csv` 和对应 `*-series.csv`，对照 `network.scada-mapping.json`。输入已分配需水，勿二次叠加。单独转换的检查用于定位，原失败记录来自含营收与监测的完整分支。
3. 「模型 → 运行计算」，保存、关闭、重开、再计算。两次均记录日固定需水、模式及曲线。用「文件 → 导出 → EPANET 2.2」生成 `$trial/direct/candidate22.inp`。不要将内部暂存 INP 当作专用交换文件。
4. 参照附录分别用官方 2.2 和本地 3.0 对原始与新导出文件复算。按同一引擎、同一对象、同一时刻取差。仅比较两引擎对同一份舍入文件的结果，会漏报这个问题。

**已观察到**　`complete/network.enp` 两轮桌面显示 14,103 m³/d。由 `complete/direct22.inp` 的底量及模式独立积分得到 14,103.103435 m³/d，基准 14,100。RUNV1 首值 0.903461 → 0.9，HOME 首值 0.4607508496 → 0.46。底量、曲线也有舍入。数据库中仍可见高精度模式值，需比对读取、重建求解输入及导出各阶段，暂不能归因于单一字段。

| 同一引擎对比失败导出与原始输入 | 最大压力或池深差（OUT，08:45） | 最大流量差（V1，08:00） |
|---|---:|---:|
| 官方 2.2.0 | 0.07399026 m | 2.91433896 L/s |
| 本地 3.0 | 0.07399035 m | 2.91434736 L/s |

**通过条件**

- [ ] 直接转换、保存重开、再次导出后 RUNV1、HOME 上述首值保留有效精度。核查全部 13 个模式、4 条曲线、4 条控制和 8 个漏点。显示格式不得改变求解输入。
- [ ] 24 h、900 s 步长，共 97 个时刻，按前 96 个区间积分。固定需水为 13,200 用户量 + 900 OTHER，日量绝对误差 < 0.001 m³。约 15,037 m³ 的泵站供水含漏量及水池变化，不能代替固定需水。
- [ ] 两引擎分别比较新导出与原始输入，桌面重算也与专用导出复核。全时段、全对象最大压力或池深差 < 0.01 m，最大流量差 < 0.01 L/s。不得只比日总量或抽查两个峰值。
- [ ] 保存重开前后结果一致，无新增求解错误或警告。完整分支保留 24,159 只水表、10 个压力点、23 个流量点、2,952 条观测及宿主映射。对照 `accepted/` 为接口辅助工程，仅用于核验，不能代替待测直接转换路径。

## 4　L-UI01 · 空白 ENP 单位显示不一致并报错 259

1. 在新窗口新建空白工程，立即另存为 `$trial/units/empty.enp`。保持当前窗口，不要先关闭重开。
2. 打开「设置 → 单位」，记录首次显示值。若为 GPM，改选 LPS 并应用、重载。若已显示 LPS，先核查落盘值，再用新副本测试实际切换至另一受支持单位并切回。
3. 记录错误及文件路径，关闭重开，对比界面与 `project_meta.flow_units`。副本中的 `stages/empty.enp` 仅供比对落盘状态，直接打开它可能绕过首次状态。

**已观察到**　首次显示 GPM，应用 LPS 时报 `NSCocoaErrorDomain 259`，文件中已为 LPS，重开显示 LPS。

**排查入口**　`AppState.swift` 约 15989 行 `switchFlowUnitsReload(targetFlowUnits:)` 使用 UTF-8 读取 currentPath。核查新工程单位初始化、ENP 与文本 INP 分支及当前保存路径。

**通过条件**

- [ ] 新建另存后的首次显示、内存单位和落盘值一致。选择已生效单位时无需重复转换，无 259。
- [ ] 空白 ENP 切换单位并保存后，仍指向预期 ENP，重开单位正确，SQLite 完整性为 ok。另用 INP 副本确认既有文本加载不受影响。

## 附录 A　快速核查与独立复算

**ENP 只读检查**　关闭待核文件后执行，替换 `db` 可核对任一副本。更新完成预期计数为 `112|156|24159|278`。空白工程只查单位和完整性。

```sh
db="$trial/update/network.enp"
sqlite3 -readonly "$db" <<'SQL'
PRAGMA integrity_check;
SELECT key,value FROM project_meta WHERE key IN ('flow_units','noria.project_crs_v1');
SELECT (SELECT count(*) FROM nodes), (SELECT count(*) FROM links),
       (SELECT count(*) FROM meters), (SELECT count(*) FROM link_vertices);
SELECT l.id,l.from_node,l.to_node,v.seq,v.x,v.y FROM links l
LEFT JOIN link_vertices v ON v.link_id=l.id WHERE l.id IN ('F1','F2') ORDER BY l.id,v.seq;
SQL
```

**数值复算**　适用于共用 Mac 的现有测试仓、clang、Python 3 和已构建的两套引擎库。用实际待测导出替换 `candidate`。先用 `$trial/complete/direct22.inp` 验证能检出失败，再用 `$trial/accepted/L-high-EPANET22.inp` 验证通过。查看以 ep22、ep30 开头的四行，N 表示压力或池深，L 表示流量。退出 0 只代表本段日量与轨迹检查通过，桌面操作及其他判据另验。

```sh
cd /Users/iamxp/xcode-cursor/testModel/testbed
candidate="$trial/direct/candidate22.inp"
python3 -B - "$trial/working/from-raw.inp" "$candidate" <<'PY'
import sys, tempfile
from pathlib import Path
sys.path.insert(0, 'bagua/L')
import project as p
raw, test = [Path(f).read_text() for f in sys.argv[1:]]
rates = p.pumps.demands(p.sections(test))
volume = 3.6 * sum(sum(r) for r in rates.values())
print('Fixed m3/day', volume)
ok = abs(volume - 14100) < .001
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    p.pumps.compile_tools(tmp)
    for name, a, b in zip(('ep22','ep30'), p.gis.run(tmp,raw), p.gis.run(tmp,test)):
        assert list(a) == list(b) == list(range(0,86401,900))
        for key in ('N','L'):
            assert all(a[t][key].keys() == b[t][key].keys() for t in a)
            worst = max((abs(a[t][key][k]-b[t][key][k]),t,k) for t in a for k in a[t][key])
            print(name, key, 'max delta, seconds, ID', worst)
            ok &= worst[0] < .01
sys.exit(0 if ok else 1)
PY
```

**可选接口定位**　仅在 Mac 界面阻断时使用。依赖与原试验匹配的 Swift 调试模块及静态库。以下命令在测试根目录运行，在独立目录执行两次更新，不触碰桌面复验副本。

```sh
cd /Users/iamxp/xcode-cursor/testModel/testbed
probe=$(mktemp -d /private/tmp/NoriaL-probe.XXXXXX)
mkdir -p "$probe/stages"
cp "$trial/stages/meters.enp" "$probe/network.enp"
cp "$trial/working/equipment.inp" "$trial/working/from-raw.inp" "$probe/"
env CLANG_MODULE_CACHE_PATH="${probe}"/cache SWIFT_MODULE_CACHE_PATH="${probe}"/cache xcrun swiftc -target arm64-apple-macosx15.0 -parse-as-library -I ../../epanet3-macos-ios/EPANET3App/.build/debug -Xcc -fmodule-map-file=../../epanet3-macos-ios/EPANET3App/.build/out/Intermediates.noindex/GeneratedModuleMaps/EPANET3.modulemap -L ../../epanet3-macos-ios/EPANET3App/.build/debug -lEPANET3AppUI -lEPANET3Bridge -lEPANET3Renderer -lEPANET3 -lc++ -lsqlite3 -lz ../../epanet3-macos-ios/EPANET3App/.build/debug/NoriaAgentCore.o "$trial"/VerifyUpdate.swift -o "${probe}"/verify-update ../../epanet3-macos-ios/EPANET3App/build/libepanet22-arm64.a
"$probe/verify-update" "$probe"
```

接口打印的 112、156、24159 只涵盖对象数。仍须对 `$probe/network.enp` 执行上面的 SQL 检查折点。

## 附录 B　证据与回传

| 本轮副本位置 | 用途 |
|---|---|
| `stages/`、`working/` | 空白、GIS、水表、更新后各阶段，原始重建输入、更新分支失败工程及前后导出 |
| `complete/` | 直接转换数值失败分支，几何完整 |
| `accepted/` | 已补两处泵折点、经双引擎校核的工程及 2.2 交换文件 |
| `raw/`、`assigned.csv`、`reconstruct.py` | L 高档原始包展开内容、91 节点分配表、输入重建程序。重建需测试仓模块，运行于 raw 副本。若默认编译缓存不可写，按附录 A 将两项模块缓存指向临时目录 |

原验收目录保留了[复算输出](../desktop-20261217/results.txt)、[原始指纹](../desktop-20261217/SHA256SUMS)和[重建命令](../desktop-20261217/README.md)。输出中两行 FAIL missing vertices 记录了更新路径的折点缺失。

**请按编号记录结果并提供本机路径**　构建版本及指纹、修改位置与根因、操作路径（桌面或接口）、修复前后实得值、截图或日志、新生成 ENP 与 2.2 专用导出及指纹。L-NUM01 另附两引擎各自最大差值、时刻、对象 ID。未执行项标为「未测」，受阻项列出阻断步骤。由 Agent Network 在新构建上独立回归。
