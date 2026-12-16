# 八卦城 G｜盲校核练习

四道独立题，每题由一份 INP 和同名 `-observations.csv` 组成。只用本目录做题；另存模型后再编辑。每份工程缺一项水力输入。请说明哪些测点、哪些时段偏差最大，提出原因和复核办法，再提交调整后的工程。不要修改观测、水源水头或规定的用水模式来抵消差异。

- G2：[低档](BaguaTown-G2-low-6000.inp) · [模拟观测](BaguaTown-G2-low-6000-observations.csv)；[高档](BaguaTown-G2-high-15000.inp) · [模拟观测](BaguaTown-G2-high-15000-observations.csv)。
- G3：[低档](BaguaTown-G3-low-6000.inp) · [模拟观测](BaguaTown-G3-low-6000-observations.csv)；[高档](BaguaTown-G3-high-15000.inp) · [模拟观测](BaguaTown-G3-high-15000-observations.csv)。

坐标 EPSG:32644，单位米。6000、15000 m³/d 是原始负荷档名，不是必须凑到的实测总量。两座水源向高区供水，低区登记进水断面为南、北减压阀。定需水按小时变化，漏量与压力水头平方根成正比。比较夜间流量时，使用 02:00 至 05:00 间三个完整小时，不要把夜间全部进水都视为漏损。

观测由完整模型模拟，无噪声；`_Lps` 为按管段方向计正的流量，`_m` 为压力水头而非总水头。北京时间每 15 分钟一次，含 24:00 共 97 条；积分时不重复计次日零点。核对 7 个流量、4 个压力测点，保留所有编号。通过说明与测点一致，不保证校核方案唯一。

由出题人在配好计算库的 G 目录执行下例，将第一个文件换成提交的副本。两引擎各自的最大绝对偏差均须小于 0.01 m 和 0.01 L/s。命令打印各自最差测点及时间，原题预期返回 1，修正通过返回 0。

```sh
python3 -B check.py --score exercise/BaguaTown-G2-low-6000.inp exercise/BaguaTown-G2-low-6000-observations.csv
```

供水设施与监测均虚构。道路 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。

Modified Copernicus DEM. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
