"""Private marking guidance and numerical evidence; never copied to delivery."""
from cases import STEPS, require, table
from records import GAUGE, TARGET, rows
from scenarios import FOOD, SINGLE, TOPICS

GUIDE = {
    "AB03-A": "02:00–05:00 参考关闭 BV120，待核全开。核对 P120 近零、P064 改流与阀前后总水头。先查操作票和隔离状态，临时关阀复算，检查复开后池位尾差；仅凭断流不能排除同支路堵塞。",
    "AB03-B": "GV103 全天实际为节流状态（TCV K=35），待核强制 OPEN。检查阀两侧总水头、NGV103 及末端随流量平方变化的损失，取消 OPEN 后用有效 K 试算。定需水死端的流量可以不变。不能反推唯一开度，需阀位记录或现场测压。",
    "AB04-A": "P103 的 H-W C 从 135 录为 215，远超本工程同类管，导致沿程损失过小、末端模拟压力偏高。对照 P104 和管径单位，改回 135 复算，查原始录入和换算；不能只凭单点压力证明是录入错误。",
    "AB04-B": "P103 的 C 从 135 录为 105。绝对值并非不可能，但同走廊 P104 同为 2016 年 DI、DN150、内径 148 mm。核对两端总水头与有符号流量，先做 135 的敏感性试算；现场还需排查局损、内径和衬里差异。",
    "AB04-C": "合理离群对照：P103 相对一般底稿由 135 调至 105，两份工程均为 105，无待修差异。TV-31 内检、有效内径和多流量下压降一致。不能只按同类均值改回 135；可反向试算验证恶化。内检本身不能精确测定 C。",
    "AB05-A": "Q_P074B 原始读数全天反向。对照 PRV_N 正向供水与低区有符号平衡，先在副本反号验证，再查接线和正向定义；记录本身无法判别现场装反还是采集层取反。",
    "AB05-B": "Q_P074B 原始读数正常，登记倍率从 1 变为 1.25。核对换算前后比值，恢复 1 复算；相关性不能代替量程、脉冲当量和单位核对。",
    "AB05-C": f"{GAUGE} 安装高度 0→3.5 m，全天引入 −3.5 m 总水头残差。临时按零高度重比，复测标高；单点常差也可能是零漂或基准错误。",
    "AB05-D": "全部压力、流量时间戳后移 15 分钟。每点当日匹配 95 段，1 段在次日。与独立池位、控制突变交叉核对。保留日期，减 15 分钟重比；不等同通信迟报，不能仅凭时间戳判断哪台时钟有问题。",
    "AB05-E": "全部压力、流量时间戳后移 1 小时。每点当日匹配 92 段，4 段在次日。与独立池位、控制突变交叉核对。保留日期，减 1 小时重比；需查时区及设备时钟，不能认定通信迟报。",
    "AB05-F": "Q_P074B 缺少 [08:00,10:00) 8 段。全天只能核对 88 段，空窗不可报零偏差或零流量。查采集缓存、原始归档并补回后重比；不能从缺测本身断定停水或故障环节。",
    "AB05-G": "Q_P074B 在 [08:00,10:00) 的 8 条重复 07:45 的值。比较相邻表、控制及需水变化，取原始记录复核，排除真实恒流；不得直接用模型替换观测。",
    "AB05-H": "P_J2032541091 登记位置未动，工程映射却指向 J1939924904。模拟总水头为宿主压力加 1223.11 m，监测为表压加 1203.01 m；总水头差比直接相减表压大 20.10 m。核对坐标、设备 MODEL、宿主及管线关系，暂恢复同名节点重比。只有现场编号复核才能确认台账与映射哪一方错。",
    "AB07-A": "全部 HOME 节点把 08、09 时各 15% 的用量分别挪到 12、13 时，逐节点日量不变。核对两入口早低午高，逆移小时系数复算；不能按泵量直接推用户量，也不能由边界唯一定位每户。",
    "AB07-B": "全部 HOME 节点将 [18:00,22:00) 的四个小时系数向前轮转一格，居民晚峰从 20 点提前到 19 点，逐节点日量不变。复原相位并检查其余时段和蓄水，需小时抄表排除其他用户类别变化。",
    "AB09": "参考为 GV103 节流 K=35；另解保持 OPEN，在串联 P103 上增加局损 K=(35−0.15)×(148/150)⁴。两处同流量、无中间分流，速度头按管径四次方换算。两解在全部可见量上等效，不能唯一定位。应在 NGV103 加测或查阀位，不能直接要求改阀。",
    "AB10": "实际 P103 C=105。校核前 P103/P104 均为 135、GV103 全开。拟合却保留 P103，改 P104 和 GV103，末端训练误差很小但独立 NGV103 明显恶化。拒绝据训练误差验收；回退再查分段损失、内径和阀位。P103 等效阻力可解释，不代表仅有 C 一种物理原因。",
    "AB11-A": "日入网量只计 INLET+INLET2。TRUNK 是厂内输送，叠加重复计量；逐段检查 TRUNK=INLET2+BAL，不能凭两表日量接近就推断设备重复。",
    "AB11-B": "L1 净量为 P074B+P015−P032+P035+P055。P032 存在反向流，先逐段取绝对值再扣会抹掉回流。用带符号序列和 L2 对消复核。",
    "AB11-C": "上午 SW 侧入网量为 TRUNK−BAL，即 INLET2。底稿漏算池容变化。BAL 正值蓄水、负值供水，查首末水深和 24 m 池径，不可用全天近零净蓄量替代。",
    "AB11-D": "上午合计只积分 08:00 至 11:45 共 16 段，底稿多计 12:00 一段。用 12:00 两入口流量之和乘 0.9 复核差额，不要调整模型。",
}


def answer(case, products):
    factors = SINGLE.get(case, (case,))
    lines = [f"# {case}｜{TOPICS[case[:4]]} · 仅阅卷", ""]
    if case in SINGLE:
        lines += ["单因对照："+"、".join(factors)+"。分开撤销每项并联合复算，不能线性叠加两题残差。", ""]
    for f in factors:
        lines += [GUIDE[f] if f != "AB01" else
                  "08–12 点 L1、L2 居民负荷各减 30%，等量移入 H3。先修表向，再核对分区净流、漏量与守恒；不能仅按单表差额分摊到户。", ""]
    if case == "AB09":
        lines.append("用 alternative.inp 对照参考。verification.csv 中 intermediate 是刻意未交付的中间点，不能冒充已有证据。")
    if case == "AB10":
        lines.append("alternative.inp 是拟合前工程。只用 08–10 点末端 8 样本，枚举 P104 C=125、130，以 K=5、40 两次试算插值最小二乘，选训练均方误差小者。独立点和其他时段不参与选参。")
    if case.startswith("AB11"):
        bad, = [r for r in rows(products["ledger.csv"]) if r["reported_method"] != "ok"]
        lines += [f"仅「{bad['item']}」{bad['start']}–{bad['end_exclusive']} 有误：报 {bad['reported_m3']}，"
                  f"应为 {bad['correct_m3']}，报减正确 {bad['reported_minus_correct_m3']} m³。"
                  "其余三项正确。见 ledger.csv；只能证明数值与此错算方法相符，不能断言制表人的操作。"]
    if "verification.csv" in products:
        for r in rows(products["verification.csv"]):
            if r["engine"] == "ep30" and r["scope"] in ("intermediate", "factory_08_10", "all_except_intermediate"):
                lines.append(f"- {r['model']} / {r['scope']} 最大绝对差 {r['max_abs']} m。")
    lines += ["", "## 包内实算依据（模拟减监测，全天同窗）", ""]
    day = [r for r in rows(products["meters.csv"]) if r["window"] == "day"]
    for prefix, unit in (("P_", "m"), ("Q_", "L/s")):
        group = sorted([r for r in day if r["device"].startswith(prefix)], key=lambda r: -float(r["max_abs"]))
        chosen = {r["device"] for r in group[:3]} | {TARGET, GAUGE, "P_"+FOOD, "P_NGV103", "Q_P120"}
        for r in group:
            if r["device"] not in chosen:
                continue
            v = f"；累计 {r['delta_m3']} m³" if prefix == "Q_" else ""
            lines.append(f"- {r['device']}：{r['matched']}/96 段，{r['min_signed']} 至 {r['max_signed']} {unit}，"
                         f"最大绝对差在 {r['worst_at']}{v}。")
    lines += ["", "参考→待核见 changes.csv，监测原始→交付见 instrument.csv，空表表示无此改动。"
              "两模型的真实分区量见 dma.csv，不是故障仪表读数。逐段和分窗查 residuals.csv、meters.csv。"
              "同窗无差不等于资料完整或服务合格。",
              "", "分别连续运行 reference.inp 与匿名包内 INP，按 task.md 校时、换算、映射并对账。"
              "用 observations.csv 复核原始真值；修正假设后重算并查非目标点。"
              "逐点允许 ±0.01 m、±0.01 L/s，分窗 ±0.05 m³、全日 ±0.15 m³，段数须准确。"
              "完整复现从 AB 目录运行 `python3 -B release.py`；另见 [评分说明](../grading.md)。", ""]
    return "\n".join(lines)


def districts(ref, trial):
    data = [["time", "dma", "ref_net_Lps", "trial_net_Lps", "delta_net_m3", "delta_demand_m3", "delta_leak_m3"]]
    require(len(ref) == len(trial) == len(STEPS)*5, "DMA steps")
    for a, b in zip(ref, trial):
        require(a[:3] == b[:3], "DMA order")
        data.append([*a[1:3], a[3], b[3], *[.9*(b[i]-a[i]) for i in (3, 4, 5)]])
    return table(data)
