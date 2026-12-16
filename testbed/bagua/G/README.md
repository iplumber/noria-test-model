# 八卦城 G｜分区计量、夜间流量与漏损

2026-12-16。建议先打开 [G3 高档](reference/BaguaTown-G3-high-15000.inp)，与[少一条联络管的副本](exercise/BaguaTown-G3-high-15000.inp)对照。两份模型的全网日供水量只差约 0.006 m³，分区账却能相差约 101 m³。用它检查软件能否发现全网平衡掩盖的分区错误。

## 选择模型

所有 INP 可独立运行 24 小时，沿用 [F1](../F/README.md) 的两座恒定水头水源、管材、阀门和用水模式，不含酒店水池或水泵。坐标 EPSG:32644，单位米。文件名的 6000、15000 是 F1 的日水量档位，**不强制新模型实际供水量等于该数**。设施、调度、漏点及观测均为虚构。

- G1 计量基准：[低档](reference/BaguaTown-G1-low-6000.inp) · [高档](reference/BaguaTown-G1-high-15000.inp)。保持 F1 水力输入，无独立漏点，先验证分区边界和正负号。
- G2 压力相关漏损：[低档](reference/BaguaTown-G2-low-6000.inp) · [高档](reference/BaguaTown-G2-high-15000.inp)。两座减压阀 07:00～23:00 阀后目标总水头 1236 m，夜间 1230 m。
- G2fixed 全天定压：[低档](reference/BaguaTown-G2fixed-low-6000.inp) · [高档](reference/BaguaTown-G2fixed-high-15000.inp)。与 G2 仅调压计划不同，全天 1236 m。用同一档的这一对比较夜间降压效果。
- G3 漏登记联络管：[低档](reference/BaguaTown-G3-low-6000.inp) · [高档](reference/BaguaTown-G3-high-15000.inp)。在 G2 增加一条正常过水但台账漏记的管。真值模型含管，练习模型缺管。

[分区日量及夜间最小流量](daily.csv) · [15 分钟过程线](series.csv) · [双引擎检查](summary.csv) · [单独发给校核人员的练习](exercise/README.md) · [答案](answers/key.csv)

## 怎么核账

[节点台账](zones.csv)沿用 [D 版](../D/README.md) 的 101 个原始交汇点。加上 7 个阀侧节点，高区 74、低区 34。两水源在计量边界外，均向高区供水。阀前 `UP_N`、`UP_S` 在高区，不能按插算高程重新划到低区。

[边界台账](boundaries.csv)列出两条水源入口、两只减压阀、八条常闭跨区管和 G3 独有的联络管。按 INP 起止方向读取带符号流量，乘以该区的 `high_sign` 或 `low_sign` 后求和得到分区净进水。跨区水量在两侧符号相反；全网供水只计 `INLET` 和 `INLET2`。本批为理想计量断面，未模拟仪表型号、表损或误差。

1. **拆分水量。** G1 的 `OTHER` 为 420 / 1800 m³/d，并非实测漏损。G2 起，将 8 个此类节点各自基本需水的一半保留为定需水，另一半在参考压力水头 40 m 下标定漏点。INP `[EMITTERS]` 的系数为 `原基本需水 / (2 × √40)`，单位 L/s/√m。每步漏量为系数乘以该点实际压力水头的平方根。两档定需水总量 5790 / 14100 m³/d，G2 模拟漏量 223.08 / 945.69 m³/d，实际供水约 6013.08 / 15045.69 m³/d。档间系数不同，不宜用高低档直接推算降压收益。
2. **夜间最小流量不等于漏量。** 取北京时间 02:00、03:00、04:00 开始的三个完整小时，每小时按四个 15 分钟区间求平均，各区分别取最小值。G2 高档低区最小小时为 02:00～03:00，净进水 23.777 L/s，其中定需水 21.160、漏量 2.617 L/s。与全天定压相比，夜间降低 6 m 后低区日漏量由 245.18 降至 238.56 m³，少约 6.63 m³。只适用于本批漏点和需水假设。
3. **同一组流量做两套账。** G3 新增 `TIE01`，从高区 `J1939924933` 接低区 `J1939924923`。两点平距约 132 m，假设绕行管长 150 m、有效内径 32 mm、海曾–威廉 C=100，常开。地图直线仅示意，不是测绘管线。先按完整边界核算，再从两区账中同时漏掉它。高档高区多计 100.93 m³、低区少计 100.93 m³，低档约 ±103.82 m³。不是新增漏水。另将管从模型删除再求解会改变压力和漏量，不能直接用前后两次的全网供水差推算联络流量。

上述示例取本地 3.0。`daily.csv` 按模型、引擎、区分行；`net` 为完整边界净进水，`fixed_use` 为给定的小时需水（不随压力变化），`leak` 为独立公式计算的漏量，`booked_net` 为登记断面的净进水，`book_error = booked_net − fixed_use − leak`，含数值残差。`mnf` 按完整边界计算，`mnf_use` 和 `mnf_leak` 与最小小时对齐。`series.csv` 仅含 3.0 参考模型；同一时刻两区行末的五个断面读数是同一组值，不可重复累加。非 G3 的 `TIE01` 列以 0 表示不存在。

## 复算与验收

按[编译说明](../../research/valves/README.md)准备 EPANET 2.2.0 和本地 3.0 两个库，保持 `testModel` 与 `epanet3-macos-ios` 两仓库相邻。在本目录运行：

```sh
python3 -B check.py
python3 -B check.py --score reference/BaguaTown-G3-high-15000.inp exercise/BaguaTown-G3-high-15000-observations.csv
```

第一条在临时目录从 F1 重建，检查 8 份参考、4 份练习，验证每题原件不符合观测且补回缺行后通过，再逐字节核对 22 份存档。`--write` 只补缺，拒绝覆盖不一致文件。第二条只读指定模型和观测评分，见[练习说明](exercise/README.md)。

每例 97 个实际时刻，日累计只取前 96 段。两引擎最大压力水头差低于 0.000080 m，流量差低于 0.000328 L/s。检查线为压力、流量差小于 0.01 m、0.01 L/s，管道流速差小于 0.001 m/s；逐点流量残差小于 0.001 L/s，分区及全网每步小于 0.002 L/s，日平衡残差小于 0.02 m³。另核对管道状态、减压阀正向调压、交汇点压力水头 20～70 m 和管道流速小于 2 m/s。这是合成算例回归，不代表界面导入导出、现场漏点定位或工程精度验收。

道路 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。[道路和地形来源](../README.md)。

Modified Copernicus DEM. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
