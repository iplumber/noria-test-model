# 八卦城 L｜营收日量分配 v1

2026-12-20 · [开发需求 L-REV01](L-REV01.md) · [原始复算输出](results.txt) · [导入核心测试](import.txt) · [验收工具对照](controls.txt) · [文件指纹](SHA256SUMS)

本轮完成离线分配与独立验证，斗水车原生营收分配待开发。所有设施、表位和日量均为模拟。道路 © OpenStreetMap 贡献者（ODbL），地形背景 Modified Copernicus DEM GLO-30（© DLR、Airbus，欧盟 Copernicus 与 ESA 提供），见[原始说明](../START.md)。材料供测试使用，尚未发布。

## 可用文件

| 档位 | 开发起点 | 已分配模型 | 节点量与模式 | 直表 m³ | 分表 m³ | 净量 m³ | OTHER m³ |
|---|---|---|---|---:|---:|---:|---:|
| 高 | [before](fixtures/L-high-15000/before.inp) | [after](fixtures/L-high-15000/after.inp) | [expected](fixtures/L-high-15000/expected.csv) | 8,000.664 | 5,199.336 | 13,200 | 900 |
| 低 | [before](fixtures/L-low-6000/before.inp) | [after](fixtures/L-low-6000/after.inp) | [expected](fixtures/L-low-6000/expected.csv) | 2,700.378 | 2,879.622 | 5,580 | 210 |

仅需水力计算时，可直接打开同档 after.inp。before.inp 的 91 个用户节点保留模式、底量为零。两者各自保留 8 个 OTHER 节点、泵阀、漏点、调度和几何。INP 不承载营收台账、分区面和模拟监测序列。已编辑的工程不宜用整网替换来填补节点量。

- [allocate.py](allocate.py) 以 ZIP 内 revenue.csv 独立汇总，按表位与 points.csv 校验身份和关联，按 nodes.csv 查 DMA。北京时间 2026-12-14 为单日结算期，次日零点记账。总分表按组严格相等是本算例的构造条件。保留 1,200 个零量账户，先按整数升求和，再转换为 L/s。expected.csv 中 accounts 仅计 DIRECT 和 SUB，litres 为日净升数。分区口径详见[分区资料](../zones-v1/README.md)。
- [verify.py](verify.py) 从各档 ZIP 的 6 类 SHP 和 runtime.inc 生成 before，再由快照分配。输出完成后才对照累计抄表事件回放、历史答案和 I2 同档模型。独立只读复验也确认逐节点、账户数、升数、模式与 DMA 正确，两档均只改 91 行基本需水。重复分配结果相同。147 表小样净量 39,039 L，9 个异常变体被脚本拒绝。
- 两档均通过 97 时刻逐对象交叉复算。高档双引擎最大差 0.00007469 m、0.00031478 L/s，低档 0.00005040 m、0.00044772 L/s。同一引擎与同档 I2 轨迹完全一致，每档每引擎核验 2,952 条监测。3.0 日供水约 15,036.96 和 6,012.30 m³，含漏损与蓄水变化，不作为营收日净量。
- 2026-12-20 核对产品 HEAD f6a08ee1460313b55c84d4593e7e7198382ed025 及本地工作区。[源码和库指纹](sources.sha256)以 epanet3-macos-ios/EPANET3App 为基准。AppState.swift 与上次[分区验收构建](../zones-v1/verified-20261218/build.txt)同指纹。本轮沿用[此前的桌面菜单核查](../../../KNOWN_ISSUES.md)和[已导入未分配工程](../dev-handoff-20261217/retest-20261217/update/equipment-saved.enp)，复跑 Swift 导入核心、读取 ENP 和源码，未重新操作窗口。H1-high.csv 与 L 高档 revenue.csv 同指纹。H2-high 是第二天高档快照，不能作 L 低档使用。

## 复算

在本目录运行。第一组只需 Python 3.9+、两档原始 ZIP、上级 summary.csv 及本目录的 before.inp。新目录独立输出，原件不改。

```sh
shasum -a 256 -c SHA256SUMS
work=$(mktemp -d)
python3 -B allocate.py "$work/allocated"
diff -ru fixtures "$work/allocated"
```

完整重建及双引擎使用[本机依赖](../../../VALIDATION.md)。下列命令沿用上方 work 目录。

```sh
export CLANG_MODULE_CACHE_PATH="$work/cache" SWIFT_MODULE_CACHE_PATH="$work/cache"
python3 -B ../../H/revenue.py
python3 -B verify.py "$work/from-gis"
diff -ru fixtures "$work/from-gis"
```

开发后分别检查新 ENP 与专用 2.2 导出。以下高档命令使用上轮已赋值工程校验工具本身。实际验收须替换两个文件路径，低档改用 L-low-6000 及相应文件。--enp 检查水表和节点字段，--export 检查全网水力，均不能证明桌面按钮、撤销或保存交互通过。用未分配的 equipment-saved.enp 运行 --enp 应在 J1939924902 失败。

```sh
d=../zones-v1/verified-20261218/desktop
python3 -B verify.py --enp L-high-15000 "$d/Bagua-L-high-v1.enp"
python3 -B verify.py --export L-high-15000 "$d/Bagua-L-high-v1_epanet22.inp"
```

## Reproduction notes

The two synthetic service-area cases use the same IDs and different demand levels. Keep the scenarios separate. Run allocate.py with a new directory as its only argument. The Python-only calculation reads each original L archive and its matching zero-demand template. For the billing day ending at midnight on 15 December 2026 (UTC+8), sum DIRECT and SUB by assigned node. Check each MASTER against its children. Divide daily litres by 86,400 to obtain L/s. Keep the eight OTHER demands separate. Compare expected.csv and after.inp with the checked fixtures. The application-specific verification scripts require local development libraries. This is an offline reference for a proposed desktop workflow.
