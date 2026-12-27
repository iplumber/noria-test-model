# 八卦城 L 高档桌面验收｜2026-12-17

**验收结论：有条件通过交付模型，纯桌面全流程未通过。** 空白 ENP、四层 SHP、营收、监测、保存关闭重开和复算实际操作完成。泵阀及运行参数更新、水量分配和两处泵折点补录使用辅助程序。分区按原始表校验，ENP 中没有分区面。

[交付包](L-high-desktop.zip) · [打开工程](accepted/network.enp) · [官方 2.2 交换文件](accepted/L-high-EPANET22.inp) · [阶段证据](evidence.zip) · [复核输出](results.txt) · [指纹](SHA256SUMS)

解压交付包，把 accepted 整个目录放在一起，打开 network.enp 后选择「模型 → 运行计算」。network.enp-ts 为 97 时刻计算结果伴随文件。此开发版重开时初始显示尚未运行，重新计算后可查看对照。保持 Pattern 边界。八卦城管线、用户、监测均为模拟数据。道路 © OpenStreetMap 贡献者（ODbL），地形背景与许可见[原始资料说明](../START.md)。

## 环境与连接

macOS 27.2.1 arm64，斗水车 1.0 (1)，epanet3-macos-ios main 376c178 含本地改动。只使用已有应用及库。主程序调试动态库 SHA-256 为 6a344311bd04ad4ca1d9876827cf8f28f1ebc78373418e59debe851e1c7f27d9。测试仓 main 654cb35 含本地成果。所有下列命令从 testModel/testbed 执行，使用新临时目录。不同版本先记录新指纹。

同标识 com.epanet3.mac 已有 Xcode 实例。单用 open -n 时，新进程在 applicationWillFinishLaunching 经 NoriaWindowBridge.handOffToRunningInstance 转交后退出。用独立应用支持目录启动同一开发版，确认该目录生成 noria/window-bridge.sock，再按完整 .app 路径绑定。保留先前运行的实例。启动参数仅用于此进程。

```sh
audit=$(mktemp -d /private/tmp/NoriaL.XXXXXX)
mkdir -p "$audit/profile/Library/Application Support"
open -n --env CFFIXED_USER_HOME="$audit/profile" /Users/iamxp/xcode-cursor/epanet3-macos-ios/EPANET3App/.build/agent-ui-debug/Build/Products/Debug/斗水车.app
```

## 执行记录及复现顺序

1. 解压高档包到临时目录。新建 → 另存 ENP 为 network.enp。重开后核实 LPS、H-W，设置 → 工程 → UTM 44N (32644)，保存。L-UI01 见下。
2. 文件 → 导入 → SHP 文件。按 mapping.csv 映射。先导 junction 110 行，再追加 reservoir、tank、pipe 并覆盖。手选水库和水塔类型，水塔 DIAM 米，管径毫米，容差两处均 0.50 m。向导报告更新 110 节点，新增水库 1、水塔 1、管段 148，未写入 0。保存后 112 节点和 276 个普通管折点与原始坐标完全相符。T1 底高程 1253 m、直径 24 m，P001 为 146 mm。食品厂 J2032541091 缩放、全图定位后显示 567908.61、4783199.09。OSM 底图可见环路与放射路，已关闭在线底图。底图为目视检查。
3. 选择 gis/links/pump.shp 验证导入类型，取消未写入。用重建的 equipment.inp 试「文件 → 用 INP 更新管网 → 分析」，两次及最近一次报告均无法确认。见 L-UI02。
4. 在同一 GIS 工程上用水表向导导入 revenue.csv。向导提示 4549，确认 32644 下原值写入。母表/考核表 ID 手动选母表编号，远传日水量选实用吨数。写入 24159、跳过 0、待处理 0。文件保存并关闭，保留 stages/meters.enp。空白与 GIS 阶段分别保存在 stages/empty.enp、gis.enp。
5. 以 meters.enp 副本运行 VerifyUpdate.swift。第一次更新用 equipment.inp，恢复三泵五阀、水池、8 漏点、模式、曲线和控制，91 个用户节点底量为零。第二次用 from-raw.inp，来自 project.reconstruct 对原始 SHP、runtime.inc、换表及抄表事件的独立还原。逐户按 DIRECT+SUB 关联节点、分时钢号做差，净量 13200 m³，OTHER 900 m³。更新替换整个水力模型，复查全部端点方向和计量表。模型 → 水量调配以流量计为入口，本次未验证原生批量分配。保留 stages/updated.enp。
6. 桌面重开 working/network.enp。「文件 → 导入 → SCADA」分别写入 pressure-devices.csv 和 flow-devices.csv。按 MODEL 对照 network.scada-mapping.json。侧栏右键压力、流量 → 导入监测时序数据，分别选对应 series CSV，确认日期 2026-12-14（北京时间）、字段和步长。压力 10 台 816 行，流量 23 台 2136 行。逐条校验原始时标与 Float32 值，独立校核按各点原采样频率。界面零阶保持的展示值不重复计量。
7. 桌面运行 EPANET 3，保存，专用导出 2.2，关闭再打开，重算、导出及保存全文。working/before22.inp 与 after22.inp 完全一致。保留 stages/before.enp 及伴随文件、working/全文结果.txt。L-GEO01 在此分支复现。
8. 单独桌面打开 from-raw.inp 另存 working/control.enp，保留全部 278 个折点。复制为 complete/network.enp，重新声明坐标、导入营收及设备时序，保存、重开复算和导出 direct22.inp，见 L-NUM01。另以此副本重做接口更新，delivery/ 目录仅为该失败对照，仍显示 14103。
9. 最终工程采用第 7 步结果副本。用 RestoreGeometry.swift 从 control.enp 只补两处缺失泵折点。桌面打开、运行、保存、关闭，保留 stages/final-first.enp 及伴随文件。重开、复算、保存后从「文件 → 导出 → EPANET 2.2」得到交付 INP。与 working/after22.inp 的差异仅为新增两行折点。最终桌面报告无错误或警告，压力 10/10，流量 23/23（均按干管，出厂组 0/0）。全网 112 节点、156 条连接、278 个折点、13 个模式、4 条曲线和 4 条控制。

## 独立复验

时长 24 h，步长 900 s。逐时核查 97 个状态，按 96 段积分。重开前后 NRTS 二进制结果一致。全部表位、母分表、钢号、坐标、节点、时间和日量已核对，135 只总表仅参与对账。五 DMA、两个压力区按 nodes.csv 和 27 条有向边界复算。分区向导要求面数据，原始包只有归属和边界，工程内分区表为零。未构造额外多边形。

| 指标 | 官方 2.2.0 | 本地 3.0 |
|---|---:|---:|
| 供水 m³ | 15036.965614 | 15036.960554 |
| 固定需水 m³ | 14100 | 14100 |
| 压力漏量 m³ | 936.961895 | 936.961914 |
| 水池净增 m³ | −0.002857 | −0.001425 |
| 日平衡残差 m³ | 0.006576 | 0.000066 |
| DMA 最大残差 L/s | 0.000345 | 0.0000068 |
| 与桌面最大压力或池深差 m | 0.0000624 | 0.00000191 |
| 与桌面最大流量差 L/s | 0.000373 | 0.00000680 |

交付 INP 双引擎间最大压力或池深差 0.0000622 m，最大流量差 0.000373 L/s。逐点监测误差均小于 0.01 m 或 0.01 L/s。沿用 I2 连续性、限位、阀态、泵速和分区水量判据。交付模型以容差判定，原始模型与导出后轨迹存在小数位差异。

## 待产品方复验

- **L-UI01** 新建即另存空白 ENP，设置 → 单位显示 GPM，选择 LPS 应用并重载，报 NSCocoaErrorDomain 259。数据库已为 LPS。关闭重开后显示 LPS。AppState.switchFlowUnitsReload 将 currentPath 当 UTF-8 文本读取，可检查 ENP 分支。
- **L-UI02** 线图层类型只提供管段，见 NetworkSHPImportSheet.swift 第 248 行。用 stages/meters.enp 副本选择 working/equipment.inp，分析后出现「最近一次管网更新报告」菜单，点击仍无确认页。ContentView.swift 第 4580 行的报告 sheet 位于第 4495 至 4622 行的 iOS 编译分支。此项阻断纯桌面路径。
- **L-GEO01** 更新接口在旧工程 276 折点上应用含 278 折点的原始重建输入，F1、F2 各丢一处，端点均为 R01 → OUT，两泵图形可能与 V1 重叠。直接转换对照分别保留 (566714.35, 4785769.44) 和 (566714.35, 4785699.44)。复核更新后折点缓存与持久化。
- **L-NUM01** 直接另存转换路径连续两次桌面求解均显示 14103 m³/d，基准 14100。complete/direct22.inp 中 RUNV1 首值 0.90，原始 0.903461，HOME 首值 0.46，原始 0.4607508496，曲线等亦有舍入。两引擎分别复算该导出，与各自原始轨迹最大差约 0.074 m、2.914 L/s，超限。数据库中仍可见高精度模式值，需定位重建时的格式化环节。尚未将偏差归于某一单独参数。
- **交换范围** working/stages/from-raw-saved.inp 是 ENP 内部暂存导出。直接给官方 2.2 会因 Required Pressure 0 触发 208/200，报告见同目录 bagua22.rpt。面向 2.2 使用专用交换文件。该内部文件结果单列。

## 复算命令

```sh
caseDir=bagua/L/desktop-20261217
shasum -a 256 -c "$caseDir/SHA256SUMS"
audit=$(mktemp -d /private/tmp/NoriaL.XXXXXX)
unzip -q "$caseDir/evidence.zip" -d "$audit"
unzip -q "$caseDir/L-high-desktop.zip" -d "$audit"
unzip -q bagua/L/L-high-15000.zip -d "$audit/raw"
python3 -B "$audit/reconstruct.py" "$audit/raw"
cmp "$audit/raw/from-raw.inp" "$audit/working/from-raw.inp"
cmp "$audit/raw/equipment.inp" "$audit/working/equipment.inp"
python3 -B "$caseDir/check.py" "$audit"
```

[核验脚本](check.py) 的 FAIL missing vertices 为第 7 步两份失败证据，最终两份工程均严格要求 278 个折点。重新执行辅助步骤时使用新的临时副本。需要本机现有 Swift 调试模块和库。

```sh
env CLANG_MODULE_CACHE_PATH="$audit"/cache SWIFT_MODULE_CACHE_PATH="$audit"/cache xcrun swiftc -target arm64-apple-macosx15.0 -parse-as-library -I ../../epanet3-macos-ios/EPANET3App/.build/debug -Xcc -fmodule-map-file=../../epanet3-macos-ios/EPANET3App/.build/out/Intermediates.noindex/GeneratedModuleMaps/EPANET3.modulemap -L ../../epanet3-macos-ios/EPANET3App/.build/debug -lEPANET3AppUI -lEPANET3Bridge -lEPANET3Renderer -lEPANET3 -lc++ -lsqlite3 -lz ../../epanet3-macos-ios/EPANET3App/.build/debug/NoriaAgentCore.o "$audit"/VerifyUpdate.swift -o "$audit"/verify-update ../../epanet3-macos-ios/EPANET3App/build/libepanet22-arm64.a
env CLANG_MODULE_CACHE_PATH="$audit"/cache SWIFT_MODULE_CACHE_PATH="$audit"/cache xcrun swiftc -target arm64-apple-macosx15.0 -parse-as-library -I ../../epanet3-macos-ios/EPANET3App/.build/debug -Xcc -fmodule-map-file=../../epanet3-macos-ios/EPANET3App/.build/out/Intermediates.noindex/GeneratedModuleMaps/EPANET3.modulemap -L ../../epanet3-macos-ios/EPANET3App/.build/debug -lEPANET3AppUI -lEPANET3Bridge -lEPANET3Renderer -lEPANET3 -lc++ -lsqlite3 -lz ../../epanet3-macos-ios/EPANET3App/.build/debug/NoriaAgentCore.o "$audit"/RestoreGeometry.swift -o "$audit"/restore-geometry ../../epanet3-macos-ios/EPANET3App/build/libepanet22-arm64.a
mkdir -p "$audit/replay/working/stages" "$audit/replay/accepted"
cp "$audit/stages/meters.enp" "$audit/replay/working/network.enp"
cp "$audit/raw/equipment.inp" "$audit/raw/from-raw.inp" "$audit/replay/working/"
"$audit/verify-update" "$audit/replay/working"
cp "$audit/working/control.enp" "$audit/replay/working/"
cp "$audit/working/network.enp" "$audit/replay/accepted/"
"$audit/restore-geometry" "$audit/replay"
```

