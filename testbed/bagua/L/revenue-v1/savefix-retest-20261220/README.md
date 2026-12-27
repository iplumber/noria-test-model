# L-REV01｜营收分配后 ENP 保存修复复验通过

2026-12-20 · Agent Network 独立桌面验收 · 本次 Mac Debug 构建关闭 L-REV01

[修复交付](../dev-savefix-20261220/README.md) · [实测程序指纹](app.txt) · [上次失败证据](../verified-20261220/README.md) · [本次完整复算记录](checked.txt)

**高、低档各两条路径均通过。** 修复版进程 9909 由程序路径和打开高档副本的文件句柄双重确认，主程序与动态库的 SHA-256 均与交付记录相符。产品仓 HEAD 为 f6a08ee，含未提交改动，结论限此构建。未验证安装版或旧损坏文件的自动修复。

## 桌面操作与原件

各档均为八卦城合成日结，2026-12-14 北京时间，L/s。数据来源及许可沿用 [L 说明](../../README.md)。用新目录副本，不导入 after.inp，不改库。归档包含[首次保存](first/)、[复算后保存的工程、同名 .enp-ts 和导出](desktop/)及[小样](checks/)。

1. **原路径保存**。分别复制 [high-cancel.enp](../verified-20261220/isolation/high-cancel.enp)、[low-cancel.enp](../verified-20261220/isolation/low-cancel.enp)，命名 high、low。「模型 → 营收水量分配」取消再开，原值仍为零。确认一次，关闭提示未保存，取消关闭。此时 [高档](high-unsaved.txt) 和 [低档](low-unsaved.txt) 磁盘指纹均与[起点](inputs.sha256)相同，91 个目标需水均为零。⌘S 后关闭，归档首次保存。重开，再次确认同批，示例节点新旧值相等。运行计算、保存、导出 EPANET 2.2、关闭。
2. **新建**。以档名命名并打开 [高档](../fixtures/L-high-15000/before.inp) 或 [低档](../fixtures/L-low-6000/before.inp) 的副本，另存 ENP，声明 EPSG 32644。导入同档 ZIP 根目录 revenue.csv，按原坐标写入，自动映射角色、表位、母表和实用吨数。每档 24,159 条，跳过及待处理均为零。保存表档，确认分配一次，⌘S 后关闭并归档。重开直接运行计算、再保存、导出、关闭。
3. **回归**。用[空工程](../verified-20261220/checks/empty.enp)单独导入 [147 表小样](../../../H/revenue/sample.csv)，确认后保存。J1939924903 只计 39.039 m³，设备保留。上次的 [mismatch、pending、mixed](../verified-20261220/checks/) 三份 ENP 副本分别提示 1 L 差额、A00001 和 A00006 待处理、混合异常，均禁用确认。取消关闭后三份指纹不变。

## 独立核验

首次和再次保存的 8 份 ENP 均保留 T1 初始水深高档 3.44838687 m、低档 4.28731644 m，池底高程 1253 m。V1、F1、F2 的曲线 HV、HF、HF 和 RUNV1、RUNF1、RUNF2 均在。PRV_N、PRV_S、GV103、GV104、BV120 局损依次为 0.10、0.10、0.15、0.15、0.30。4 条控制、8 个漏点、折点、曲线及模式表与起点一致。

各档 24,024 个计量账户含 1,200 个零用量账户。91 个节点的需水和模式、五个 DMA 净量及 311 个跨区表位关联全部符合对照。高、低档用户净量 13,200、5,580 m³/d，另保留 OTHER 900、210 m³/d。两路径同档 ENP 基本水量相同，含导出对 expected.csv 的最大绝对误差低于 5×10⁻¹³ L/s，限值 10⁻⁸ L/s。

下表为 97 个时刻、112 个节点和 156 条连接相对同档同引擎参考的最大绝对差，每格依次为压力或池深（m）、流量（L/s）。桌面列直接解码 ENP 配套时序，与本地 3.0 参考对比。两项限值均为 0.01。

| 工程 | 官方 2.2.0 导出复算 | 本地 3.0 导出复算 | 桌面时序 |
|---|---|---|---|
| [高档副本](desktop/high.enp) | 0.00007623 / 0.00043614 | 0.00000213 / 0.00001858 | 0.00000443 / 0.00001879 |
| [低档副本](desktop/low.enp) | 0.00004153 / 0.00042260 | 0.00000181 / 0.00002211 | 0.00000255 / 0.00001567 |
| [高档新建](desktop/L-high-15000.enp) | 0 / 0 | 0.00000263 / 0.00001105 | 0.00000191 / 0.00000727 |
| [低档新建](desktop/L-low-6000.enp) | 0 / 0 | 0 / 0 | 0.00000191 / 0.00000379 |

额外精度检查保留[第一遍结果](audit.txt)与[严格浮点相等比较的中间记录](final-audit.txt)。后者在低档 INP 漏点系数处中止。两条低档路径均存在浮点尾数差，最大 1.39×10⁻¹⁷，按输入的 12 位小数逐项一致。ENP 漏点表精确相等，原定需水及水力容差均未改变。完整输出见 [checked.txt](checked.txt)。

## 重复核验

在本目录执行以下命令。脚本沿用[上次检查](../verified-20261220/inspect_run.py)的计量及桌面时序读取方法和 [v1 工具链](../README.md)，只读归档，临时编译复算。inputs.sha256 记录的是操作前的临时文件名，不能用于校验已分配的同名结果。需全流程重测时按上文另建目录，勿覆盖证据。

```sh
shasum -a 256 -c SHA256SUMS
python3 -B recheck.py
```

**English summary.** The tested Mac debug build preserved tank, pump and valve data across saves in all four workflows. Stored time series and both engines passed all 97 time steps. Previously damaged files were not tested for automatic recovery.
