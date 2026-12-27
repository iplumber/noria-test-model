"""Run from testbed with python3 -B, passing unpacked evidence directory."""
import csv
import hashlib
import json
import math
import plistlib
import sqlite3
import struct
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, 'bagua/L')
import project as l
import hydraulics

root = Path(sys.argv[1]).resolve()
work = root / 'working'
stages = root / 'stages'

def database(file):
    db = sqlite3.connect(file.as_uri() + '?mode=ro', uri=True)
    assert db.execute('pragma integrity_check').fetchone() == ('ok',)
    return db

def attachment(db, name):
    return db.execute('select data from attachments where name=?', (name,)).fetchone()[0]

def inspect_enp(file, source, allocation, records):
    db = database(file)
    meta = dict(db.execute('select key,value from project_meta'))
    assert json.loads(meta['noria.project_crs_v1'])['epsg'] == 32644
    assert (meta['flow_units'],meta['headloss_formula']) == ('LPS','H-W')
    assert db.execute("select diameter,elevation from nodes where id='T1'").fetchone() == (24,1253)
    assert db.execute("select diameter from links where id='P001'").fetchone() == (146,)
    coords = {n:(float(x),float(y)) for n,x,y in source['[COORDINATES]']}
    actual = {n:(x,y) for n,x,y in db.execute('select id,x,y from nodes')}
    assert coords.keys() == actual.keys()
    offset = max(math.dist(actual[n],coords[n]) for n in coords)
    assert offset < .001
    links = {k:(a,b) for k,a,b in db.execute('select id,from_node,to_node from links')}
    kinds = ['[PIPES]']
    if file.name != 'gis.enp':
        kinds += ['[PUMPS]','[VALVES]']
    assert links == {k:(a,b) for kind in kinds for k,a,b,*_ in source[kind]}
    vertices = defaultdict(list)
    for k,x,y in source['[VERTICES]']:
        if k in links:
            vertices[k].append((float(x),float(y)))
    bends = list(db.execute('select link_id,seq,x,y from link_vertices'))
    missing = {(k,i) for k in vertices for i in range(len(vertices[k]))} - {(k,i) for k,i,x,y in bends}
    if missing:
        print('FAIL missing vertices',sorted(missing))
    if file.parent.name == 'accepted' or file.name == 'final-first.enp':
        assert not missing
    else:
        assert missing <= {('F1',0),('F2',0)}
    bend_error = max(math.dist(vertices[k][i],(x,y)) for k,i,x,y in bends)
    print(file.name, 'nodes/links/bends',len(coords),len(links),len(bends),'offsets',offset,bend_error)
    assert bend_error < .001
    if file.name == 'gis.enp':
        return
    assert db.execute('select count(*) from controls').fetchone()[0] == 4
    assert db.execute('select count(*) from emitters').fetchone()[0] == 8
    demand = {n:(q,pattern) for n,q,pattern in db.execute('select id,base_demand,demand_pattern from nodes')}
    for n,dma,pattern,count,litres,rate in allocation[1:]:
        q,mode = demand[n]
        assert mode == pattern and abs(q-litres/86400)<1e-8
    totals = Counter()
    parents = {}
    children = Counter()
    sample = {r['用水编号']:r for r in records('revenue.csv')}
    for key,node,x,y,serial,body in db.execute('select meter_id,node_id,x,y,serial_no,properties from meters'):
        r = sample.pop(key)
        ext = json.loads(body)['ext']
        assert (node,x,y,serial) == (r['关联节点'],float(r['x']),float(r['y']),r['水表钢号'])
        assert ext.get('parentAssessmentMeterId','') == r['母表编号']
        assert ext['readDate']==r['抄表时间'] and ext['dailyUsageRemote']==float(r['实用吨数'])
        litres = round(ext['dailyUsageRemote']*1000)
        if r['计量角色']=='MASTER':
            parents[key]=litres
        else:
            totals[node]+=litres
            if r['计量角色']=='SUB':
                children[r['母表编号']]+=litres
    assert not sample and parents==children and len(parents)==135
    assert totals == {row[0]:row[4] for row in allocation[1:]} and sum(totals.values())==13200000
    mapping = json.loads(meta['scada_mapping_json'])
    day = plistlib.loads(attachment(db,'noria_persisted_session_v1'))['offlineMonitoringArchive']['days']['2026-12-14']
    devices = {k:(kind,host,x,y) for k,kind,host,x,y in db.execute('select device_id,kind,model,x,y from scada_devices')}
    count=0
    for kind,field in [('flow','epanetLinkIdByFlowModelId'),('pressure','epanetNodeIdByPressureModelId')]:
        for row in records(kind+'-devices.csv'):
            host = row['MODEL']
            assert devices.pop(row['ID']) == (kind,host,float(row['X']),float(row['Y']))
            assert mapping[field][host]==host
        saved = day[kind+'ByDeviceId']
        expected = {}
        for row in records(kind+'-series.csv'):
            seconds = int((datetime.fromisoformat(row['time'])-l.START).total_seconds())
            expected[row['scadaID'],seconds]=struct.pack('<f',float(row['value']))
        for key,series in saved.items():
            assert len(series['t'])==len(series['v'])
            for second,value in zip(series['t'],series['v']):
                assert expected.pop((key,second))==struct.pack('<f',value)
                count+=1
        assert not expected
    assert not devices and count==2952
    print('revenue and observations PASS',len(totals),sum(totals.values()),count)
    return attachment(database(Path(str(file)+'-ts')),'noria_persisted_timeseries_v1')

with TemporaryDirectory() as folder:
    tmp=Path(folder)
    raw=tmp/'raw'
    with ZipFile('bagua/L/L-high-15000.zip') as archive:
        archive.extractall(raw)
    l.assets.compile_reader(tmp)
    l.pumps.compile_tools(tmp)
    text,allocation=l.reconstruct(tmp,raw)
    assert text==(work/'from-raw.inp').read_text()
    source=l.sections(text)
    dma,cuts=l.partition(source)
    for path in (stages/'gis.enp',stages/'before.enp',work/'network.enp'):
        result=inspect_enp(path,source,allocation,lambda name:l.records(raw/name))
        if path.name=='before.enp':
            before=result
    assert result==before
    for file in (stages/'final-first.enp',root/'accepted/network.enp'):
        assert inspect_enp(file,source,allocation,lambda name:l.records(raw/name))==before
    assert database(work/'control.enp').execute('select count(*) from link_vertices').fetchone()==(278,)
    print('desktop binary',hashlib.sha256(result).hexdigest())
    assert struct.unpack_from('<4s4I',result)==(b'NRTS',2,97,112,156)
    times=struct.unpack_from('<97i',result,20)
    assert times==tuple(range(0,86401,900))
    assert (work/'before22.inp').read_bytes()==(work/'after22.inp').read_bytes()
    exported=(root/'accepted/L-high-EPANET22.inp').read_text()
    final_bends=l.sections(exported)['[VERTICES]']
    assert len(final_bends)==278
    for a,b in zip(final_bends,source['[VERTICES]']):
        assert a[0]==b[0] and math.dist(list(map(float,a[1:])),list(map(float,b[1:]))) < .001
    engines=l.gis.run(tmp,exported)
    raw_engines=l.gis.run(tmp,text)
    pressure=struct.unpack_from('<10864f',result,408)
    flow=struct.unpack_from('<15132f',result,408+4*4*10864)
    nodes=[r[0] for k in ['[JUNCTIONS]','[RESERVOIRS]','[TANKS]'] for r in source[k]]
    links=[r[0] for k in ['[PIPES]','[PUMPS]','[VALVES]'] for r in source[k]]
    for engine,trace,baseline in zip(['ep22','ep30'],engines,raw_engines):
        summary,station,pumps,districts=hydraulics.verify('I2-high-15000',text,trace,engine,14100,dma,cuts)
        print('I2 checks',summary)
        print('maximum DMA imbalance L/s',max(abs(r[-1]) for r in districts))
        for key,values,ids in [('N',pressure,nodes),('L',flow,links)]:
            diff=max((abs(values[i*len(ids)+j]-trace[t][key][k]),t,k)
                     for i,t in enumerate(times) for j,k in enumerate(ids))
            print(engine,key,'desktop vs export',diff,'export vs raw',l.gis.delta(trace,baseline,key))
            assert diff[0]<.01 and l.gis.delta(trace,baseline,key)<.01
        comparisons=l.compare(raw,trace)
        print(engine,'SCADA maximum errors',[(u,max(r[4] for r in comparisons[1:] if r[-1]==u)) for u in sorted({r[-1] for r in comparisons[1:]})])
    direct = (root/'complete/direct22.inp').read_text()
    for engine,trace,baseline in zip(['ep22','ep30'],l.gis.run(tmp,direct),raw_engines):
        volume=sum(sum(trace[t]['L'][k] for k in l.pumps.PUMPS)*.9 for t in times[:-1])
        print('direct conversion diagnostic',engine,volume,l.gis.delta(trace,baseline,'N'),l.gis.delta(trace,baseline,'L'))

