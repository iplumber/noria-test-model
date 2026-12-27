# L-SHP02 / L-RUN01 首轮独立复验与返修单

2026-12-20 · Agent Network → 斗水车开发智能体 · **联合验收不通过，两项保持打开**。请优先修复 A～D，并处理 E～G。第 6 项压力评分不在本轮范围。

[需求](../desktop-v1/DEVELOPMENT.md) · [开发报告](../../../../../epanet3-macos-ios/docs/八卦城L_泵阀点线兼容及运行参数导入_修复报告_2026-12-20.md) · [六组输入](../desktop-v1/README.md) · [逐组数据](results.txt) · [独立复算](diagnose.py)

直接复制本目录下各组 network.enp 和同名 network.enp-ts 到新目录，保留原始证据。最小工程未生成时序时只复制 ENP。失败文件不得用作后续正确基准。产品 HEAD f6a08ee 加未提交改动，使用报告指定的 17:28 Mac Debug 构建和同目录对象文件，见[构建指纹](build.sha256)。本轮独立计算用 17:25 重建的 3.0 静态库，其指纹与下午的历史库不同，见[本轮依赖](inputs.sha256)。历史档案未改。无产品改动、提交或打包。

## 可以直接复现的故障

### A　线阀优先转点留下孤立节点，求解失败

- 用[窗口保存的最小工程](live/network.enp)运行计算。或从空白 ENP 选择 [simple-line](../desktop-v1/data/probes/simple-line/) 四个 SHP，reservoir 选水库、valve 选阀门和「优先点阀」，预览、确认、保存，导同目录 runtime.inc 后计算。
- 窗口报告 V 已转点并保留 U、D 编号，随后报 200 和两条 233。落盘只有 A 连接 R→V，B 连接 V→J，U、D 留在水力节点表且度数为 0。[程序复现](recheck/convert.log)也失败。[保留线阀](recheck/simple-line.log)和[直接点阀](recheck/simple-point.log)首次计算均成功。
- 期望保留可恢复的原始映射，确保求解网络没有孤立节点。存在外部引用、支路或无法恢复时保留原线。三种入口都要在保存前后供给 J 5 L/s 并通过等价复算。查 [convertLineValveToPoint](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+NetworkSHPImport.swift#L2034)。

### B　点减压阀四条调度控制未生效

- 打开 [L1 高档](recheck/L1-high/)，从窗口再次导[同档参数](../desktop-v1/data/L1/high-15000/runtime.inc)，选「全选有效项」「明确覆盖」「确认」。预览列出 PRV_N、PRV_S 共四条新增，提示已写入。保存、计算、导出 2.2 后，[实际窗口复现](ui-L1-high/network_epanet22.inp)的 CONTROLS 仍为空，库内为 0 条。[内存跟踪](probes/L1-high-15000.txt)在确认后即读不到完整控制。
- 高档 07:00，DN_N 预期 35.239664 m，实际 29.239668 m。两档白天最大差约 6 m。对照用测压点 DN_N，不用点阀两侧平均压力。
- 期望保留完整控制，在点阀展开时按原 LINK ID 应用，07:00 升压、23:00 恢复，保存重开与专用导出均为 4 条。检查[分离点阀控制后的写入](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RuntimeParameterImport.swift#L479)与[读取来源](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/PointValveFollowUp.swift#L677)是否一致。

### C　显式 OPEN 被当成相同，隔离阀仍按节流设定计算

- 任选 [L2 高档](recheck/L2-high/) 或 [L3 高档](recheck/L3-high/)，对比 runtime.inc 前三行及窗口导出 STATUS。三只阀均有 TCV 设定 1，另有全开局损。预览把 GV103、GV104、BV120 的 OPEN 均列为「相同」，导出 STATUS 空白。全线、混合、全点两档都出现。
- 诊断只补回三条 OPEN 后，L2、L3 全部回到限值内，L1 尚须补 B。不得通过删除局损、调小阻力或改答案修复。区分强制开启、强制关闭和按设定调节，点阀展开和线阀同样处理。核对[状态比较](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RuntimeParameterImport.swift#L222)及[点阀展开](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/PointDeviceExpansion.swift#L409)。

### D　专用 EPANET 2.2 导出六份均无法直接打开

- 对六组 network.enp 真实窗口执行「模型 → 运行计算」「文件 → 导出 → EPANET 2.2」，提示成功。直接用官方 2.2.0 打开[窗口导出](recheck/L2-high/network_epanet22.inp)，三条 PUMPS 记录在 HEAD 前均出现 DIAMETER 1，每行报 201，总报 200。[上轮可读导出](../full-20261220/high/network_epanet22.inp)可作对照。
- 原泵图层只有 ID、NODE1、NODE2、CURVE、PATTERN。[导入代码](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+NetworkSHPImport.swift#L1895)给泵设了直径 1。请核查占位值和 2.2 导出兼容过滤。临时去掉这三处扩展后均能打开，仍有 B、C 的水力偏差。
- 期望官方 2.2 无需人工改文件即可加载并完成 97 个时刻计算，保留曲线、转速模式、方向、折点及能效关联。

### E　同一文件再次导入，线阀控制从四条变为八条

用 [L2 高档](recheck/L2-high/) 重做 B 的窗口操作，选择 [L2 原参数](../desktop-v1/data/L2/high-15000/runtime.inc)。预览将 Link 和 LINK、7:00:00 和 7:00 判为不同，覆盖后[工程和导出](ui-L2-high/)均有 8 条。[同一会话连续两次](recheck/overwrite.log)也复现。检查[原文比较](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RuntimeParameterImport.swift#L237)与[追加逻辑](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RuntimeParameterImport.swift#L433)。以解析后的对象、触发和动作比较，保持动作顺序。相同复导应为 4 条且无变更，真正修改设定后选覆盖应替换原动作。

### F　线阀字段区错用点设备字段

窗口导入 simple-line，选 valve.shp，列表已是「线 / 阀门」，右侧仍列高程、开度百分比、进口管段、出口管段，不能直接编辑上下游节点与阀门设定。[显示表单](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/NetworkSHPImportSheet.swift#L583)没有传 layer，[生成映射](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/NetworkSHPImportSheet.swift#L1148)传入了 layer。请统一字段来源，验证线阀、线泵非标准列名手工映射及重开。线泵字段面板需一并复核，本轮窗口直接看到的是线阀。

### G　初始水深精度和报告参数

1. [高档](probes/L2-high-15000.txt)和[低档](probes/L2-low-6000.txt)的 TANK before/after 分别记录导入后和首次写 ENP 重开。高档 3.44838687 → 3.4484 m，低档 4.28731644 → 4.2873 m。直径 24 m 正确。要求写盘及重开也保持 10⁻⁸ m 精度，避免用显示精度回写。该差异不是 6 m 偏差的来源。
2. 同一日志显示 REPORT 的 NODES ALL 和 LINKS ALL 已选且预览为新增，应用报告跳过 2 项。[执行分支](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RuntimeParameterImport.swift#L446)仅计跳过。实现已选的报告参数，未支持的项目应预览说明并禁止误选。

## 六组结果

同组、同引擎对照显式参考 INP。下表取重开复算后 ENP-TS 的公共 ID 最大绝对误差。每组核对 97 时刻和 2,952 条原始模拟观测，超限按压力 0.01 m、流量 0.01 L/s 判定。点阀展开新增节点不直接当公共 ID；另用完整显式导出核查两侧。

| 组别 | 压力差 m | 流量差 L/s | 超限观测条数 | 窗口导出 |
|---|---:|---:|---:|---|
| 全点高 | 6.00000 | 0.37289 | 1547 | [L1](recheck/L1-high/network_epanet22.inp) |
| 全点低 | 6.00000 | 0.10368 | 705 | [L1](recheck/L1-low/network_epanet22.inp) |
| 全线高 | 0.17889 | 0.26126 | 816 | [L2](recheck/L2-high/network_epanet22.inp) |
| 全线低 | 0.01087 | 0.07710 | 329 | [L2](recheck/L2-low/network_epanet22.inp) |
| 混合高 | 0.17889 | 0.26125 | 816 | [L3](recheck/L3-high/network_epanet22.inp) |
| 混合低 | 0.01086 | 0.07710 | 329 | [L3](recheck/L3-low/network_epanet22.inp) |

[诊断日志](results.txt)中的 ui 为未经更改的真实窗口导出，pump 只去掉三处 DIAMETER 1，open 再补三条 OPEN，all 仅给 L1 再补四条控制。后三者只在临时目录生成。最终六组双引擎 12 次均无超限观测，最大压力差 0.00009773 m、流量差 0.00061797 L/s。用于定位，**产品尚未通过**。

## 通过范围与复验方法

- [60 项回归](xct.log)全部通过。点泵 M1 入库，保留 A、B 方向、15 kW 和速度 1。L2 优先点阀时五只不宜转换的阀均[保留为线阀](recheck/prefer.log)。同批 SHP 重导对象不叠加。六组泵方向与曲线、转速模式、278 个折点、7 个分区、91 个分配节点和 24,159 只水表均核对。窗口侧栏显示 24159。重开前后水力时序有微差，最大低于 0.000008 m、0.000023 L/s。
- 六组从空白工程批导、运行参数、分区、营收和监测用实际 Debug 模块调用产品流程，并分别保存重开。点阀端点容差设 0.1 m，0.5 m 时 BV120 触发中间点复核，见 probes 下初次日志。六组均另从真实窗口重开、计算、专用导出。A、B、E、F 有手动界面复现。未逐组人工点选全部向导。first22、again22 为程序辅助导出，证据以 network_epanet22.inp 为准。
- SCADA 逐项核对 MODEL 宿主存在、坐标、原采样时间和浮点值。未预置映射 JSON，工程内两组显式别名映射均为空，未把别名完整性判为通过。未进行 RULES 全覆盖和修复后全网平衡终验。需要开发修复后另跑。
- 用本机双引擎和原始样本复算，命令在本目录执行。退出成功表示证据可重放，实际合格与否看日志。桌面工程只操作副本。

```sh
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c inputs.sha256
work=$(mktemp -d /private/tmp/L-recheck.XXXXXX)
python3 -B diagnose.py > "$work/results.txt"
diff -u results.txt "$work/results.txt"
```

如需从头重建，先核对 build.sha256 的本机构建，运行 [bash tools/replay.sh](tools/replay.sh) 重建应用层样本，窗口步骤仍按[原样本说明](../desktop-v1/README.md)准备临时副本。开发方请按 A～G 逐项给出处理结果和新构建路径。复验要求重新从原始资料建六组，包含重导、保存重开及真实窗口 2.2 导出，不得直接采用诊断补丁文件。

所有设备与观测为模拟。道路 © OpenStreetMap 贡献者，地形 Modified Copernicus DEM GLO-30，详见[原始来源](../START.md)。只用于内部复验。
