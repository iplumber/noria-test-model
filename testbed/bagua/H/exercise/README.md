# 八卦城 H｜表量分配盲校核

四道独立题，分别检查两天、两档的需水分配。每题只有一个节点的基本需水不正确。请结合观测与营收台账，找出异常节点、差额、可能原因和修正值。不要通过改变减压阀、漏点或用水模式补偿偏差。

**出题时一次只发一道题的 INP 和观测文件。** 不附其他日期的题目、参考模型、汇总表或答案。跨日直接比较 INP 可能暴露异常节点。

- 12 月 14 日 H1：[低档](BaguaTown-H1-low-6000.inp) · [观测](BaguaTown-H1-low-6000-observations.csv)；[高档](BaguaTown-H1-high-15000.inp) · [观测](BaguaTown-H1-high-15000-observations.csv)。
- 12 月 15 日 H2：[低档](BaguaTown-H2-low-6000.inp) · [观测](BaguaTown-H2-low-6000-observations.csv)；[高档](BaguaTown-H2-high-15000.inp) · [观测](BaguaTown-H2-high-15000-observations.csv)。

出题时可附上 `points.csv`、`meters.csv` 和相应档位的 `readings-*.csv`。以 `meter` 对应钢号，`point` 对应表位，按 `sample_time` 做累计升数差，同一时刻的 `CORRECTION` 替代 `ESTIMATE`。换表按两只钢号分段。`MASTER` 用于对账，`DIRECT` 和 `SUB` 才加到节点；日升数除以 86400 得基本需水 L/s。`OTHER` 和漏量不来自用户表。不要对两个档位做跨档差分。

坐标 EPSG:32644。模拟观测无噪声，按北京时间每 15 分钟一次，共 97 个时刻；`_m` 为压力水头，`_Lps` 为沿连接正方向的流量。出题人在 H 目录执行下例，将第一份文件替换为提交副本。压力、流量最大绝对偏差分别须小于 0.01 m、0.01 L/s。原题预期返回 1，修正后返回 0。通过表示测点吻合，不能证明一般情况下解唯一。

```sh
python3 -B ../G/check.py --score exercise/BaguaTown-H1-high-15000.inp exercise/BaguaTown-H1-high-15000-observations.csv
```

用户和设施均虚构。道路 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。

Modified Copernicus DEM. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
