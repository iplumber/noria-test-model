# 八卦城 L｜从空白 GIS 到 SCADA 与双引擎的桌面验收

2026-12-20 · Agent Network 测试管网智能体 · Mac Debug · **高低档工程及复算通过。原始 GIS 全程仅靠界面建模仍有一项缺口。**

两档均在空白 ENP 内导入四层 SHP 并覆盖更新，经桌面「用 INP 更新管网」载入设备与运行配置，随后在同一工程完成分区、营收分配、监测、求解、保存和重开。**设备更新使用外部预处理。** [当前 SHP 向导](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/NetworkSHPImportSheet.swift#L248)的折线导入类型只有管段。用项目已有重建工具从各档六层 SHP 和 runtime.inc 生成 equipment.inp，91 个用户节点仍为零。更新替换整个水力网络，并非仅追加设备。未打开答案 INP 建模，未用脚本改写 ENP 或代做水量分配。

## 打开工程

打开前请将同档工程和时序一起复制到可写目录，保持同名。运行「模型 → 运行计算」，边界使用 Pattern。EPANET 2.2 可单独打开重开后的 INP。监测、表档和分区保存在 ENP 中。只读复算记录见[完整日志](results.txt)、[逐测点误差](metrics/sensors.csv)、[水量平衡](metrics/balance.csv)。

| 档位 | 原生文件 | 交换文件 | 运行配置输入 |
|---|---|---|---|
| 高档 | [network.enp](high/network.enp) · [配套时序](high/network.enp-ts) | [首轮](high/first22.inp) · [重开后](high/network_epanet22.inp) | [零用户需水](high/equipment.inp) |
| 低档 | [network.enp](low/network.enp) · [配套时序](low/network.enp-ts) | [首轮](low/first22.inp) · [重开后](low/network_epanet22.inp) | [零用户需水](low/equipment.inp) |

## 结果

每档核对 112 个节点、156 条有方向的连接、278 个折点。初次和重开后各 97 个时刻，0 至 86,400 秒，间隔 900 秒。两次 ENP 配套文件中的 NRTS 计算数据逐字节一致。INP 标题多一行导出信息，需水小数尾位有差异，逐份复算。下表水量取重开导出在本地 3.0 的复算值。全天积分 96 段，期末不重复累计。

| 指标 | 高档 | 低档 |
|---|---:|---:|
| 营收净量 m³/d | 13,200 | 5,580 |
| OTHER m³/d | 900 | 210 |
| 固定需水 m³/d | 14,100 | 5,790 |
| 供水 m³/d | 15,036.962 | 6,012.298 |
| 压力漏量 m³/d | 936.962 | 222.299 |
| T1 初始水深 m | 3.44838687 | 4.28731644 |
| 水池日净增 m³ | −0.000183 | −0.000271 |
| 日内调蓄幅度 m³ | 197.186 | 192.685 |
| 用水节点压力范围 m | 23.096–56.653 | 24.830–58.353 |
| 桌面对原始模拟观测最大差，m / L/s | 0.00000230 / 0.00000705 | 0.00000240 / 0.00000398 |

- **独立对照**　从原始事件按钢号和采样时刻回放，恢复的两档水力轨迹与 [I2](../../I/README.md) 在同引擎下相同。四份首轮与重开导出分别用官方 2.2.0 和本地 3.0 对照 I2，各自最大偏差不超过 0.00007624 m、0.00043614 L/s。包含桌面时序交叉比较也低于 0.00008 m、0.00048 L/s，验收限值分别为 0.01 m、0.01 L/s。沿用 I2 的水池限位、泵速、减压阀、隔离阀和节点连续性检查。日平衡残差绝对值小于 0.010 m³，分区瞬时残差小于 0.00043 L/s，限值 0.02 m³ 和 0.002 L/s。
- **监测**　10 台压力计、23 台流量计。每档 816 条压力、2,136 条流量均核对编号、宿主、坐标、原始秒数与 Float32 数值。北京时间 2026-12-14，按每点 15 分钟或 1 小时原采样核对，未重复计算零阶保持值。P_J7771908322、P_J2032644252、Q_P071 共 72 条留出观测未用于调参。各档两次及独立重开均在原容差内。桌面测点明细均为压力 10/10、流量 23/23，明细自身阈值与本项目独立计算阈值分开。
- **显示边界**　两档压力设备表的 DIAMETER 全空。[评分取安装口径权重](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/ScadaMonitoringFitScoring.swift#L29)，[权重和为零时无压力综合值](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState.swift#L19611)。状态栏「压差 —」保留，未推算 DN。设备侧栏「水表 0」是占位显示，另见 [L-METER01](L-METER01.md)。
- **分区与营收**　每档 2 个压力区、5 个 DMA，面顶点相对原始 CSV 偏移为 0。district_membership 为空，空间检查和五区净量分别用原始面与 nodes.csv 独立复核。311 个跨区表位保留原关联。24,159 条表档，135 只总表只核账，4,851 直表加 19,173 分表，含 1,200 个零量账户。91 个用户节点模式和基本水量逐项通过，容差 10⁻⁸ L/s。8 个 OTHER 和 8 个压力漏点独立保留。

## 桌面复现与证据

1. 分别解压 [高档](../L-high-15000.zip) 和 [低档](../L-low-6000.zip)。每档单独新建并另存 network.enp，声明 EPSG 32644，L/s、H-W。按包内 mapping.csv 先写 junction，再追加 reservoir、tank、pipe，手动选水库、水塔。水塔直径用米、管径用毫米，容差均 0.50 m。导入后再次覆盖，报告更新 110 个交汇点、1 座水库、1 座水塔、148 条管段，未写入 0。保存后坐标、管长、管径、粗糙度、端点及 276 个管段折点与原始资料一致。T1 底高程 1253 m、直径 24 m，P001 直径 146 mm。两档搜索食品厂 J2032541091、缩放并恢复全图，落盘坐标 567908.61、4783199.09。高档目视核对 OSM 环路与放射路，关闭在线底图。
2. 用文件菜单分析同档 equipment.inp，确认节点 112→112、连接 148→156、待办 0，逐项核对新增模式、曲线、控制等 22 条警告，确认更新后显式保存。V1/F1/F2 保留 HV/HF/HF 和 RUNV1/RUNF1/RUNF2，5 阀局损保留。13 个模式、4 条曲线、4 条控制。两泵折点补齐后共 278 个，偏移为零。表位、仪表和设备示意点只作离线交叉核对，不作为水力对象导入。
3. 导入 [pressure.csv](../zones-v1/data/pressure.csv) 和 [dma.csv](../zones-v1/data/dma.csv)，与工程同坐标系按 ID 合并。水表向导导入同档 revenue.csv，确认 32644 原坐标写入，自动关联表位、角色、母表编号和实用吨数。两档均无跳过及新增待处理。保存表档，经「模型 → 营收水量分配」核对日期、差额 0 L、净量和新旧需水后确认保存。
4. 「文件 → 导入 → SCADA」分别导入 pressure-devices.csv、flow-devices.csv，含 MODEL。侧栏压力、流量右键导入对应 series.csv，确认分析日与时间步。运行、保存、专用导出 2.2、关闭、原路径重开、复算再保存导出。低档首次导出文件已写出，文件菜单一度不可用，后恢复并正常完成原路径操作，未稳定复现。另用相同二进制的独立实例，仅携带首轮 ENP 和时序副本重开两次，不放外部 CSV 或映射。[独立副本](low/isolated/)及[首次核验](isolated-run.txt)保留，原路径与独立副本的重开导出和计算时序分别一致。
5. [stages](stages/) 内以 high、low 区分，empty 为空白，gis 为四层覆盖后，equipment 为零用户量运行模型，demand 为分区及营收分配后，first 为首次完整求解。不同档位不可混用。

## 本机复算与来源

macOS 27.2.1 arm64，Python 3.9.6，产品 HEAD f6a08ee 含本地变更。[程序与引擎](build.sha256) · [输入与工具](inputs.sha256) · [归档](SHA256SUMS)。检查脚本调用现有 Swift SHP 读取器、双引擎及 L、I2、分区、营收校验函数。依赖见[复验指南](../../../VALIDATION.md)。在本目录执行，build.sha256 需要临时开发构建仍在原位。

```sh
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c inputs.sha256
shasum -a 256 -c build.sha256
work=$(mktemp -d /private/tmp/BaguaAudit.XXXXXX)
env CLANG_MODULE_CACHE_PATH="$work/cache" SWIFT_MODULE_CACHE_PATH="$work/cache" python3 -B check.py "$work/metrics"
```

脚本只读桌面证据并在临时目录重建。[check.py](check.py) 从原始 SHP 与 runtime.inc 重建零用户需水模型。上述命令在新建的 metrics 目录输出 high-equipment.inp、low-equipment.inp 及两份结果 CSV。重做桌面操作会产生新时间戳，按参数和轨迹判定。

水务设施、账户及观测均为模拟。道路 © OpenStreetMap 贡献者（ODbL），地形背景 Modified Copernicus DEM GLO-30，署名与适用边界见 [START](../START.md) 和[共享标准](../../SHARING.md)。仅限内部验收，未做对外发布或再分发授权审查。

**English summary.** Both synthetic daily cases passed desktop persistence, billing replay, SCADA checks and independent EPANET 2.2 and 3.0 runs. The line-based pumps, valves and runtime configuration required a GIS-derived INP update. The desktop wizard alone did not build those elements. Copy each ENP together with its same-name ENP-TS companion and run with Pattern boundaries.
