# 八卦城 L｜分区与营收核验 v1

2026-12-18 · [English](EN.md) · [开发交接 L-DIST01](L-DIST01.md) · [复验输出](results.txt) · [指纹](SHA256SUMS)

**两档基础数据通过，桌面分区坐标精度未通过。** 两份 ENP 均为失败证据，不能将其中的多边形作基准。以 [pressure.csv](data/pressure.csv) 和 [dma.csv](data/dma.csv) 的原坐标为准。仅把这两份 CSV 用作分区输入。原始 L 压缩包不变。

## 来源和设计

- [L 高档](../L-high-15000.zip) 与 [L 低档](../L-low-6000.zip) 共用几何。供水、用户与观测均为模拟。道路 © OpenStreetMap 贡献者（ODbL），高程背景 Modified Copernicus DEM GLO-30（© DLR、Airbus，欧盟 Copernicus 与 ESA 提供）。详见[来源说明](../START.md)。发布许可尚待逐项核定。
- [生成脚本](build.py) 按原 nodes.csv 和 SHP 位置人工设计一组共边的单外环，单位米，EPSG:32644。局部坐标加上 (566000,4780000)。两道压力分界穿过南北减压阀中点，西侧凹口避开 SW。父区由 DMA 并集合成。未使用行政区界或现场测量。面积和越界统计仅对本版有效。
- 同级无重叠，整体无内孔。108 个配水节点逐一符合分区表，R01、OUT、SW、T1 在面外。27 条有向边界按两端归属核验，含 17 开、8 关、2 调压。P122 穿过西侧凹口，两端同属 H2。TRUNK、BAL 也经过分区覆盖范围。不得按线面相交次数代替计量边界。
- 分区 CSV 为 UTF-8，geom 是二维 WKT。district_id 是区域键，parent_id 是所属压力区。displayLevel 用 1 和 DMA，表示两个实际层次，无虚设中间区。父子区统计不可相加。

## 营收复算

按 2026-12-14 北京时间首日结算。逐表核对 4,851 只 DIRECT、19,173 只 SUB 与 135 只 MASTER。每组总表等于分表之和。只把 DIRECT 和 SUB 的升数按关联节点相加。91 个节点与原始抄表还原量一致。日升数除以 86,400 得 L/s，OTHER 与漏量另算。

| DMA | 节点 | 表位 | 计量节点 | 高档 m³ | 低档 m³ | 空间归区与关联节点不同的表位 |
|---|---:|---:|---:|---:|---:|---:|
| H1 | 10 | 2,834 | 8 | 763.002 | 422.587 | 0 |
| H2 | 35 | 8,513 | 28 | 4,840.961 | 1,758.840 | 0 |
| H3 | 29 | 5,960 | 26 | 4,116.452 | 1,856.359 | 0 |
| L1 | 15 | 2,546 | 12 | 1,271.038 | 625.559 | 153 |
| L2 | 19 | 4,306 | 17 | 2,208.547 | 916.655 | 158 |
| 合计 | 108 | 24,159 | 91 | 13,200 | 5,580 | 311 |

[高档分区汇总](data/L-high-15000-summary.csv) · [低档分区汇总](data/L-low-6000-summary.csv) · [高档逐节点](data/L-high-15000-allocation.csv) · [低档逐节点](data/L-low-6000-allocation.csv)

[高档跨区表位](data/L-high-15000-exceptions.csv)和[低档跨区表位](data/L-low-6000-exceptions.csv)列出了计量角色、节点和两套归区。311 个均在两座减压阀附近，含 1 只总表。按坐标替代关联关系会把低压区净量高档 86.476 m³、低档 47.895 m³ 计入高压区。两档均无压线表位。不要挪表或改节点来消除这个测试条件。

## 桌面证据与限制

本机 Mac 开发版路径和指纹同 [L-GEO01 记录](../dev-handoff-20261217/geo01-verified-20261218/README.md)，导入前后核过主程序与动态库。操作使用独立临时目录。完整工程以 [direct/network.enp](../dev-handoff-20261217/retest-20261217/direct/network.enp) 和伴随文件为起点，副本改名 Bagua-L-high-v1.enp 和 Bagua-L-high-v1.enp-ts。几何对照以 [check.enp](../dev-handoff-20261217/geo01-verified-20261218/check.enp) 和伴随文件起步，改名 Bagua-zones-high.enp 和 Bagua-zones-high.enp-ts。对照源本来就没有离线监测序列。

按[交接步骤](L-DIST01.md)导入两层分区，运行计算，保存、关闭、重开、再计算，从文件菜单导出 EPANET 2.2，保存并关闭。见[两套工程与导出](desktop/)。两个工程显示级别、父子 ID、颜色、数量通过。各有 10 处坐标记录改变，涉及 3 个不同顶点。6 个表位的空间归区额外变化，涉及高档净量 1.439 m³。district_membership 为空，空间归区是独立计算结果。未断言产品已将表位归入其他区。

- 完整副本保留 33 台设备、816 条压力和 2,136 条流量观测，按原始时标和 Float32 数值逐一复核。两副本均保留 24,159 个水表及节点关联、母表和日量。高档固定需水含 OTHER 共 14,100 m³/d。
- 两份 INP 各自与导入前的交换文件逐字节一致。97 时刻 112 节点、156 连接，桌面相对官方 2.2 最大差 0.00007531 m、0.00031476 L/s，相对本地 3.0 为 0.00000252 m、0.00001254 L/s，均低于 0.01 m、0.01 L/s。
- 本轮沿用已建工程。模型菜单的水量调配要求选流量计，尚未验证从营收批量写回 91 个节点，也未完成从空白 ENP 开始的纯桌面验收。低档只做数据核验。分区面的可用性不由 INP 判断。

## 复现

在本目录执行。已测 QGIS 随附 Python 3.12.11、GDAL 3.12.0、Shapely 2.1.2、GEOS 3.14.1。前四行可独立复建，不调用斗水车。两档独立复验核过几何、分组和偏移，脚本结果一致。

```sh
shasum -a 256 -c SHA256SUMS
run=$(mktemp -d /private/tmp/BaguaZone.XXXXXX)
env PROJ_DATA=/Applications/QGIS.app/Contents/Resources/qgis/proj /Applications/QGIS.app/Contents/MacOS/python -B build.py "$run/data"
diff -ru data "$run/data"
python3 -B -u verify.py
python3 -B -u verify.py --engines
```

末两行对历史失败样本均应非零退出并提示 FAIL L-DIST01。第二条另使用本机[双引擎依赖](../../../VALIDATION.md)。修复版两组副本和导出放入新目录，保留上述文件名及 _epanet22.inp 后缀。用 `python3 -B -u verify.py --desktop 新目录 --engines` 检查。导出字节与历史不同需复查原因。脚本不覆盖历史结果。
