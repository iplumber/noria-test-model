"""Version 2 instructor definitions. All hydraulic inputs derive from the frozen I2 day."""
from collections import defaultdict
from math import sqrt
from statistics import mean

from cases import (EDGES, KIND, STEPS, USERS, Z, clock, demands, model,
                   render, require, run, sections, simulate, table)

TOPICS = {
    "AB00": "正常对照", "AB01": "分区错配", "AB02": "供水路径反例", "AB03": "阀态",
    "AB04": "摩阻参数", "AB05": "监测链", "AB06": "压力服务", "AB07": "日内用水模式",
    "AB08": "组合诊断", "AB09": "不可唯一辨识", "AB10": "校核过拟合", "AB11": "计量口径",
}
TOKENS = {
    "AB03": "3B1DE4ED 53CC1DE2", "AB04": "9BB8686F C53A6DE7 5188AD33",
    "AB05": "9B5BA423 32A222BD 50482B4A 7E0CA8E3 516CC880 EBEEF4F0 07CE51BE 8674E85D",
    "AB07": "E9689628 500406B5", "AB08": "CBD9F560 CB52C4F2 B3AA91E2",
    "AB09": "34A3C205", "AB10": "D235C972", "AB11": "A4C02F09 9B79CE88 2ED99DBC 13732B60",
}
NEW = {topic+("-"+chr(65+i) if " " in ids else ""): token
       for topic, ids in TOKENS.items() for i, token in enumerate(ids.split())}
SINGLE = {"AB08-A": ("AB03-A", "AB07-A"), "AB08-B": ("AB04-B", "AB05-C"),
          "AB08-C": ("AB01", "AB05-A")}
FOOD = "J2032541091"
MID = "S2032541091_9126027228_0"
FIT = [t for t in STEPS if 8*3600 <= t < 10*3600]
BASELINE = model("AB00", False)


def unique(rows, section, key):
    r, = [r for r in rows[section] if r[0] == key]
    return r


def input_text(closure=False, throttle=None, rough=None, phase=None, allocation=False, minor=None):
    rows = sections(model("AB01", True) if allocation else BASELINE)
    if closure:
        rows["[CONTROLS]"].extend([["LINK", "BV120", state, "AT", "TIME", stamp]
                                  for state, stamp in (("CLOSED", "2:00"), ("OPEN", "5:00"))])
    if throttle is not None:
        # An OPEN override bypasses the TCV setting. Use active K, not opening percent.
        rows["[STATUS]"] = [r for r in rows["[STATUS]"] if r[0] != "GV103"]
        unique(rows, "[VALVES]", "GV103")[5] = f"{throttle:.8f}"
    for k, c in (rough or {}).items():
        unique(rows, "[PIPES]", k)[5] = str(c)
    if minor is not None:
        unique(rows, "[PIPES]", "P103")[6] = f"{minor:.10f}"
    if phase:
        names = {r[3] for r in rows["[JUNCTIONS]"] if KIND[r[0]] == "HOME"}
        pats = defaultdict(list)
        for r in rows["[PATTERNS]"]:
            if r[0] in names:
                pats[r[0]].append(r)
        for parts in pats.values():
            v = [float(y) for r in parts for y in r[1:]]
            if phase == "morning":
                for h in (8, 9):
                    v[h+4] += .15*v[h]
                    v[h] *= .85
            else:
                require(phase == "evening", phase)
                v[18:22] = v[19:22]+v[18:19]  # conserve each node's daily volume
            for j, r in enumerate(parts):
                r[1:] = [f"{q:.12f}" for q in v[6*j:6*j+6]]
    return "[TITLE]\nNetwork | EPSG:32644 | LPS\n\n[JUNCTIONS]"+render(
        rows, "Network", float(rows["[TANKS]"][0][2])).split("[JUNCTIONS]", 1)[1]


def fit_model(tmp, observations):
    """Fit only the factory's 08–10 readings. The intermediate gauge is never passed in."""
    require(set(observations) == set(FIT), "Calibration window")
    candidates = []
    for c in (125, 130):
        # At fixed terminal demand, factory head is affine in the TCV coefficient.
        lo, hi = [run(tmp, input_text(rough={"P104": c}, throttle=k), "ep30") for k in (5, 40)]
        slope = {t: (hi[t]["N"][FOOD]-lo[t]["N"][FOOD])/35 for t in FIT}
        k = 5+sum(slope[t]*(observations[t]-lo[t]["N"][FOOD]) for t in FIT)/sum(v*v for v in slope.values())
        require(5 < k < 40, "Outside fit range")
        text = input_text(rough={"P104": c}, throttle=k)
        fitted = run(tmp, text, "ep30")
        mse = mean((observations[t]-fitted[t]["N"][FOOD])**2 for t in FIT)
        candidates.append((mse, c, k, text))
    return min(candidates)[-1]


def pair(case, tmp):
    factors = SINGLE.get(case, (case,))
    actual, trial = {}, {}
    if "AB03-A" in factors:
        actual["closure"] = True
    if case in ("AB03-B", "AB09"):
        actual["throttle"] = 35
    if case == "AB04-A":
        trial["rough"] = {"P103": 215}
    if "AB04-B" in factors:
        trial["rough"] = {"P103": 105}
    if case == "AB04-C":
        actual["rough"] = trial["rough"] = {"P103": 105}
    if "AB07-A" in factors:
        trial["phase"] = "morning"
    if case == "AB07-B":
        trial["phase"] = "evening"
    if "AB01" in factors:
        trial["allocation"] = True
    if case == "AB10":
        text = input_text(rough={"P103": 105})
        ref = run(tmp, text, "ep30")
        return text, fit_model(tmp, {t: round(ref[t]["N"][FOOD], 6) for t in FIT})
    return input_text(**actual), input_text(**trial)


def changes(truth, trial):
    left, right = sections(truth), sections(trial)
    data = [["object", "field", "start", "end", "reference", "trial"]]
    for section, index, field in (("[PIPES]", 5, "HW_C"), ("[PIPES]", 6, "minor_K"),
                                  ("[VALVES]", 5, "TCV_setting")):
        for r in left[section]:
            value = unique(right, section, r[0])[index]
            if float(r[index]) != float(value):
                data.append([r[0], field, "00:00", "24:00", r[index], value])
    for key in ("GV103", "BV120"):
        def status(rows):
            return dict(rows["[STATUS]"]).get(key, "ACTIVE")
        if status(left) != status(right):
            data.append([key, "override", "00:00", "24:00", status(left), status(right)])
    if left["[CONTROLS]"] != right["[CONTROLS]"]:
        require(left["[CONTROLS]"][:-2] == right["[CONTROLS]"], "Unexpected control edits")
        data.append(["BV120", "control", "02:00", "05:00", "CLOSED", "OPEN"])
    ref, sim = demands(left), demands(right)
    for n in USERS:
        for h in range(24):
            if abs(ref[n][h]-sim[n][h]) > 1e-10:
                data.append([n, "demand_Lps", clock(3600*h), clock(3600*(h+1)),
                             f"{ref[n][h]:.12f}", f"{sim[n][h]:.12f}"])
    return table(data)


def check_case(case, truth, trial, a, b):
    factors = SINGLE.get(case, (case,))
    ref, test = demands(sections(truth)), demands(sections(trial))
    if "AB03-A" in factors:
        for t in STEPS:
            closed = 7200 <= t < 18000
            require((abs(a[t]["L"]["BV120"]) < .001) == closed and abs(b[t]["L"]["BV120"]) > 1, t)
            if closed:
                require(abs(a[t]["N"]["J9126075968"]-b[t]["N"]["J9126075968"]) > .1, "Local pressure")
    if case in ("AB03-B", "AB09"):
        require(b[32400]["N"][FOOD]-a[32400]["N"][FOOD] > 2, "Valve signal")
    if case == "AB04-A" or "AB04-B" in factors:
        sign = 1 if case == "AB04-A" else -1
        require(sign*(b[32400]["N"][FOOD]-a[32400]["N"][FOOD]) > 1, "C signal")
    if case == "AB04-C" or case.startswith(("AB05", "AB11")):
        require(truth == trial and a == b, "Unexpected model alteration")
    if "AB07-A" in factors or case == "AB07-B":
        for n in USERS:
            require(abs(sum(ref[n])-sum(test[n]))*3.6 < 1e-6, f"Daily volume {n}")
        deltas = [sum(test[n][h]-ref[n][h] for n in USERS) for h in range(24)]
        net = lambda h: sum(b[h*3600]["L"][k]-a[h*3600]["L"][k] for k in ("INLET", "INLET2"))
        if case == "AB07-B":
            require(deltas[18] > 15 and deltas[21] < -25 and net(19) > 10 and net(21) < -25, "Peak")
        else:
            require(max(deltas[8:10]) < -15 and min(deltas[12:14]) > 15 and net(9) < -15 and net(13) > 15,
                    "AM transfer")
    if case == "AB08-C":
        require(trial == model("AB01", True), "Allocation must match the first release")
    if case == "AB08-A":
        require(truth == input_text(closure=True) and trial == input_text(phase="morning"), "Single factors")
    if case == "AB08-B":
        require(truth == BASELINE and trial == input_text(rough={"P103": 105}), "Single factors")


def counterfactual(tmp, case, traces, products, stats):
    """Show non-identifiability or independent validation with a third hydraulic run."""
    if case not in ("AB09", "AB10"):
        return
    alternative = input_text(minor=(35-.15)*(148/150)**4) if case == "AB09" else BASELINE
    products["alternative.inp"] = alternative
    alt22, alt30, checks, _ = simulate(tmp, case, False, alternative)
    for row in checks:
        row[1] = "alternative"
        stats.append(row)
    report = [["engine", "model", "scope", "quantity", "count", "max_abs", "rmse"]]
    for engine, (ref, trial), other in zip(("ep22", "ep30"), traces, (alt22, alt30)):
        for name, tr in (("trial", trial), ("alternative", other)):
            def metric(scope, key, points, times):
                v = [tr[t][key][n]-ref[t][key][n] for t in times for n in points]
                peak, rmse = max(map(abs, v)), sqrt(mean(x*x for x in v))
                report.append([engine, name, scope, key, len(v), peak, rmse])
                return peak, rmse
            fit, _ = metric("factory_08_10", "N", [FOOD], FIT)
            metric("factory_remaining", "N", [FOOD], [t for t in STEPS if t not in FIT])
            hidden, _ = metric("intermediate", "N", ["NGV103"], STEPS)
            other_p, _ = metric("all_except_intermediate", "N", sorted(Z.keys()-{"NGV103"}), STEPS)
            all_q, _ = metric("all_links", "L", sorted(EDGES), STEPS)
            depth, _ = metric("storage", "N", ["T1"], STEPS+[86400])
            if case == "AB09" and name == "alternative":
                require(max(other_p, all_q, depth) < .01 and hidden > 2, "Not equivalent")
            if case == "AB10":
                require((fit < .01 and hidden > 1) if name == "trial" else (fit > 1 and hidden < .01),
                        f"Holdout {name} {fit} {hidden}")
    products["verification.csv"] = table(report)
