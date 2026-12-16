# F 版盲校核｜只发本目录即可练习

每项练习有两份独立的 24 小时模型，各配一份同名 `-observations.csv` 模拟观测。两个水量档是同一套设施的不同负荷，不是连续两天。先用 15000 m³/d 找出并修正问题，再用 6000 m³/d 核对修正是否仍成立。建议先复制文件，在副本上调整。

- F1：[高档模型](BaguaTown-F1-high-15000.inp) · [模拟观测](BaguaTown-F1-high-15000-observations.csv)；[低档模型](BaguaTown-F1-low-6000.inp) · [模拟观测](BaguaTown-F1-low-6000-observations.csv)。
- F2：[高档模型](BaguaTown-F2-high-15000.inp) · [模拟观测](BaguaTown-F2-high-15000-observations.csv)；[低档模型](BaguaTown-F2-low-6000.inp) · [模拟观测](BaguaTown-F2-low-6000-observations.csv)。

两题独立。F2 不继承 F1 练习中的错误。每题定位异常对象、提出需核实的参数和现场资料，再验证修改前后压力、流量和蓄量的偏差。不调整用户需水、用水模式、水源水头或调压计划来抵消错误。

自动评分只核对观测值，不检查是否改动了指定范围之外的输入。提交时另列修改清单和依据。多组参数可能给出近似的水力结果，评分通过不代表唯一识别了现场参数。

`time` 为北京时间，每 15 分钟一行，含 24:00。列名前半部为对象编号。`_Lps` 为按连接方向带符号的流量（L/s），`_m` 为压力水头（m），仅 `HT_m` 表示水池水深（m），不是水面高程。模拟观测不加噪声，非现场实测，不要按 97 个等长区间累计水量。练习复算检查线：各测点全时段最大绝对偏差分别小于 0.01 m、0.01 L/s。

地图坐标 EPSG:32644。供水设施和用水数据为虚构。道路 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。

Modified Copernicus DEM. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
