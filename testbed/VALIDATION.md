# 接管检查与复算

2026-12-27 [L 第三轮复验与重放命令](bagua/L/desktop-retest-20261227/README.md)。B、E 及六组联合验收通过。上轮四条 FAIL 已在新构建消除，原始档案保留。

2026-12-21 [八卦城 L 原生导入复验步骤、双引擎结果与控制持久化检查](bagua/L/desktop-retest-20261221/README.md)已归档。复算可重放，当时四条 FAIL 对应 L1 两档的两个引擎。

## 第一步：首次接手仅做只读检查

同一台 Mac，使用已有目录。在终端逐项运行；不要执行构建、安装、下载或 `--write`。`-B` 禁止写 Python 字节码。

```sh
cd /Users/iamxp/xcode-cursor/testModel/testbed
pwd -P
git --no-optional-locks -C .. status --short -- testbed
git --no-optional-locks -C ../../epanet3-macos-ios status --short
shasum -a 256 -c HANDOVER-20261217.sha256
unzip -tq bagua/L/L-low-6000.zip
unzip -tq bagua/L/L-high-15000.zip
python3 -B bagua/AB/release.py --verify
```

预期：10 个[关键文件](HANDOVER-20261217.sha256)均 OK，两份 L 无 CRC 错误，AB 显示 12 topics / 30 packages 且哈希通过。再确认 `bagua/N` 中 12 个 INP、`xiaoguwei` 中 3 个 X1 INP、K 的两种坐标目录和 H 业务表存在。只读校验不等于全网复算。指纹是交接时抽样，不是整个仓库备份；以后有新版本先对照变更记录，不直接恢复旧文件。

首次报告到此为止。工具打不开目录、库不存在、工作副本不同、包损坏应分开报告。缺文件不要从答案或其他档拼补。

## 第二步：用户确认接手后按任务复验

交出时系统 Python 3.9.6、Xcode 命令行工具。脚本从相邻 `epanet3-macos-ios/scripts` 导入模块，并链接 `EPANET3App/build/epanet22-official-reference/<本机架构>/libepanet22-official.a` 和 `EPANET3App/.build/debug/libEPANET3.a`。仅保留 `testbed/` 无法完整复建。库缺失或源码已变时，先与 Mac 开发方协调，参照[两库构建说明](research/valves/README.md)；不要把旧二进制说成新源码结果。

下列各行从 `testModel/testbed` 独立运行，按需选用。先读各目录 README，尤其是历史差异脚本。默认核验不应给生成脚本增加写入参数。

```sh
(cd bagua/H && python3 -B test_ledger.py)
(cd bagua/H && python3 -B revenue.py)
(cd bagua/I && python3 -B build.py)
(cd bagua/J && python3 -B build.py)
(cd bagua/K && python3 -B build.py)
(cd bagua/L && python3 -B project.py)
(cd bagua/M && python3 -B check.py)
(cd bagua/N && python3 -B events.py)
(cd xiaoguwei && python3 -B model.py)
(cd bagua/AB && python3 -B release.py)
```

- L 默认在临时目录解包，Swift 读取 9 层，抄表还原再执行双引擎。AB 全量校验需几分钟，含 30 包导入、124 条引擎记录与 282 个生成成果。`--verify` 只查清单。两者未模拟用户点击和数据库保存。
- X1 的 `model.py` 需要 networkx 3.2.1。交出时曾用 `PYTHONPATH=/tmp/noria-xgw-20261216 python3 -B model.py`，临时目录随时可能消失，确认来源后使用，长期建议隔离环境。仅 `prepare.py` 重建地理资料需要 pyproj 3.6.1、Pillow、原始 OSM 和联网读取 DSM；它可写文件，不是例行核验命令。
- A～G 详见 [速查](bagua/QUICKSTART.md) 及各版说明。**不要用 `bagua/build.py` 当只读检查**，它会覆盖原 A。V001/V002 现阶段不跑修复或发布流程。
- 常规双引擎比较线：压力/水深差 <0.01 m、流量差 <0.01 L/s、流速差 <0.001 m/s；另核逐点连续性、分区净量、泵池日平衡和控制。日闭合、事件、临界值和判分以具体算例规定为准，不能以两引擎一致代替物理正确。
