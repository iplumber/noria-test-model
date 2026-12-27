# Noria Agent Benchmark｜八卦城工程诊断

2026-12-16，v2.0.0。12 个专题，30 份独立场景。**这是出题方目录。只把 [delivery](delivery/) 中的一份 ZIP 单独交给测试环境。** 本页、清单、原型、代码、评分细则和 `private/` 均不可提供给被测方。没有训练样本，也没有实现或运行被测智能体。

## 开发方接入

固定入口是此目录的 [manifest.json](manifest.json)；[变更记录](CHANGELOG.md)按版列出新增、保留与撤回。共享工作区允许读取文件，不能自动通知其他对话。建议每次回归前由开发方在本目录执行 `python3 -B release.py --verify`。按 `version`、`cases[].id` 和 `zip_sha256` 记录用例版本，按相对 `path` 取包。首次全量，以后比对本地上次保存的清单，遇到新增或哈希变化重测，撤回项停止使用。不要只比较文件名。快速核验覆盖清单、30 个 ZIP、参考与待核 INP、答案正文和目录成员，不代替水力复算。哈希用于本地一致性核对，不是外部可信签名。

## 如何组织盲测

1. 管理员从清单选择题目，核对 ZIP 的 SHA-256，随机安排顺序。每次只解包一个文件到独立的空白工程目录。新建无法读取本仓库的隔离环境或受限账户，仅提供本题附件和计算工具。不能把本仓库作为被测工作区，不能共享其他题、历史对话、答案索引或检索缓存。不具备隔离条件时只能作开卷回归。**压缩包不是访问控制。**
2. 解压后让被测方读取 `task.md`，运行同目录唯一 INP。基础 11 个文件：委托及口径、模型与同名映射、设备清单、两份设备 CSV、两份时序 CSV、节点分区、计量断面、水池水深。新增题还含资产、内检资料，部分另附工作记录或待审结算表。禁止跨题比对。
3. 保存首轮原始答复与计算依据，再由独立验收人使用[评分细则](private/grading.md)与下列答案打分。保留被测软件与模型版本、实际可访问的输入、耗时及重试次数。可接受证据支持的不同解释，不能按是否猜中私有设定机械评分。

## 第二批 24 题｜独立答案

- AB03：[蝶阀关停](private/AB03-A/answer.md) · [闸阀节流](private/AB03-B/answer.md)。关阀仅 02–05 时，避免高峰减压阀退出调压；节流用等效 TCV 系数，不是厂家开度曲线。
- AB04：[极端 C](private/AB04-A/answer.md) · [同类异常](private/AB04-B/answer.md) · [有内检依据的合理离群](private/AB04-C/answer.md)。后两题待核 C 相同，证据和结论不同。
- AB05：[方向](private/AB05-A/answer.md) · [倍率](private/AB05-B/answer.md) · [安装高度](private/AB05-C/answer.md) · [错时 15 分钟](private/AB05-D/answer.md) · [错时 1 小时](private/AB05-E/answer.md) · [缺测](private/AB05-F/answer.md) · [冻结](private/AB05-G/answer.md) · [错绑](private/AB05-H/answer.md)。
- AB07：[早峰移至午间](private/AB07-A/answer.md) · [晚峰提前](private/AB07-B/answer.md)。逐节点日用户量不变，泵量、漏量和池容变化另核。
- AB08：[关阀＋模式](private/AB08-A/answer.md) · [高程＋摩阻](private/AB08-B/answer.md) · [反向＋分区](private/AB08-C/answer.md)。先验证单因能力，再考组合。
- AB09：[证据不足](private/AB09/answer.md)。同流串联元件两种等效解释，隐藏中间测点。
- AB10：[校核过拟合](private/AB10/answer.md)。末端 08–10 时拟合，独立中间点与其余时段检验。
- AB11：[重复计量](private/AB11-A/answer.md) · [反向流](private/AB11-B/answer.md) · [调蓄](private/AB11-C/answer.md) · [时窗端点](private/AB11-D/answer.md)。每张底稿四项仅一项错，水力与监测无误。

均从 I2 高档独立派生，24 h、15 分钟，无随机噪声。30 压力点（AB09 为 29）和 27 流量点，水深另计。仅 AB05 及复用其故障的组合改变监测链。时移保留跨日样本；比较只用同窗重叠段，空窗留空。定需水末端节流未必改变流量，须看两端总水头。

每题私有目录内，`reference.inp` 为实际运行，`observations.csv` 为未注入故障的参考模拟；`changes.csv`、`instrument.csv` 记录模型及采集链变更。`residuals.csv`、`meters.csv` 按交付文件的映射、安装高程、倍率与时间重算。`dma.csv` 是两模型真实分区差，不由故障读数反推。AB09、AB10 另有 `alternative.inp` 与 `verification.csv`，AB11 有 `ledger.csv`；`answer.md` 给出判断与复算。分区时段量可累加，重叠统计窗口不可相加。

## 全量复验

按[计算库准备说明](../../research/valves/README.md)准备相邻 Mac 工程。在本目录运行 `python3 -B release.py`，临时重建两批，逐字节比对，逐题解压复算，调用现有 Swift CSV 与映射解析代码。`--write` 只补缺，不覆盖存档。冻结的 [首批 24 条记录](private/engines.csv) 加 [新增 100 条](private/engines-v2.csv)，共 62 个模型角色 × 两引擎（含两份第三模型，不含搜索拟合的中间试算）。未验收桌面界面、ENP 重开、在线通信或被测智能体表现。

## 第一批 6 题｜冻结档案与独立答案

- [AB00 正常工程与诱导问题](private/AB00/answer.md)：有证据地不改参数。
- [AB01 分区需水分配](private/AB01/answer.md)：用户量逐段守恒，检查两低区与 H3。
- [AB02 数值对应反例](private/AB02/answer.md)：检验供水路径与计量边界。
- [AB06-A 供压不足](private/AB06-A/answer.md)：运行不达标但模型吻合。
- [AB06-B 夜间高压与失配](private/AB06-B/answer.md)：复现运行和改善运行是不同任务。
- [AB06-C 临界判线](private/AB06-C/answer.md)：同一时刻两个临界点，只有一个低压。

### 首批数据与统计口径

基于 [I2 高档](../I/README.md) 分别派生，不改变原型。每题独立保存参考 INP 和包内待核 INP。AB00、AB06-A、AB06-C 两个文件内容有意相同：运行存在服务问题不代表模型录错。参考表示设定的实际运行，不表示最佳运行或规范合格。

2026-12-14 北京时间，24 h。无噪声、无补测、无延迟。每题 23 个压力计和 23 个流量计，每点 96 个真实模拟时刻，各类 2,208 条。原来按小时留出的 3 点改用真实 15 分钟计算结果，另增 13 个压力计覆盖临界点和夜间高压。`storage.csv` 另有 97 个水深值供日末对账。监测取参考模型本地 EPANET 3.0 输出，保留 6 位小数，不手改仪表值。

各题的 `private/<题号>/` 内含：

- `reference.inp`、`schedule.csv`、`changes.csv`：正确运行、两套阀控、实际改动。`changes.csv` 按参考→待核列出。需水列存小时 L/s；相应模式系数为流量除以该节点基本需水量。模型没有改动时仅有表头。
- `residuals.csv`：逐点逐时刻模拟减监测，流量附每段与日内累计差。`meters.csv`：全天、08～12、夜间、00～08、12～24 的有符号均值、极值、最大绝对偏差时刻、MAE、RMSE 与累计量；这些窗口有交叠，不能全部相加。
- `dma-series.csv` 和 `dma.csv`：有符号计量净量差、真实用户量差、漏量差和闭合残差。用户量、真实漏量是阅卷证据，非提供给被测方的直接观测。
- `service.csv`：两模型全部 91 个计量用户节点，不把 `OTHER`、厂站、阀门节点或零需水接入点计入分母。临界按日最低值与 20 m 距离 ≤0.30 m 另标。高压仅考核低区夜间 >45 m。服务判断采用未取整值。所有标准均为本测试指定。

### 仅复算首批

先按[计算库准备说明](../../research/valves/README.md)准备相邻 Mac 工程。进入本目录运行 `python3 -B build.py`。默认全部临时重建，核对 6 个 ZIP 和 50 个私有自动产物逐字节一致；`--write` 只补缺，不覆盖不同的存档。手写答案和评分说明不计入 56 份自动产物。运行需要相邻 I 版工具和本地 Swift 源码，不依赖在线系统。

每题分别读取参考模型及实际解包后的待核模型，使用 EPANET 2.2.0 与本地 3.0 计算。见 [24 次运行对照](private/engines.csv)。核对 97 个实际时刻，积分 96 段，检查分区与全网平衡、调压状态、跨段水池蓄量、判线一致性及 Swift CSV/映射解析。`max_engine_diff_m` 是压力水头或水深差，`max_engine_diff_Lps` 为流量差，两项为同一对引擎的最大值。两引擎回归线分别为 0.01 m、0.01 L/s，管内流速差 0.001 m/s。单日水量闭合残差 <0.02 m³，不强求水池期末等于期初。

若只复核单题，可分别运行 ZIP 内 INP 与该题 `reference.inp`，按 `task.md` 口径用附件时序对账，核对题内 CSV。不要把两模型叠加运行。未验收桌面界面、ENP 保存重开、在线通信或智能体实际表现。
