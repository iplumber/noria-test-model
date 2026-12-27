# 八卦城 L｜点线泵阀与运行参数验收 v1

2026-12-20 · Agent Network · 内部合成算例 · 项目「1-1 供水测试管网」

**给开发方转交 [第 3、4 项详细需求](DEVELOPMENT.md)**。[第 6 项压力评分](PRESSURE.md)单独讨论。第 1 项用户已反馈完成，源码已接入已入档表数，尚未独立复点。第 2、5 项已准备六组独立输入及水力对照，等待产品交付后从空白桌面工程复验。

## 先选一行，再选一档

| 工程 | 低档 | 高档 | 普通交汇点 / 点阀 / 线阀 / 普通管 | 两端展开后总节点 / 总连接 |
|---|---|---|---|---|
| L1 全点阀 | [低](data/L1/low-6000/) | [高](data/L1/high-15000/) | 105 / 5 / 0 / 153 | 117 / 161 |
| L2 全线阀 | [低](data/L2/low-6000/) | [高](data/L2/high-15000/) | 110 / 0 / 5 / 148 | 112 / 156 |
| L3 混合阀 | [低](data/L3/low-6000/) | [高](data/L3/high-15000/) | 107 / 3 / 2 / 151 | 115 / 159 |

1. 每组另有 1 水库、1 水塔和 3 台线泵。EPSG:32644，米，L/s，H-W。文件名 pointvalve 是原生点阀，valve 是线阀。每组只选本目录全部 SHP，保持配套文件同目录。点设备两侧按管号确认，近距检查建议 0.1 m。再导同目录 runtime.inc。不得将阀门导成普通管。
2. 继续按[原桌面顺序](../full-20261220/README.md)导入[压力区](../zones-v1/data/pressure.csv)、[DMA](../zones-v1/data/dma.csv)，并从同档[低档原包](../L-low-6000.zip)或[高档原包](../L-high-15000.zip)提取 revenue.csv、监测设备和时序。原包的 gis 和 overlays 不再导入。仅作试验的尾管继承相应管线的属性；原 nodes.csv 中不再存在的零需水节点须按下表识别，不得重新建回。原设备、计量和跨区边界 ID 保留。
3. [参考 INP](data/reference/)仅供独立复算。文件中已按原始账单分配需水，并将点阀展开为带 -A、-B 两端的显式连接。桌面保留原生点设备，不能要求存储表数等于求解节点数。另有[最小测试](data/probes/)供逐项检查。全套为开发验收材料，非盲测。

## 构造和已验边界

基于原 L 包，沿用 [E 版思路](../../E/points/README.md)，不套用 E 版工况。新输入的用户需水仍为零，OTHER、材料有效内径、局损、两泵折点、漏点和 33 台监测宿主保留。水泵统一表达待定，另有独立点泵小样。

| 派生 | 几何、端点和计算长度处理 |
|---|---|
| L1、L3 的 GV103、GV104、BV120 | 井中心取 isolators.csv，高程取两端均值。替换 NGV103、NGV104、NBV120 三个无用户入口。P103、P104、P120 各扣 0.5 m，分给对应 P103T、P104T、P120T。出口、支路和账户留在原节点。 |
| 仅 L1 的 PRV_N、PRV_S | 去掉 UP_N、UP_S，取原阀中点及出口高程，P074、P106 接入点阀。保留 DN_N、DN_S 两个实际测点宿主。将 P074B、P106B 各 0.5 m 分给新尾管 P074T、P106T。出口压力测点位于尾管之后。 |
| L2 | 直接读取原六层并规范化写出，水力结果与同档原始资料重放一致。 |

尾管长度是对照用的水力长度，绘图距离不作为重算长度的依据。L1 实际测压点多经过一小段沿程损失，允许出现可量化的微小差。该设计专用于本组算例，禁止据此自动拆改用户工程。

[12 次水力复算](data/checks.csv)均通过。每次 97 时刻，按原始采样核对 2,952 条合成观测。各列为最大绝对差，压力 m，流量 L/s。vs_L2 对比同引擎同档原始 L 公共 ID，scada 对比原始合成监测，cross 对比同组 EPANET 2.2 和本地 3.0。限值均为 0.01，最大值依次小于 0.001374 / 0.000528、0.001374 / 0.000448、0.000080 / 0.000459。

已验范围为产品 Swift 文件解码、端点对应、原始账单回放及显式连接复算。未执行新版向导、点设备自动展开、设备更新、单阀停水影响或保存重开验收。监测为同一合成基准，未调参。新增小样用于导入和故障测试，不计入 12 次整网复算。

## 重建

本机 Mac，测试库 654cb35、产品库 f6a08ee 均有本地改动，使用实际磁盘依赖。先按[复验指南](../../../VALIDATION.md)准备 Python 3.9、Swift、Clang 与双引擎。运行 [fixtures.py](fixtures.py) 时提供全新输出目录。脚本不写产品或历史样本。

```sh
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c inputs.sha256
work=$(mktemp -d /private/tmp/BaguaDevices.XXXXXX)
env SWIFT_MODULE_CACHE_PATH="$work/cache" CLANG_MODULE_CACHE_PATH="$work/cache" python3 -B fixtures.py "$work/data"
diff -qr data "$work/data"
```

道路 © OpenStreetMap 贡献者，ODbL。Modified Copernicus DEM GLO-30，© DLR、Airbus，由欧盟 Copernicus 和 ESA 提供。设施、资产、用户和观测均为模拟。详见[来源与范围](../START.md)及[分享标准](../../SHARING.md)。未授权对外发布。

**English summary.** Six synthetic GIS inputs cover point, line and mixed valves at two loads. The explicit hydraulic controls passed both solvers. Native desktop acceptance remains pending.
