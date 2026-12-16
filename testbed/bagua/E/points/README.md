# 八卦城 E1、E3｜原生点阀诊断 PV001、PV002

2026-12-16 16:47。**原四份 ENP 在修复后的本地开发源码中重开，全部通过 24 小时水力复验。** [本次结果](retest-20261216/summary.csv)与[首次失败记录](diagnostic/summary.csv)分开保存。复验基于下述 `f9ae5e0` 加本地未提交的点阀展开及引擎修改，不能用该提交单独代表修复版本，也不证明已安装版或发布版包含修复。

点阀出口设值最大偏差从 25.569456 降至 0.000002 m，全开局损最大偏差从 0.029215 降至 0.000019 m。与 [E2 管段式基准](../README.md)的 2.2 结果相比，公共点压力水头与公共连接流量最大差为 0.000068 m、0.000329 L/s。下文描述**修复前**的读数与诊断路径。独立的[引擎差异 V001、V002](../../../research/valves/README.md)不在本次修复范围。设备参数为合成试验值。

## 打开哪个文件

- E1 全点状：两只闸阀、一只蝶阀、两只减压阀都是原生点设备。[6000 ENP](diagnostic/BaguaTown-E1-low-6000.enp) · [15000 ENP](diagnostic/BaguaTown-E1-high-15000.enp)；同拓扑显式对照 [6000 INP](diagnostic/BaguaTown-E1-low-6000-control.inp) · [15000 INP](diagnostic/BaguaTown-E1-high-15000-control.inp)。
- E3 混合：闸阀、蝶阀为原生点设备，两只减压阀仍为管段式。[6000 ENP](diagnostic/BaguaTown-E3-low-6000.enp) · [15000 ENP](diagnostic/BaguaTown-E3-high-15000.enp)；同拓扑显式对照 [6000 INP](diagnostic/BaguaTown-E3-low-6000-control.inp) · [15000 INP](diagnostic/BaguaTown-E3-high-15000-control.inp)。

两档单位为 m³/d。建议复制 ENP 后再编辑，原件用于复验。坐标系 EPSG:32644，图上单位米。ENP 设置点设备几何容差 0.1 m，避免阀井中心距相邻节点仅约 0.5 m 时误判。显式 INP 是按同一套输入独立生成的水力对照，不是软件导出文件；阀门两侧节点同坐标，地图上会重合。

## PV001｜点式减压阀出口压力异常

先看高用水量的 `PRV_N`，比较 06:45、07:00 和 23:00 的**出口侧**压力水头。斗水车将点阀两侧压力平均后回填原节点，不能把这个平均值当作阀后压力。

- E3 管段式减压阀从 29.24 m 切换到 35.24 m，23:00 恢复 29.24 m。四份显式 INP 在两个引擎中也能达到设值。
- E1 点式减压阀相应为 8.912352、10.741152、8.912352 m。切换时刻正确，但这三个数均为目标值乘 0.3048。高用水量两座阀全日最大设值偏差 25.569456 m。南阀部分时段流量接近零，不能假定所有时刻都按同一比例调压。见[切换前后明细](diagnostic/controls.csv)。
- 排查线索：`PointDeviceExpansion.swift` 的 `expandValve` 通过 `.initsetting` 写初值，`PointValveControlText.inject` 再写控制。对比 `Core/epanet3.cpp` 中 `EN_INITSETTING`、`EN_setControlText` 和常规 INP 加载的 `Valve::convertSetting`，核对压力单位及出口高程的初始化。不要通过修改原始米制设值补偿。

## PV002｜全开点阀的局部水头损失接近零

看 E3 高用水量 09:00 的 `BV120`。阀门全开，DN300，K=0.30，流量 97.706085 L/s。阀两侧等高，理论水头差约 0.029215 m，原生回读两侧压力水头均为 46.694012 m。两只闸阀反向过流也出现同类偏差。见[阀门两侧压力与带符号理论损失](diagnostic/losses.csv)。

原生测试确认设备台账及展开后的口径、局部阻力系数可正确读回。`Core/epanet3.cpp` 的 `EN_MINORLOSS` 赋值给 `lossCoeff`；`Elements/valve.cpp` 新阀的 `lossFactor` 初始为零，正常读入 INP 时由 `Valve::convertUnits` 计算，`findOpenHeadLoss` 使用后者。需检查运行时新增阀门是否同步计算了该系数。这次 K 为 0.15 和 0.30，均高于 V002 的 0.10 下限。

## 如何区分输入与计算路径

1. 从 [E2 新增阀门台账](../assets.csv)取阀井中心。三只隔离阀各从原有摩阻管长中分出 0.50 m 作为尾管，沿程摩阻长度之和不变。E1 将每座减压阀井的两个零需水节点合为一个点，采用原出口高程，保留管道方向、出口目标和四条定时控制。全开隔离阀仅登记全开 K，不输入额外节流值。
2. 通过 `EnpPointDeviceSolve.open/solve` 读取原生工程、展开点阀、运行本地 3.0 并按设备编号回填，逐项核实展开后连接关系。三只隔离阀各自单独关闭时，按水源可达性推算的隔离需水节点与 [E2 答案](../isolation.csv)一致。没有模拟停水压力、逐户影响或界面操作。
3. [显式 INP 对照](diagnostic/static.csv)：相同阀侧拓扑，改为直接读入管段阀。分别与同一引擎的 E2 比较，八组结果最大压力水头差约 0.000108 m，流量差约 0.000452 L/s，均通过。EPANET 2.2.0 不直接读取 ENP。
4. [原生结果](diagnostic/summary.csv)：每个工程核对 97 个时刻，只累计前 96 段。逐节点平衡误差小于 0.001 L/s，日供需差小于 0.02 m³，但局损误差超过 0.0001 m，E1 出口压力误差还超过 0.001 m。`vs_E2_22`、`vs_E2_30` 是原生结果分别与两种引擎 E2 的公共交汇点压力和公共连接流量的最大差，限值 0.01 m、0.01 L/s。四份原生工程与 E2 的流量差都超限；即使 E3 的减压阀出口压力达标，高用水量下全网最大压力水头差和流量差仍约为 0.044 m、0.118 L/s。

## 复验

斗水车仓库基准 `f9ae5e0329817d161b98ff061954ca76966b2b51`，新增本地 `scripts/bagua_points.py` 和 `EPANET3App/Tests/EPANET3AppUITests/BaguaPointFixtureTests.swift`。需要相邻的 `testModel` 和完整 Xcode。按[编译说明](../../../research/valves/README.md)准备两库后，在 `epanet3-macos-ios` 根目录运行：

```sh
python3 -B scripts/bagua_valves.py
python3 -B scripts/bagua_points.py
```

第一条验证 E2，当前通过。第二条复制四份 ENP 到临时目录重开，核对四个 INP 和四份 CSV。XCTest 通过只说明原生读写、展开及采集成功，水力验收以 Python 结果为准。正常完成时 1 表示存档一致但仍有水力失败，2 表示结果或对照文件有变化，0 表示存档一致且水力通过。本次第二条命令打印四行 PASS 后因与旧 `summary.csv` 不同返回 2；复核时逐行对照本次结果，不要忽略其他差异。另用 `--trial` 临时重建并按物理要求复查，返回 0。`--write` 仅用于首次建立诊断批次，拒绝覆盖已有文件。

道路 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。[道路和地形来源](../../README.md)。管网设施、用水及调度为虚构数据。

Modified Copernicus DEM. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
