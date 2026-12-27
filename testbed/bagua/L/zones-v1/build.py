"""Build synthetic service areas and reconcile the two BaguaTown L snapshots."""
import csv
import hashlib
import io
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import sys
from zipfile import ZipFile

from osgeo import ogr
from shapely import Point, Polygon, union_all, wkt
from shapely.geometry.polygon import orient

ogr.UseExceptions()
ROOT = Path(__file__).resolve().parent.parent
PARENT = dict(H1="high", H2="high", H3="high", L1="low", L2="low")
COLORS = dict(H1="#FF6B48", H2="#E9A321", H3="#2B997D", L1="#3898D5", L2="#7164C1",
              high="#DC7A3D", low="#477FC1")


def check(test, context):
    if not test:
        raise ValueError(context)


def regions():
    # Hand-drawn shared seams. Local metres relative to (566000,4780000).
    # The north and south interfaces pass through the PRV midpoints.
    north = [(3250,5680),(2905.8,5498.2),(2610,5350),(2420,5050),
             (2100,4940),(2020,4930),(2040,4800),(2100,4700)]
    centre = [north[-1],(2120,4420),(1980,4280)]
    south = [centre[-1],(2010,4100),(2161.36,3758.57),(2070,3010)]
    west = [(610,5040),(1100,5010),(1450,4920)]
    spine = [west[-1],(1510,5110),(1520,5550),(1600,6180)]
    inner = [west[-1],(1760,4800),(1975,4480),centre[-1]]
    east = [north[-1],(2430,4700),(2870,4330),(3630,4340)]
    # Open recess for the non-distribution junction SW. No inner rings.
    rim = [(1220,3010),(690,3050),(130,3690),(-160,4190),(-100,4170),
           (200,4170),(920,4205),(995,4240),(970,4280),(200,4230),
           (-95,4220),(-105,4310),(170,4630),(300,4740)]
    outlines = {
        "H1": west + spine[1:] + [(1210,6120),(800,5720),(760,5560)],
        "H2": west + inner[1:] + south[1:] + rim,
        "H3": spine + [(2120,6590),(3020,6390)] + north + centre[1:] + inner[-2:0:-1],
        "L1": north + east[1:] + [(3730,4560),(3340,5140)],
        "L2": east + [(3400,3820),(2850,3400),(2460,3050)] + south[::-1] + centre[-2:0:-1],
    }
    areas = {k: Polygon([(566000+x,4780000+y) for x,y in points])
             for k,points in outlines.items()}
    for parent in ("high","low"):
        areas[parent] = union_all([areas[k] for k in PARENT if PARENT[k]==parent])
    for k,g in areas.items():
        check(g.geom_type=="Polygon" and g.is_valid and not g.interiors, k)
    whole = areas["high"].union(areas["low"])
    check(whole.geom_type=="Polygon" and not whole.interiors, "gap")
    for keys in (PARENT, ("high","low")):
        check(abs(sum(areas[k].area for k in keys)-whole.area)<1e-6, "overlap")
    return {k:orient(g.normalize()) for k,g in areas.items()}


def rows(z, name):
    return csv.DictReader(io.StringIO(z.read(name+".csv").decode("utf-8-sig")))


def features(z, name):
    ds = ogr.Open("/vsizip/"+z.filename+"/gis/"+name+".shp")
    layer = ds.GetLayer()
    check(layer.GetSpatialRef().GetAuthorityCode(None)=="32644",name)
    for f in layer:
        yield f.items(), f.GetGeometryRef().GetPoints()


def locate(areas, point, keys):
    hits = [k for k in keys if areas[k].contains(point)]
    if hits:
        check(len(hits)==1, hits)
        return hits[0]
    return "edge" if any(areas[k].covers(point) for k in keys) else "outside"


def audit(z, areas, expected):
    membership = {r["node"]:r["dma"] for r in rows(z,"nodes")
                  if PARENT[r["dma"]]==r["pressure_zone"]}
    check(len(membership)==108, "assignment table")
    nodes = {r["ID"]:Point(points[0]) for layer in ("junction","tank","reservoir")
             for r,points in features(z,layer)}
    check(len(nodes)==112 and nodes.keys()-membership.keys()=={"R01","T1","SW","OUT"}, "node IDs")
    for key,pt in nodes.items():
        dma = membership.get(key,"outside")
        check(locate(areas,pt,PARENT)==dma and
              locate(areas,pt,("high","low"))==PARENT.get(dma,"outside"), key)
    cuts = {}
    links = set()
    for layer in ("pipe","links/pump","links/valve"):
        for r,_ in features(z,layer):
            key = r["ID"]
            links.add(key)
            a,b = (membership.get(r[c],"WTP") for c in ("NODE1","NODE2"))
            if a!=b:
                state = "regulating" if r.get("TYPE")=="PRV" else r["STATUS"].lower()
                cuts[key] = (a,b,state)
    truth = {r["link"]:(r["from_dma"],r["to_dma"],r["state"]) for r in rows(z,"boundaries")}
    check(len(links)==156 and len(cuts)==27 and cuts==truth, "cut directions or states")
    fields = {r["point"]:r for r in rows(z,"points")}
    seen, ids, masters, children = set(), set(), {}, Counter()
    counts, roles, mismatch, shifted = Counter(), Counter(), [], Counter()
    net = defaultdict(int)
    for r in rows(z,"revenue"):
        key,n,role = r["表位"],r["关联节点"],r["计量角色"]
        parent = r["母表编号"]
        record = fields[key]
        dma = membership[n]
        zone = PARENT[dma]
        check(key not in seen and r["用水编号"] not in ids and
              (n,role,parent,zone,record["profile"])==
              (record["node"],record["role"],record["parent_point"],r["分区"],r["用水性质"])
              and (record["account"] or key)==r["用水编号"] and record["district"]==zone,key)
        seen.add(key)
        ids.add(r["用水编号"])
        value = Decimal(r["实用吨数"])*1000
        check(value==int(value) and value>=0,key)
        counts[dma]+=1
        roles[role]+=1
        if role=="MASTER":
            masters[key] = int(value)
        else:
            net[n]+=int(value)
            if role=="SUB":
                check(fields[parent]["node"]==n,key)
                children[parent]+=int(value)
        pt = Point(float(r["x"]),float(r["y"]))
        geo = locate(areas,pt,PARENT)
        if geo!=dma:
            if role!="MASTER":
                shifted[dma]+=int(value)
            mismatch.append([key,n,role,dma,geo,zone,locate(areas,pt,("high","low")),int(value)])
    check(seen==fields.keys() and roles==Counter(DIRECT=4851,SUB=19173,MASTER=135), "roles")
    check(masters==dict(children) and len(net)==91 and sum(net.values())==expected*1000, "volume")
    stats = []
    for k in PARENT:
        members = [n for n in membership if membership[n]==k]
        stats.append([k,PARENT[k],len(members),counts[k],sum(n in net for n in members),
                      sum(net.get(n,0) for n in members),sum(r[3]==k for r in mismatch),shifted[k]])
    print(Path(z.filename).name, "net m3", expected,"spatial exceptions",len(mismatch))
    return stats,mismatch,[[n,membership[n],net[n]] for n in sorted(net)]


def write(path,header,records):
    with path.open("x",encoding="utf8",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(records)


def main(out):
    areas = regions()
    out.mkdir()
    for kind,keys in (("pressure",["high","low"]),("dma",PARENT)):
        write(out/(kind+".csv"),"district_id name district_type parent_id displayLevel color geom",
              [[k,("DMA " if kind=="dma" else "Pressure ")+k,kind.upper(),PARENT.get(k,""),
                ("DMA" if kind=="dma" else "1"),COLORS[k],wkt.dumps(areas[k],rounding_precision=2,trim=True)] for k in keys])
    checksums={r["case"]:r["sha256"] for r in csv.DictReader((ROOT/"summary.csv").read_text().splitlines())}
    for case,volume in (("L-high-15000",13200),("L-low-6000",5580)):
        path=ROOT/(case+".zip")
        check(hashlib.sha256(path.read_bytes()).hexdigest()==checksums[case],case)
        with ZipFile(path) as z:
            stats,mismatch,allocation=audit(z,areas,volume)
        write(out/(case+"-summary.csv"),"dma zone nodes meters billing_nodes net_L exceptions misplaced_net_L",stats)
        write(out/(case+"-exceptions.csv"),"point node role dma spatial_dma zone spatial_zone volume_L",mismatch)
        write(out/(case+"-allocation.csv"),"node dma net_L",allocation)


if __name__=="__main__":
    main(Path(sys.argv[1]))
