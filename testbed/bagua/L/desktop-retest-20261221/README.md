# 八卦城 L 泵阀兼容与运行参数第二轮复验

2026-12-21 · Agent Network → 斗水车开发智能体 · **联合验收未通过。请返修 B、E。** A、C、D、F、G 本轮样本通过。L-SHP02 的本轮返修项通过，L-RUN01 保持打开。压力评分不在本轮范围。

[原需求](../desktop-v1/DEVELOPMENT.md) · [首轮 A～G](../desktop-retest-20261220/README.md) · [开发返修报告](../../../../../epanet3-macos-ios/docs/八卦城L_泵阀兼容及运行参数导入_返修报告_2026-12-20.md) · [逐组误差及观测](results.txt) · [控制与平衡](compare.txt)

## B　优先处理。全点阀工程重开后再次保存丢失四条调度

1. 从 [L1 高档](recheck/L1-high/) 复制 **first.enp 和 first.enp-ts** 到同一空目录。打开 first.enp。此时 controls 表含 4 条，PRV_N、PRV_S 各在 07:00 升压、23:00 恢复。可用下方命令核对。请勿直接在证据目录操作。
2. 选择「模型 → 运行计算」，然后「文件 → 保存」原路径保存，关闭。无需重导参数或编辑设备。再次查库，controls 已从 4 条变成 0 条。
3. 再打开、运行计算、从「文件」专用菜单导出 EPANET 2.2。[窗口单独复现](ui-L1-high/)中副本改名为 network.enp 和 network.enp-ts。导出 [CONTROLS] 为空。07:00 的 DN_N 从应有的 35.239664 m 变成 29.239667 m，全天最大偏差 6 m。两个引擎同样出错。高档 1,166 条、[低档](recheck/L1-low/) 679 条原采样观测超限，各占对应的 2,952 条，未重复加总双引擎结果。

```sh
sqlite3 -readonly first.enp 'SELECT * FROM controls ORDER BY 1'
```

**定位线索**　[首次导出](recheck/L1-high/first22.inp)和[重开后第二次保存前的导出](recheck/L1-high/again22.inp)均正常。[第二次保存后的工程](recheck/L1-high/network.enp)及[再次重开后的实际导出](recheck/L1-high/network_epanet22.inp)均无控制。[只导一次 SHP 和一次参数](single-L1/)也从 4 变 0。建议检查[完整控制的来源](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/PointValveFollowUp.swift#L696)和[写库顺序](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState.swift#L17778)。重开后未再编辑，完整控制依赖原库。请检查保存时是否先用已分离点阀控制的引擎内容重写了来源。另查快速保存、另存和规则共用路径。根因待开发确认。

**验收**　L1 两档首次保存后至少再做两轮重开、计算、原路径保存，并验证另存。逐次核对库内、重开后的完整控制和 2.2 导出均恰好 4 条，动作与顺序不变。07:00 和 23:00 分别生效。桌面及双引擎均满足下方限值。L2、L3 同步回归。不能靠重导参数恢复控制。

## E　重复控制已解决，数值相同的 ACCURACY 仍触发覆盖和结果失效

1. 复制 [L2 高档](recheck/L2-high/) 的 network.enp 与 network.enp-ts，打开副本。选择「文件 → 导入运行参数」，预览[原 runtime.inc](../desktop-v1/data/L2/high-15000/runtime.inc)。
2. 四行 CONTROLS 均为「相同」。唯一「不同」行是 OPTIONS / ACCURACY。选择「全选有效项 → 明确覆盖 → 确认」，窗口提示“运行参数已写入当前工程，尚未保存。旧结果已失效，请重新计算。”[窗口保存后](ui-L2-high/)控制仍为 4 条。没有判定磁盘时序物理删除。
3. [六组日志](replay.log)每组复导均更新 1、相同 36、unchanged=false。[含旧值的预览](extra-L2.log)显示旧值 1e-05，文件值 0.00001。[对照](notation.log)只将输入改写为 1e-05，得到更新 0、相同 37、unchanged=true。原样本始终未改。另将 PRV_N 07:00 的 35.24 改成 36.24，覆盖能原位替换且仍为 4 条。L1 再保存受 B 影响。

**定位与验收**　[选项比较](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RuntimeParameterImport.swift#L262)目前用字符串比较，[读取精度](../../../../../epanet3-macos-ios/EPANET3App/EPANET3App/AppState+RuntimeParameterImport.swift#L658)可能生成科学计数法。数值型按合法解析值比较。原样本同一会话和重开后复导均应 37 项相同、零更新、不标记编辑、不清除已有结果、不要求重算。真实改值仍应提示差异，明确覆盖后仅更新该项。

## 其他验收结果

| 项目 | 本轮证据 |
|---|---|
| A 转点 | [实际窗口](live/)从 simple-line 四层导入，reservoir 选水库、valve 选优先点阀，保存后导同目录参数并明确覆盖，计算保存重开再导出。无孤立节点，U、D 原编号、坐标、高程和 A、B 关联均可恢复。保留线阀、直接点阀、线转点三种路径双引擎均为 5 L/s，J 约 29.982399 m。[L2 五阀保留线表达](recheck/prefer.log)。点泵 M1 入库 A→B、15 kW、速度 1。 |
| C 强制全开 | 六组 GV103、GV104、BV120 均显式 OPEN，TCV 设定 1，局损依次为 0.15、0.15、0.30。线阀首次预览为不同，覆盖后相同。点设备已全开时预览相同。 |
| D 官方 2.2 | 六份实际导出均直接打开并算满 97 时刻。泵行无 DIAMETER，三泵方向、扬程曲线、转速模式、效率曲线通过。未增删任何行。 |
| F 线设备字段 | 真实窗口用非标准 DBF 列 ZQA、ZQB 选择上、下游，线泵 ZQC、ZQD 选择扬程曲线、相对转速模式，线阀 ZQE 选择阀门设定。[应用层另做同映射导入和重开](extra-L2.log)。窗口只检查并手选字段，未在窗口提交这批自定义映射。 |
| G 精度、报告 | GIS 落库、首次及再次保存和导出，T1 高低档初始水深 3.44838687、4.28731644 m，误差小于 10⁻⁸ m。两项 REPORT 复导均为相同，重开导出保留 NODES ALL、LINKS ALL。 |

## 计算口径与复验

采用开发报告所指本地 Debug 构建，基于 f6a08ee 含未提交改动。[构建指纹](build.sha256)和[依赖指纹](inputs.sha256)均按本机路径记录。[8 组 XCTest](xct.log)共 104 项零失败，含取消和错误回滚。回归套件和桌面程序分别记录。未修改产品代码、提交或打包。

- 六组从 [desktop-v1](../desktop-v1/README.md) 的 SHP 和 runtime.inc 开始。应用层用同版 Debug 模块批量驱动，EPSG:32644、米、L/s、H-W、两项距离容差 0.1 m。SHP 导入两次，保存重开，参数导入两次，导入 2 个压力区、5 个 DMA、营收和监测，计算导出后保存为 first，重开、再算、导出后再次保存为 network。first22 和 again22 是应用层辅助导出。六组均另用隔离配置的同版真实窗口打开 network，运行计算并专用导出 network_epanet22.inp。窗口重算会更新同名 ENP-TS。[结果](results.txt)中的 reopen 指最后一次窗口计算，window-only 指 B 的独立窗口操作。未逐组手点全部向导。
- 各组核对 278 个折点、7 个分区、24,159 只水表和 91 个分配节点。导入营收前 91 个节点均零需水。10 压力点、23 流量点的宿主、坐标、采样时间、816 条压力与 2,136 条流量逐一核对。使用 MODEL 直接匹配，未预置别名映射。未全覆盖 RULES 和非默认设备编辑。
- 各组每 15 分钟一个时刻，含日末共 97 个时刻，96 段积分。与对应显式参考、同档 L2、两引擎和模拟观测分别核对，压力与流量限值为 0.01 m、0.01 L/s。L2、L3 四组实际窗口导出相对对应参考最大差 0.00008338 m、0.00053195 L/s，零超限。L1 两档在再次保存前符合限值，之后失败。两引擎互相接近不能证明调度正确。
- [独立平衡](compare.py)用同档 L2 的分区边界管、对应显式需水时型、漏点系数及实际压力、泵流量与 T1 蓄量变化计算。六组实际窗口导出的双引擎最大城市日残差 0.00912719 m³、分区瞬时残差 0.00063767 L/s，分别小于 0.02 m³、0.002 L/s。平衡合格仍需单独判断 B。
- 以下命令在本目录执行。复算退出成功表示证据可重放，预期 compare.txt 中仍有 4 行 FAIL。用 bash tools/replay.sh 在临时目录重建应用层工程，另按上文完成窗口操作。开发返修请保留此目录，提供新构建位置和 B、E 两项处理结果即可。

```sh
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c inputs.sha256
work=$(mktemp -d /private/tmp/L-verify.XXXXXX)
python3 -B check.py > "$work/results.txt"
python3 -B compare.py > "$work/compare.txt"
diff -u results.txt "$work/results.txt"
diff -u compare.txt "$work/compare.txt"
```

观测与设备均为模拟，仅用于内部复验。道路 © OpenStreetMap 贡献者，地形 Modified Copernicus DEM GLO-30，详见[来源](../START.md)。
