"""Validate desktop artifacts read-only. Run with -B. Optional --engines needs local libraries."""
import csv
import io
import json
import math
import plistlib
import sqlite3
import struct
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
L = HERE.parent
DATA = HERE / "data"
SOURCE = L / "dev-handoff-20261217"


def check(test, context):
    if not test:
        raise ValueError(context)


def table(path):
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf8"))))


def read(path, sql):
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()


def attachment(path, name):
    return dict(read(path, "SELECT name,data FROM attachments"))[name]


def contains(ring,x,y):
    # Strict ray test. No points on edges in these two fixtures (also checked with GEOS).
    return sum((y1>y)!=(y2>y) and x < x1+(y-y1)*(x2-x1)/(y2-y1)
               for (x1,y1),(x2,y2) in zip(ring,ring[1:]))%2


def districts(path):
    before,after = {},{}
    errors = []

    rows = read(path, "SELECT district_id,name,district_type,parent_district_id,color,geometry,properties FROM districts")
    inputs = {r["district_id"]:r for file in ("pressure","dma") for r in table(DATA/(file+".csv"))}
    check(len(rows)==len(inputs)==7, "7 districts")
    for k,name,kind,parent,color,geometry,properties in rows:
        item = inputs.pop(k)
        props = json.loads(properties)
        check([name,kind,parent or "",color,props["displayLevel"]]==
              [item[c] for c in ("name","district_type","parent_id","color","displayLevel")],k)
        info = props["noria_district_import"]
        check(info["targetEPSG"]=="32644" and info["crsTransform"]=="none",k)
        ring = [list(map(float,p.split())) for p in item["geom"].split("((")[1].split("))")[0].split(",")]
        g = json.loads(geometry)
        check(g["type"]=="Polygon" and len(g["coordinates"])==1,k)
        saved = g["coordinates"][0]
        check(len(saved)==len(ring) and saved[0]==saved[-1],k)
        before[k],after[k] = ring,saved
        for i,(a,b) in enumerate(zip(ring,saved)):
            if a!=b:
                errors.append(math.dist(a,b))
                print("vertex",k,i,a,b,"offset m",round(errors[-1],6))
    def locate(areas,x,y):
        return tuple(sorted(k for k,r in areas.items() if contains(r,x,y)))
    for table_name,col in (("nodes","id"),("meters","meter_id")):
        changed=0
        for key,x,y in read(path,f"SELECT {col},x,y FROM {table_name} ORDER BY 1"):
            a,b = locate(before,x,y),locate(after,x,y)
            if a!=b:
                print("changed",key,x,y,a,b)
                changed+=1
        print(table_name, "changed spatial assignments",changed)
    print("max vertex offset m",max(errors,default=0))
    print(path.name, "7 rings loaded; IDs, levels and parents match; membership rows",
          read(path, "select count(*) from district_membership")[0][0])


    return len(errors)


def records(z,name):
    return csv.DictReader(io.StringIO(z.read(name+".csv").decode("utf-8-sig")))


def monitoring(path, z, session):
    day = session["offlineMonitoringArchive"]["days"]["2026-12-14"]
    mapping = json.loads(dict(read(path,"select key,value from project_meta"))["scada_mapping_json"])
    devices = {k:(kind,host,x,y) for k,kind,host,x,y in read(path,"select device_id,kind,model,x,y from scada_devices")}
    for kind,field,count in (("flow","epanetLinkIdByFlowModelId",2136),
                             ("pressure","epanetNodeIdByPressureModelId",816)):
        for row in records(z,kind+"-devices"):
            host = row["MODEL"]
            check(devices.pop(row["ID"])==(kind,host,float(row["X"]),float(row["Y"]))
                  and mapping[field][host]==host,row["ID"])
        samples = {}
        for r in records(z,kind+"-series"):
            t = (datetime.fromisoformat(r["time"])-datetime.fromisoformat("2026-12-14T00:00:00+08:00")).total_seconds()
            samples[r["scadaID"],t] = struct.pack("<f",float(r["value"]))
        check(len(samples)==count,kind)
        for key,series in day[kind+"ByDeviceId"].items():
            check(len(series["t"])==len(series["v"]),key)
            for t,v in zip(series["t"],series["v"]):
                check(samples.pop((key,t))==struct.pack("<f",v),(key,t))
        check(not samples,kind)
        print(kind,count,"observations and timestamps match")
    check(not devices,"extra devices")


def revenue(path,z):
    db = read(path,"select meter_id,node_id,x,y,serial_no,properties from meters")
    snapshot = {r["用水编号"]:r for r in records(z,"revenue")}
    totals = Counter()
    gross = 0
    for key,node,x,y,serial,body in db:
        r = snapshot.pop(key)
        ext = json.loads(body)["ext"]
        check((node,x,y,serial)==(r["关联节点"],float(r["x"]),float(r["y"]),r["水表钢号"]),key)
        check(ext.get("parentAssessmentMeterId","")==r["母表编号"] and ext["readDate"]==r["抄表时间"]
              and ext["dailyUsageRemote"]==float(r["实用吨数"]),key)
        litres=round(ext["dailyUsageRemote"]*1000)
        gross+=litres
        if r["计量角色"]!="MASTER":
            totals[node]+=litres
    check(len(db)==24159 and not snapshot and sum(totals.values())==13200000,"revenue")
    demand = {k:(q,p) for k,q,p in read(path,"select id,base_demand,demand_pattern from nodes")}
    for r in table(L/"answers/L-high-15000/allocation.csv"):
        n=r["node"]
        q,profile=demand[n]
        check(profile==r["profile"] and abs(q-totals[n]/86400)<1e-8,n)
    print("24159 meters; net L",sum(totals.values()),"excluded master L",gross-sum(totals.values()))


def verify_desktop():
    failures = []
    for case in ("L-low-6000","L-high-15000"):
        rebuilt = {r["node"]:(r["dma"],r["net_L"]) for r in table(DATA/(case+"-allocation.csv"))}
        raw = {r["node"]:(r["dma"],r["litres"]) for r in table(L/"answers"/case/"allocation.csv")}
        check(len(rebuilt)==91 and raw==rebuilt,case)
        print(case,"91/91 match reading-derived reference")
    for name,prior,observations in (
        ("Bagua-zones-high",SOURCE/"geo01-verified-20261218/reopened.inp",False),
        ("Bagua-L-high-v1",SOURCE/"retest-20261217/direct/second.inp",True)):
        directory = Path(sys.argv[sys.argv.index("--desktop")+1]).resolve() if "--desktop" in sys.argv else HERE/"desktop"
        path = directory/(name+".enp")
        check(read(path,"pragma integrity_check")==[("ok",)],path)
        if districts(path):
            failures.append(name)
        session = plistlib.loads(attachment(path,"noria_persisted_session_v1"))
        with ZipFile(L/"L-high-15000.zip") as z:
            revenue(path,z)
            if observations:
                monitoring(path,z,session)
            else:
                check("offlineMonitoringArchive" not in session,"unexpected observations")
                print("geometry control only, no offline observations")
        for key,count in (("nodes",112),("links",156),("link_vertices",278),("scada_devices",33)):
            check(read(path,"select count(*) from "+key)==[(count,)],key)
        exported=path.with_name(name+"_epanet22.inp")
        check(exported.read_bytes()==prior.read_bytes(), "exchange file changed")
        blob = attachment(Path(str(path)+"-ts"),"noria_persisted_timeseries_v1")
        check(struct.unpack_from("<4s4I",blob)==(b"NRTS",2,97,112,156),name)
        times = struct.unpack_from("<97i",blob,20)
        check(times==tuple(range(0,86401,900)),"timesteps")
        print("INP byte-identical to pre-import export, 97 desktop states")
        if "--engines" in sys.argv:
            verify_engines(exported,blob,times)


    print("PASS revenue, monitoring (full fixture), INP and desktop structure")
    check(not failures, ("FAIL L-DIST01 coordinate preservation", failures))


def verify_engines(exported,blob,times):
    sys.path.insert(0,str(L))
    import project as l
    text=exported.read_text()
    rows=l.sections(text)
    with TemporaryDirectory() as d:
        tmp=Path(d)
        l.pumps.compile_tools(tmp)
        engines=l.gis.run(tmp,text)
        source=l.gis.run(tmp,(L/"answers/L-high-15000/network.inp").read_text())
        for label,run,ref in zip(("2.2","3.0"),engines,source):
            for key,fmt,offset,kinds in (("N","<10864f",408,("JUNCTIONS","RESERVOIRS","TANKS")),
                                         ("L","<15132f",408+16*10864,("PIPES","PUMPS","VALVES"))):
                ids=[r[0] for kind in kinds for r in rows["["+kind+"]"]]
                values=struct.unpack_from(fmt,blob,offset)
                check(all(map(math.isfinite,values)),key)
                diff=max((abs(values[i*len(ids)+j]-run[t][key][k]),t,k)
                         for i,t in enumerate(times) for j,k in enumerate(ids))
                delta=l.gis.delta(run,ref,key)
                print(label,key,"desktop vs export (max, s, ID)",diff,"vs reference",delta)
                check(diff[0]<.01 and delta<.01,(key,diff,delta))


if __name__=="__main__":
    verify_desktop()
    print("PASS")
