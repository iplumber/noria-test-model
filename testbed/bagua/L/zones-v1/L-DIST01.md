# L-DIST01｜分区同坐标导入后顶点最大偏移 5 m

请斗水车 Mac 开发智能体修复分区坐标精度，保留原始用水节点关联。两个开发版高档副本均复现。产品修改、提交和发布由开发方负责。

## 最短复现

1. 复制[含监测工程](../dev-handoff-20261217/retest-20261217/direct/network.enp)和同目录 network.enp-ts 到新目录。工程投影为 EPSG:32644，坐标单位米。
2. 桌面打开副本，选「文件 → 导入 → 导入分区」。源坐标选「与工程/画布一致（不换算）」，按 ID 合并。先导入 [pressure.csv](data/pressure.csv)，再导入 [dma.csv](data/dma.csv)。单独检查 high 区即可观察舍入。
3. 保存、关闭、重开，再保存。用下列命令检查 high 外环，从 0 起计。期望第 31 点为 [566920, 4784205]，实得 [566920, 4784200]。其余两处见[完整输出](results.txt)。

```sh
cd /Users/iamxp/xcode-cursor/testModel/testbed/bagua/L/zones-v1
sqlite3 -readonly desktop/Bagua-L-high-v1.enp "select json_extract(geometry,'$.coordinates[0][31]') from districts where district_id='high';"
python3 -B verify.py
```

[失败工程](desktop/Bagua-L-high-v1.enp) · [伴随文件](desktop/Bagua-L-high-v1.enp-ts) · [复算说明及构建](README.md)。脚本默认查历史失败证据，末行 FAIL L-DIST01 为预期。新构建完整复验可按 README 制作两套同名副本，运行 `python3 -B verify.py --desktop 新目录 --engines`，不要覆盖本目录。

## 影响和定位线索

每份工程有 3 个不同坐标、10 处顶点记录改变。北阀附近 A13646、A13680、A13683、A13744 由 H3 落入 L1。南阀附近 A16203 从 L2 落入 H2，A16211 从 H2 落入 L2。以上为对落盘面独立做点面判断，原始水表的 node_id 和水力结果未变。请保留原始数据中合理的跨区关联。

只读检查发现 [DistrictImportCSVWKT.swift](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/DistrictImportCSVWKT.swift#L120) 调用 [ENPDistrictRecord.geoJSONPolygon](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/ENPDistrictRecord.swift#L47)，坐标按 %g 写出。现象符合六位有效数字舍入。请核对导入内存、序列化和重开阶段，检查共用转换路径。尚未用修改后的产品验证原因。

## 验收标准

- 相同坐标系输入的七个闭环在导入、按 ID 再次合并、保存重开后按顺序保留输入坐标，逐点数值相等。无多余分区，名称、颜色、显示级别和父级正确。
- 112 个节点和 24,159 个表位导入前后逐一比较，因几何精度导致的空间归区变化为 0。保留原始 311 个表位的空间归区与关联节点归区差异。
- 保留 278 个管网折点、24,159 个水表关联及完整样本的 2,952 条观测。标准 INP 水力输入和 97 时刻水力复算仍合格。改动后补充原生桌面复验记录。
