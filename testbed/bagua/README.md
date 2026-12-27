# 八卦城供水 · 24 小时、连续 7 天与 GIS 建网算例

[面向 EPANET 社区的建设标准](SHARING.md) · [L 两档分区面与营收对照](L/zones-v1/README.md)

首次测试：[A～H 桌面测试速查](QUICKSTART.md) · [I 版综合供水验收步骤](I/README.md) · [I2 高档 INP](I/I2-high-15000/BaguaTown-I2-high-15000.inp)。I 版请复制整个工况目录，以保留同名监测映射和 CSV。

- [A2 双入口恒定水头](A2/README.md)：比较低、高用水量。
- [B 泵站直供与 C 水池调蓄](pumps/README.md)：比较定速、变频联合运行和水池充放水，附泵组功率与耗电量。
- [D 双水源与分区调压](D/README.md)：对照原网、全天定压与夜间降压，另附阀后节点需水问题复现算例。
- [E2 管段式隔离阀首批对照](E/README.md)：食品厂支管、环网关阀与局部水头损失。另见[独立科研小网和双引擎差异](../research/valves/README.md)。
- [E1 全点状、E3 混合阀门](E/points/README.md)：原生 ENP 及同拓扑 INP 对照，点阀调压、局损两项已在本地开发版复验通过，保留原始失败记录。
- [F1 管材与管龄、F2 酒店二次供水](F/README.md)：从 E2 派生，附[管材台账](F/materials.csv)、[水池与泵过程线](F/hotel.csv)和[独立盲校核练习](F/exercise/README.md)。
- [G1 分区计量、G2 压力相关漏损、G3 漏登记联络管](G/README.md)：从 F1 派生，附[分区水量与夜间最小流量](G/daily.csv)和[四道校核练习](G/exercise/README.md)。
- [H1 用户表量还原、H2 换表与用水变化](H/README.md)：从 G2 派生，附两天的 2.4 万户抄表台账、[Mac 营收导入样本](H/revenue/README.md)和[四道表量校核题](H/exercise/README.md)。
- [I1 科研、I2 工程](I/README.md)：将 C 泵站与水池分别接入 D 和 H1，核对泵阀联动、调蓄、[五个计量分区](I/districts.csv)及[模拟监测](I/I2-high-15000/devices.csv)。
- [J 连续 7 天](J/README.md)：[高档 INP](J/reference/J-high-15000/BaguaTown-J-high-15000.inp) · [低档 INP](J/reference/J-low-6000/BaguaTown-J-low-6000.inp)。基于 I2，核对跨日水位、轮泵、周末用水及[留出验证的校核题](J/exercise/README.md)。导入监测请复制整个工况目录。
- [K 从 SHP 建网](K/README.md)：[K1 首测三层](K/reference/K1-high-15000/32644/) · [K2 工程资产](K/reference/K2-high-15000/) · [11 份异常练习](K/exercise/README.md)。含坐标换算、断联与重建对照，水塔直径请先看 [K-T01](K/diagnostics/README.md)。

- [L 从原始资料建模](L/README.md)：两档 GIS、表位、读数、监测与模型还原。桌面从[高档资料包](L/L-high-15000.zip)开始。
- [M 国产设备适配](M/README.md)：同型号定速、变频推算试验台及监测仪表与减压阀工况。
- [N 异常运行](N/README.md)：泄水、关阀、停泵、替代运行、消防、改造、低压供水与水池限位。

独立专项：[AB 智能体工程诊断基准](AB/README.md)。v2.0.0 共 12 专题、30 题，均基于 I2 高档，24 小时、15 分钟，含专设仪表异常、反例及组合诊断。开发方读取[版本清单](AB/manifest.json)；盲测时仅在隔离环境中提供一个[匿名题包](AB/delivery/)，不要共享本工作区。

A2 至 K 各版均设 6000 和 15000 m³/d 两档基准日水量。G2、G3、H、I2、J 实际供水随用户需水、压力和漏量变化。

## 原 A 版 · 单入口基准

打开 [BaguaTown-A-24h.inp](water/BaguaTown-A-24h.inp) 即可试算。背景为新疆特克斯八卦城的公开道路与地表高程。**全部供水设施、运行条件、用水户类型及水量都是虚构的**，不是当地供水工程，也不是实测校核资料。

## 先看三个位置

- 西侧高地末梢 `J7432437673`：早高峰压力最低。东侧低地末梢 `J7433588793`：凌晨压力最高。二者高差 43.87 m，适合比较后续分区调压前后的压力变化。
- 进水管 `INLET`：水流从恒定水头水源 `R01` 流向 `J1939924904`。水源总水头 1258 m。没有水泵、调蓄水池、阀门、水质计算或单独的漏损模型。
- 环网：切换凌晨、早高峰和晚高峰，对照流量正负、流向箭头与着色。全天有 23 条管道在两个方向上都出现过绝对值超过 0.01 L/s 的流量。

## 供水假设

设计背景约 3 万人。总供水量按 6000 m³/d 设定，其中居民 3600、商业 540、学校 300、住宿 420、医疗 240、小型工业 360、未计量等其他水量 540 m³/d。最后一项暂按均匀用水分配，不能据此推算漏损。各类小时变化系数的日均值为 1，时刻按北京时间。居民水量按相邻管段服务长度和街坊密度分摊，商业集中于中心街区，其余为指定用水点。每个需水节点在 A 版只分配一个类别；还没有逐户水表。

- [节点日水量](water/demand.csv)：单位 m³/d；对应 INP 基本水量为日水量除以 86.4，单位 L/s。`NONE` 是无需水的进水交汇点。
- [管道与街道对应](water/routes.csv)：配水管道对应的道路走廊编号，`|` 分隔同一走廊的多条道路记录。另设 75 m 虚构进水管，不对应道路。
- 一至四环、八条放射街及部分巷道组成 42 个独立环。分隔道路只选一侧，在北侧两处环岛明确指定管道交汇关系。265 个道路折点不作为水力节点。长于 390 m 的连续管段沿线加设分水点，高程在相邻取样点之间插值。`J` 为选用的道路节点，`S` 为新增分水点。不得从此编号推断当地真实管网。
- 管径 100～400 mm，按公称直径近似内径；海曾–威廉系数 105～135。管长按投影平面折线累计，不是实测长度。暂按一个压力区供水。

## 2026-12-16 首次复算

斗水车 EPANET 3.0，101 个交汇点、1 个水源、143 条管道，合计 37.793 km。所有交汇点均可从水源到达。每 15 分钟计算一次，含首尾 97 个时刻；日供水量只累计前 96 个区间，不重复计入次日零点。

- 日供水量 6000.0000 m³，进水流量 21.75～118.81 L/s。逐时刻逐交汇点最大流量平衡差小于 0.000001 L/s。
- 压力水头 23.66～69.51 m，最大流速 0.945 m/s。小时用水模式在整点切换，同一小时内的微小数值差异不代表真实的分钟波动。
- 低地夜间压力偏高，保留为后续调压对照。检查采用本算例回归界限（20～70 m、流速小于 2 m/s），不代表实际供水工程验收标准。未验证桌面手工操作、跨引擎一致性或真实监测日精度。

从 `testModel/testbed/bagua/` 执行，Python 3.9+，常规检查无需下载资料或第三方 Python 依赖。先在相邻主仓库的 `EPANET3App` 中编译 `swift build --product EPANET3CLI`。检查命令在临时目录重建、逐字节比较三个产物，再对全网复算：

```sh
python3 -B check.py ../../../epanet3-macos-ios/EPANET3App/.build/debug/EPANET3CLI
```

仅在有意重新生成 A 版三个文件时执行 `python3 -B build.py`，会覆盖 `water/` 下这三个文件。调试时另存工程，勿直接修改对照文件。

后续泵站算例的厂家曲线及取值依据见 [泵站选型资料](pumps.md)。

## 共用地理资料与来源

- 地图定位参考：[太极坛建筑代表点](https://mapcarta.com/W882689595)约为东经 81.83696°、北纬 43.21380°（WGS 84），投影到 EPSG:32644 为东 567982.38 m、北 4784897.37 m。与本算例分配居民及商业用水时采用的城区中心（东 567985 m、北 4784897 m）相距约 2.65 m。两者均非测绘控制点；差值不是坐标转换误差。不能将 GCJ-02 地图标注直接当作 WGS 84 坐标。
- [特克斯县文旅局](http://www.zgtks.gov.cn/zgtks/c114222/202507/f0f5ed5955e844e9afb722e9ca13f44d.shtml)介绍的八街四环布局及[新华社](https://www.news.cn/local/20250408/a9e8a258b7e244d7988407c6b00915a8/c.html)报道的西北高、东南低地势仅用于总体核对。管长取自道路折线，高程按下述栅格取样，不按等距同心圆或统一坡度推算。
- [原始道路快照](common/osm-20261215.json)：© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，道路数据及衍生道路数据库按 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供。Overpass 数据时间 `2026-12-15T16:47:59Z`，查询 `[out:json][timeout:40];way[highway](43.19,81.80,43.24,81.87);out geom;`。这是道路资料，不含供水设施调查。
- [街道取样](common/streets.csv)：保留部分道路类别，按 `way,seq` 排序，断号不连接。经度、纬度为 WGS 84；平面坐标为 **WGS 84 / UTM 44N（EPSG:32644）**，东、北，单位米。地图测试应明确指定此坐标系，INP 注释不保证软件自动识别。坐标保留小数不代表测绘精度。
- [Copernicus DEM GLO-30 Public](https://registry.opendata.aws/copernicus-dem/) 于 2026-12-16 获取，[N43 E081 图幅](https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N43_00_E081_00_DEM/Copernicus_DSM_COG_10_N43_00_E081_00_DEM.tif)。高程参考 EGM2008，取最近格点及邻近共 3×3 格的中位数。包含建筑和植被影响，不能作排水井底或管底高程。仅存取样结果，不收录整幅栅格。

Modified Copernicus DEM. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.

仅重做地理资料时，使用 Pillow 11.3.0、pyproj 3.6.1，执行 `python3 prepare.py common/osm-20261215.json /path/to/N43E081.tif`。脚本核对两份原文件的 SHA-256 后才更新街道取样。更新地图版本需另行核对道路编号、环岛及分水点。
