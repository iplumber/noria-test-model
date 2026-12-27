# 小谷围第二阶段｜道路底稿与选线

旧 [INP](../../inp/可计算%20算例管网%20inp/guangzhou_xiaoguwei_osm_epanet22.inp) 保留作反例，不继承其水力参数。[管道图检查](legacy.csv)：6508 个交汇点、2305 条普通管，仅按普通管连接有 4206 个分量（含 2803 个孤点），最大仅 21 点；1403 座水库和 1403 台泵不能替代连通配水网。原点为局部坐标，交汇点高程全为 12 m。

## 独立地理依据

- [来源指纹](sources.csv) · [街道样点](streets.csv)。使用相邻 Mac 工程已有的 `scripts/xiaoguwei_overpass_osm.json`（2026-03-28 10:50:46 UTC），不是旧 INP 逆推。原查框含岛外道路，从 579 条 way 中选择名称以“大学城”开头的 primary/secondary，得到 199 条单向道路要素、18 个街名、3523 条顶点记录、3222 个不同 OSM 点。仅覆盖主要道路，不代表校园全部支路或精确行政边界。© [OpenStreetMap 贡献者](https://www.openstreetmap.org/copyright)，道路衍生数据库遵循 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)。
- WGS84 经度、纬度 → WGS84 / UTM 49N（EPSG:32649），平面米。不能套用八卦城 32644 或直接贴 GCJ-02 标签。按 `(way,seq)` 顺序读折线；只有经选定的同 ID 路口才有机会接入，立交、隧道、跨层和纯几何相交不能自动分水。
- [Copernicus GLO-30](https://registry.opendata.aws/copernicus-dem/) N23 E113，EGM2008，1 角秒网格；最近点周围 3×3 格中值 3.66～24.07 m，含建筑和植被影响，不是路面实测。Modified Copernicus DEM © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
- 复验：Python 3.9、pyproj 3.6.1、Pillow、networkx 3.2.1，`python3 -B prepare.py`。需联网读取高程图幅，核对指纹，原始栅格只在内存处理。地理信息有版本变化时另存快照。

## 中型模型设计约束

三环主线按双幅道路择一侧布管，择取跨环走廊并审核连接；折点只作几何，按服务间距及交汇分水。沿街双侧分别供水时须明示资产目的。保留 300～500 个水力节点，供水边界 2 处，先做双入口恒压 24 h，按住宿、教学、餐饮、居民及其他类别设置工作日与周末；假期、水厂泵组及更细校园支网分开验证。按连通性、长度、压降和流量检验，不为凑管段数虚构横穿建筑的联络线。全部供水设施与用户均为虚构。
