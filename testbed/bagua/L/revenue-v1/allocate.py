"""BaguaTown L v1 only. Python 3.9+, no application libraries or network access."""
import csv
import hashlib
import io
from collections import Counter
from decimal import Decimal
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CASES = {"L-high-15000": (13200000, 900), "L-low-6000": (5580000, 210)}
STAMP = "2026-12-15 00:00:00"  # end of the Dec 14 billing day, UTC+8


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def unique(records, field):
    result = {}
    for r in records:
        key = r[field]
        require(key and key not in result, f"missing/duplicate {field}: {key}")
        result[key] = r
    return result


def litres(value):
    q = Decimal(value)
    require(q.is_finite() and q >= 0 and q * 1000 == int(q * 1000), "invalid volume")
    return int(q * 1000)


def aggregate(bills):
    """Compute the net volume per junction independently of cumulative readings."""
    accounts = unique(bills, "用水编号")
    unique(bills, "表位")
    amount, counts, children, groups, masters = (Counter() for _ in range(5))
    patterns = {}
    for key, r in accounts.items():
        node, profile = r["关联节点"], r["用水性质"]
        role, parent = r["计量角色"], r["母表编号"]
        require(node and profile and profile != "OTHER" and
                patterns.setdefault(node, profile) == profile, f"node/profile: {key}")
        require(r["抄表时间"] == STAMP, f"billing period: {key}")
        require(role in ("DIRECT", "MASTER", "SUB") and
                bool(parent) == (role == "SUB"), f"role: {key}")
        q = litres(r["实用吨数"])
        groups[role] += q
        if role == "MASTER":
            masters[key] = q
            continue
        if role == "SUB":
            m = accounts.get(parent)
            require(m and m["计量角色"] == "MASTER" and m["关联节点"] == node, f"parent: {key}")
            children[parent] += q
        amount[node] += q
        counts[node] += 1
    require(dict(children) == dict(masters), "master/submeter mismatch")
    return amount, counts, patterns, groups


def calculate(case, before, bills, points, zones):
    net, other = CASES[case]
    amount, counts, profiles, groups = aggregate(bills)
    require(len(amount) == 91 and sum(amount.values()) == net, "net total")
    require(Counter(r["计量角色"] for r in bills) == Counter(DIRECT=4851, SUB=19173, MASTER=135),
            "meter roles")
    require(len(points) == len(bills) == 24159, "coverage")
    for r in bills:
        p = points[r["表位"]]
        require((p["account"] or p["point"], p["role"], p["parent_point"], p["node"],
                 p["profile"], p["district"]) ==
                tuple(r[k] for k in ("用水编号","计量角色","母表编号","关联节点","用水性质","分区")),
                r["表位"])
        require(zones[p["node"]]["pressure_zone"] == p["district"], p["point"])
    require("\nUNITS LPS\n" in before and "[DEMANDS]" not in before, "unsupported input")
    lines = before.splitlines()
    allocation = [["node","dma","profile","accounts","litres","demand_Lps"]]
    found, nonbill = set(), []
    for i in range(lines.index("[JUNCTIONS]")+1, lines.index("[RESERVOIRS]")):
        fields = lines[i].split()
        if not fields:
            continue
        n, _, base, *profile = fields
        if profile == ["OTHER"]:
            nonbill.append(Decimal(base))
        elif n in amount:
            require(n not in found and profile == [profiles[n]], f"target: {n}")
            found.add(n)
            q = f"{Decimal(amount[n])/86400:.12f}"
            require(Decimal(base) in (Decimal(0), Decimal(q)), f"conflicting base: {n}")
            fields[2] = q
            lines[i] = " ".join(fields)
            allocation.append([n, zones[n]["dma"], profiles[n], counts[n], amount[n], q])
        else:
            require(not profile and Decimal(base) == 0, f"unmapped: {n}")
    require(found == amount.keys() and len(nonbill) == 8 and
            abs(sum(nonbill)*86400 - other*1000) < Decimal("0.01"), "coverage or OTHER")
    return "\n".join(lines)+"\n", allocation, groups


def inputs(case):
    path = HERE.parent/(case+".zip")
    sha = unique(rows((HERE.parent/"summary.csv").read_bytes()), "case")[case]["sha256"]
    require(hashlib.sha256(path.read_bytes()).hexdigest() == sha, case)
    with ZipFile(path) as z:
        return (rows(z.read("revenue.csv")), unique(rows(z.read("points.csv")), "point"),
                unique(rows(z.read("nodes.csv")), "node"))


def generate(case, before, directory):
    data = inputs(case)
    text, allocation, groups = calculate(case, before, *data)
    require(calculate(case, text, *data)[0] == text, "repeat changed output")
    folder = directory/case
    folder.mkdir()
    (folder/"before.inp").write_text(before, encoding="ascii")
    (folder/"after.inp").write_text(text, encoding="ascii")
    with (folder/"expected.csv").open("x", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(allocation)
    print(case, "litres", dict(groups), "net", sum(r[4] for r in allocation[1:]), "repeat identical")
    return text


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir()
    for case in CASES:
        generate(case, (HERE/"fixtures"/case/"before.inp").read_text(encoding="ascii"), out)
