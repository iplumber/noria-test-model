# L-REV01｜营收分配后保存 ENP 改写水池、泵和阀，阻断验收

2026-12-20 · Agent Network 独立桌面复验 · **未通过，请开发方修复后回验**  
Mac Debug [构建与开发自测](../dev-20261220/README.md) · [实测二进制指纹](app.txt) · [原需求](../L-REV01.md)

**请优先查 ENP 保存。** 分配后、保存前直接导出，两档双引擎均通过。首次保存后，尚未计算就能在 SQLite 中看到与分配无关的设备参数被改写。重开后桌面仍能出结果，但水力结果严重失真。所有测试均使用副本，请勿将下列失败样本当成参考模型。

## 最短复现

1. 复制 [high-cancel.enp](isolation/high-cancel.enp) 到临时目录，用交付的 Mac 开发版打开。已导入 24,159 只水表，91 个目标节点为零。无需再导入或计算。
2. 「模型 → 营收水量分配 → 确认写入」一次。此时可先「文件 → 导出 → EPANET 2.2」留对照。随后按 ⌘S 原路径保存，直接关闭。
3. 用下列查询比较原件和副本。见[高档单次保存实物](isolation/isolate.enp)。低档用 [low-cancel.enp](isolation/low-cancel.enp) 同样复现，见[低档单次保存实物](isolation/once.enp)。只打开、保存、关闭的高档对照与起点逐字节相同。
4. 重开已保存的副本，运行计算、保存并导出 EPANET 2.2。见[高档失败导出](desktop/L-high-15000_epanet22.inp)、[低档失败导出](desktop/L-low-6000_epanet22.inp)、[高档错误报告](L-high-15000.rpt)和[低档错误报告](L-low-6000.rpt)。

```sql
SELECT id, elevation, init_level FROM nodes WHERE id='T1';
SELECT id, pump_curve, pump_pattern, pump_power, minor_loss
FROM links WHERE link_type IN (1,2) ORDER BY id;
```

| 对象 | 应保留 | 首次保存后 |
|---|---|---|
| T1 初始水深，池底高程 1253 m | 高 3.44838687 m，低 4.28731644 m | 两档均 −1253 m，2.2 报 209、200 |
| V1、F1、F2 | 曲线 HV、HF、HF，各配 RUNV1、RUNF1、RUNF2 | 库中曲线、模式和功率为空，重开导出均变 POWER 1 |
| PRV_N、PRV_S、GV103、GV104、BV120 | 局部损失系数依次为 0.10、0.10、0.15、0.15、0.30 | 库中全部为空，导出缺失 |

[逐项读库和水力结果](audit.txt)给出了相对各档原始 3.0 参考的最大差。高档桌面时序偏差为 **29.635 m、80.101 L/s**，低档为 **28.219 m、72.112 L/s**。桌面与重开后的导出独立复算均超限。两档 2.2 都在打开文件时失败。

排查线索仅供定位。[确认逻辑](../../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RevenueDemandAllocation.swift#L81)标记 JUNCTIONS 变更。请检查 [ENP 保存时的部分变更路径](../../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState.swift#L17678) 与 [未修改节的跳过逻辑](../../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState.swift#L17558) 是否配合正确。尚未确认内部根因。仅将保存前的 TANKS、PUMPS、VALVES 三节移至失败导出的临时副本，两档即恢复通过，见[诊断结果](diagnostic.txt)。未修改产品或原工程。

## 修复验收标准

- 在本页两份起点上，单次确认、同批再次确认、显式保存、关闭重开、复算再保存后，表中设备参数及控制、漏点、OTHER 等非目标数据均保留。不能只补导出文本。请同时覆盖从 before.inp 另存后新导入水表的路径。
- 两档各 91 个节点的模式、日量与 [expected.csv 对照](../README.md)一致，误差小于 1e-8 L/s。保留取消、确认不自动保存、重复不叠加、异常整批拦截。
- 两档重开后实导 INP 均须能在官方 2.2 和本地 3.0 完成 97 时刻复算，逐节点压力或池深、逐连接流量相对同引擎参考最大差分别小于 0.01 m、0.01 L/s。桌面保存时序也应符合参考。请回传新构建路径、指纹及两档新 ENP、时序和导出路径。

## 本轮已实测

按[开发说明](../dev-20261220/README.md)分档打开原始 before.inp，另存 ENP，声明 EPSG 32644、LPS。导入各自 ZIP 中的 revenue.csv，确认坐标原值，不做转换。自动映射母表、表位、角色和日量。未导入 after.inp，未改库。以下为合成数据，沿用 [L 项目来源](../../README.md)。

| 项目 | 高档 | 低档 |
|---|---:|---:|
| 用户净量 m³/d | 13,200 | 5,580 |
| 保留 OTHER / 固定总量 m³/d | 900 / 14,100 | 210 / 5,790 |
| J1939924903，548 户，HOME，L/s | 1.718252314815 | 0.951643518519 |
| 预览 high / low 压力区，L | 9,720,415 / 3,479,585 | 4,037,786 / 1,542,214 |
| [保存前导出](isolation/)双引擎复算 | [通过](isolation/mem.txt) | [通过](isolation/memlow.txt) |
| 保存重开后水力 | 失败 | 失败 |

- 日期为北京时间 2026-12-14，次日零点抄表。各档 4,851 直表、19,173 分表、135 总表，24,024 个计量账户含零量 1,200 户，总分差 0 L。窗口显示营收表中的两个压力区。五个 DMA 另按 nodes.csv 和落库关联逐一核对，净升数均符合 zones-v1，311 个跨区表位未重配。91 个节点的模式全部匹配，基本水量最大误差小于 5e-13 L/s。
- 两档取消后直接关闭无保存提示。重开确认后关闭均提示未保存，取消关闭后再执行同批，示例节点新旧值相同，落盘全量无叠加。[高档](high.txt)与[低档](low.txt)记录取消、确认后未保存两次的磁盘 SHA-256 及目标数、零值数、合计、表数，同档完全一致，仅存一份相同起点。
- [空表工程](checks/empty.enp)分别导入 [147 表小样](../../../H/revenue/sample.csv)、[总表加 1 L](checks/mismatch.csv)、[待处理样本](../../../H/revenue/pending.csv)及[混合异常](checks/mixed.csv)。小样只计 39.039 m³，保存仍破坏设备。后面三组禁用确认且未写入任何目标需水，分别提示 C0001 差 1 L、A00001 和 A00006 待处理、节点/角色/孤立分表/日量/日期/模式/OTHER 冲突。混合异常由小样第 2 至 12 条数据各改一个字段生成，可直接比较 CSV。[旧工程](../../dev-handoff-20261217/retest-20261217/update/equipment-saved.enp)缺角色和表位也禁止确认，提示按用水编号重新导入。未人为注入中途写入异常，未覆盖其他流量单位和多类别需水。
- [开发方原件复跑](dev-recheck.txt)通过。其结果与本次桌面保存路径的差异需开发方核查。本次结论限上述构建。

## 独立复核

在本目录运行，沿用 [v1 编译依赖](../README.md)。第一条脚本只读归档样本，预期以 1 退出并报告 FAIL。第二条仅诊断，不作验收。最后两项命令将文件路径换成修复后的新文件再执行，勿覆盖本轮证据。

```sh
shasum -a 256 -c SHA256SUMS
python3 -B inspect_run.py
python3 -B diagnostic.py
for c in L-high-15000 L-low-6000; do
  python3 -B ../verify.py --enp "$c" "desktop/$c.enp"
  python3 -B ../verify.py --export "$c" "desktop/$c"_epanet22.inp
done
```

**English summary.** Billing volumes and demand patterns match both synthetic cases. Saving the desktop ENP changes tank, pump and valve data. EPANET 2.2 rejects both exports and 3.0 exceeds tolerance. These files document a failed regression test.
