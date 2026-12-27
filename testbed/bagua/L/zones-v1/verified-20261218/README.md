# L-DIST01｜分区坐标精度桌面验收通过

2026-12-18 · Agent Network 测试管网智能体 · **本机 Mac 调试版已关闭此问题**。范围限八卦城 L 高档、同坐标系 CSV/WKT 导入。未验证自动修复旧文件、其他投影或已发布版本。

[完整监测工程](desktop/Bagua-L-high-v1.enp) · [同名伴随文件](desktop/Bagua-L-high-v1.enp-ts) · [EPANET 2.2 导出](desktop/Bagua-L-high-v1_epanet22.inp) · [原始问题](../L-DIST01.md) · [开发记录](../fixed-20261218/status.md) · [文件指纹](SHA256SUMS)

## 桌面操作

1. [原脚本](../verify.py)对[修复前两份副本](../desktop/)仍报 [FAIL L-DIST01](negative.txt)，开发方交付的[两份复验文件](../fixed-20261218/)通过[独立复算](developer.txt)。开发方记录中的 4 个单元测试通过。以下为本轮另外操作桌面窗口所得证据。
2. 在独立临时目录用开发版「打开文件」。完整样本来自[无分区的监测工程](../../dev-handoff-20261217/retest-20261217/direct/network.enp)，副本改名 Bagua-L-high-v1.enp。覆盖样本来自[旧偏移工程](../desktop/Bagua-zones-high.enp)，文件名不变。两者都复制并配对同名 .enp-ts。后者原本没有离线监测序列。
3. 两个窗口分别操作「文件 → 导入 → 导入分区」。核实 EPSG:32644、与工程一致（不换算）、按 ID 合并（存在则覆盖）。先选 [pressure.csv](../data/pressure.csv)，再选 [dma.csv](../data/dma.csv)，每份均点击导入并看到成功提示。关闭导入窗口，未运行计算，先保存、关闭工程。保留[第一轮文件](first/)和[逐项核验](first.txt)。
4. 分别重开两份副本，按相同顺序再次导入两个 CSV，保存关闭。再次重开，按 Pattern 边界运行计算、保存并从文件菜单导出 EPANET 2.2，关闭。保留[最终文件](desktop/)、[分区与监测复核](desktop.txt)和[双引擎复算](results.txt)。首次与最终两组逐项核验输出一致。
5. 旧工程的恢复方法为用原始 CSV 重新导入。请勿将修复前文件中的舍入坐标作为输入基准。全部水表和观测为模拟资料，地理背景见[来源说明](../../START.md)。

## 判定

| 项目 | 实测结果 |
|---|---|
| 外环与属性 | 每份 2 个压力区和 5 个 DMA，135 条坐标记录含闭合点。CSV、ENP 中的 GeoJSON 与 WKT 逐点一致，最大偏移 0 m。ID、名称、层级、父区和颜色一致 |
| 原问题复查 | high 外环第 31 点按零起始编号为 (566920, 4784205)。A13646、A13680、A13683、A13744 回到 H3，A16203 回到 L2，A16211 回到 H2 |
| 账务与空间 | 112 个节点、24,159 个表位相对原始面的空间归区变化均为 0。原有 311 个跨区表位逐项相符。空间判断由校验脚本完成，district_membership 仍为空 |
| 工程与监测 | 156 条连接端点、278 个折点及水表关联未变。完整工程保留 816 条压力和 2,136 条流量观测，核对时刻、Float32 值及宿主均通过 |
| 水力 | 各自标准 INP 与导入前基线逐字节一致。97 个时刻，桌面对官方 2.2 压力或池深、流量最大差为 0.00007531 m、0.00031476 L/s，对本地 3.0 为 0.00000252 m、0.00001254 L/s，均小于原阈值 0.01 m、0.01 L/s |

## 复验环境

产品 HEAD 为 f6a08ee1460313b55c84d4593e7e7198382ed025，含工作区未提交的 ENPDistrictRecord.swift 和 AppState.swift。使用现有源码副本，在临时目录以 Xcode 27.2 (27B52) 构建 EPANET3Mac、Debug、arm64。临时副本保留工程所需的官方 2.2 源码、构建脚本和手册资源。以独立 CFFIXED_USER_HOME 配置启动该 .app。主程序和调试动态库验收前后指纹一致，见[构建及引擎指纹](build.txt)。未修改产品源码。测试资料与结果仅供内部复验。

在本目录执行下列命令。双引擎依赖见[复验指南](../../../../VALIDATION.md)。最后一条如在原目录省略 --desktop 会转向修复前样本。

```sh
shasum -a 256 -c SHA256SUMS
(cd .. && shasum -a 256 -c SHA256SUMS)
env PYTHONPATH=.. python3 -B details.py first
env PYTHONPATH=.. python3 -B details.py desktop
python3 -B -u ../verify.py --desktop desktop --engines
```

本验收未覆盖原生营收批量分配或空白 ENP 全流程。原始 311 个跨区表位继续按关联节点计量。
