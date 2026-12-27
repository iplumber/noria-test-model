"""Bagua L integrated desktop evidence. Read-only. Run with Python 3.9+ and -B."""
import csv
import importlib.util
import json
import math
import plistlib
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

D = Path(__file__).resolve().parent
L = D.parent
sys.path[:0] = [str(L), str(L/'revenue-v1')]
import project as lab
import hydraulics
from verify import check_enp
from allocate import require, inputs, litres
spec = importlib.util.spec_from_file_location('districts', L/'zones-v1/verify.py')
zones = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zones)
read = zones.read

def geometry(p, src, pipes_only=False):
    meta=dict(read(p,'select key,value from project_meta'))
    require(json.loads(meta['noria.project_crs_v1'])['epsg']==32644,p)
    require((meta['flow_units'],meta['headloss_formula'])==('LPS','H-W'),p)
    coords={k:(float(x),float(y)) for k,x,y in src['[COORDINATES]']}
    actual={k:(x,y) for k,x,y in read(p,'select id,x,y from nodes')}
    require(len(actual)==112 and actual==coords,p)
    edges={k:(a,b) for k,a,b in read(p,'select id,from_node,to_node from links')}
    kinds=['[PIPES]'] if pipes_only else ['[PIPES]','[PUMPS]','[VALVES]']
    require(edges=={k:(a,b) for kind in kinds for k,a,b,*_ in src[kind]},p)
    bends=defaultdict(list)
    for k,x,y in src['[VERTICES]']:
        if k in edges:
            bends[k].append((float(x),float(y)))
    stored=read(p,'select link_id,seq,x,y from link_vertices')
    require(len(stored)==sum(map(len,bends.values()))==(276 if pipes_only else 278),p)
    err=max(math.dist((x,y),bends[k][i]) for k,i,x,y in stored)
    require(err<.001,p)
    require(read(p,"select diameter,elevation from nodes where id='T1'")==[(24,1253)],p)
    require(read(p,"select diameter from links where id='P001'")==[(146,)],p)
    require(read(p,'pragma integrity_check')==[('ok',)],p)
    print(p.name,len(actual),len(edges),len(stored),'max bend offset m',err)
    if pipes_only:
        vals={k:(e,q) for k,e,q in read(p,'select id,elevation,base_demand from nodes')}
        for k,e,q,*_ in src['[JUNCTIONS]']:
            a,b=vals[k]
            require(a==float(e) and abs((b or 0)-float(q))<1e-8,k)
        pipes={k:(l,d,c) for k,l,d,c in read(p,'select id,length,diameter,roughness from links')}
        for k,a,b,l,d,c,*_ in src['[PIPES]']:
            require(pipes[k]==tuple(map(float,(l,d,c))),k)
        return
    require(read(p,"select init_level from nodes where id='T1'")==[(float(src['[TANKS]'][0][2]),)],p)
    require(set(read(p,'select id,pump_curve,pump_pattern from links where link_type=1'))==
            {(r[0],r[4],r[6]) for r in src['[PUMPS]']},p)
    require(dict(read(p,'select id,minor_loss from links where link_type=2'))==
            {r[0]:float(r[6]) for r in src['[VALVES]']},p)
    for table,n in [('controls',4),('emitters',8)]:
        require(read(p,'select count(*) from '+table)==[(n,)],p)

def bills(p,case,raw,allocation):
    check_enp(p,case,True)
    src={r['用水编号']:r for r in inputs(case)[0]}
    dma={r['node']:r['dma'] for r in lab.records(raw/'nodes.csv')}
    cross={r['point']:r['node'] for r in lab.records(L/'zones-v1/data'/(case+'-exceptions.csv'))}
    require(len(cross)==311,case)
    totals,groups=Counter(),Counter()
    for key,node,x,y,props in read(p,'select meter_id,node_id,x,y,properties from meters'):
        row=src.pop(key)
        ext=json.loads(props)['ext']
        point,role=ext['servicePointId'],ext['meteringRole']
        require((point,role,x,y)==(row['表位'],row['计量角色'],float(row['x']),float(row['y'])),key)
        if point in cross:
            require(cross.pop(point)==node,key)
        if role!='MASTER':
            v=litres(str(ext['dailyUsageRemote']))
            totals[node]+=v
            groups[dma[node]]+=v
    require(not src and not cross and totals=={r[0]:r[4] for r in allocation[1:]},case)
    require(groups=={r['dma']:int(r['net_L']) for r in lab.records(L/'zones-v1/data'/(case+'-summary.csv'))},case)
    require(zones.districts(p)==0,p)
    print('raw replay 91/91, cross-zone 311, net L',sum(totals.values()),sorted(groups.items()))

def desktop(p,sections):
    blob=zones.attachment(Path(str(p)+'-ts'),'noria_persisted_timeseries_v1')
    require(struct.unpack_from('<4s4I',blob)==(b'NRTS',2,97,112,156),p)
    times=struct.unpack_from('<97i',blob,20)
    require(times==tuple(range(0,86401,900)),p)
    trace={t:{} for t in times}
    for key,offset,kinds in [('N',408,['JUNCTIONS','RESERVOIRS','TANKS']),('L',408+16*10864,['PIPES','PUMPS','VALVES'])]:
        ids=[r[0] for sec in kinds for r in sections['['+sec+']']]
        for i,t in enumerate(times):
            vals=struct.unpack_from('<%df'%len(ids),blob,offset+4*i*len(ids))
            require(all(map(math.isfinite,vals)),key)
            trace[t][key]=dict(zip(ids,vals))
    return trace,blob

def sensors(raw,trace,label,path_label=None):
    rows=lab.compare(raw,trace)[1:]
    require(len(rows)==33 and sum(r[3] for r in rows)==2952 and sum(r[2]=='holdout' for r in rows)==3,label)
    if label=='desktop':
        comparisons.extend([[raw.name, path_label]+row for row in rows])
    for title,group in [('all',rows),('holdout',[r for r in rows if r[2]=='holdout'])]:
        print(label,title,'SCADA',sum(r[3] for r in group),[(u,max(r[4] for r in group if r[-1]==u)) for u in sorted({r[-1] for r in group})])

def run(tmp,level,case,fixed):
    root=D/level
    raw=tmp/level
    def stage(name):
        return D/'stages'/(level+'-'+name+'.enp')
    print(case)
    with ZipFile(L/(case+'.zip')) as z:
        z.extractall(raw)
    empty=stage('empty')
    for table in ('nodes','links'):
        require(read(empty,'select count(*) from '+table)==[(0,)],empty)
    require(dict(read(empty,"select key,value from options where key in ('UNITS','HEADLOSS')"))=={'UNITS':'LPS','HEADLOSS':'H-W'},empty)
    layers=lab.assets.read_layers(tmp,raw/'gis')
    before=lab.assets.reconstruct(layers,(raw/'runtime.inc').read_text()).replace('BaguaTown K GIS','BaguaTown L')
    require(before==(root/'equipment.inp').read_text(),case)
    src=lab.sections(before)
    geometry(stage('gis'),src,True)
    equipment=stage('equipment')
    geometry(equipment,src)
    require(read(equipment,"select count(*),sum(base_demand=0) from nodes where demand_pattern!='OTHER'")==[(91,91)],case)
    text,allocation=lab.reconstruct(tmp,raw)
    dma,cuts=lab.partition(lab.sections(text))
    name='I2-'+case[2:]
    ref=lab.gis.run(tmp,(L.parent/'I'/name/('BaguaTown-'+name+'.inp')).read_text())
    for trace,base in zip(lab.gis.run(tmp,text),ref):
        require(all(lab.gis.delta(trace,base,k)==0 for k in ('N','L')),case)
    original=None
    targets=[(stage('demand'),None),(stage('first'),root/'first22.inp'),(root/'network.enp',root/'network_epanet22.inp')]
    if level=='low':
        iso=root/'isolated'
        require((iso/'network_epanet22.inp').read_bytes()==(root/'network_epanet22.inp').read_bytes(),iso)
        targets.append((iso/'network.enp',iso/'network_epanet22.inp'))
    for p,inp in targets:
        print(p.relative_to(D))
        geometry(p,src)
        for table in ('controls','emitters','patterns','curves'):
            sql='select * from '+table+' order by 1,2'
            require(read(p,sql)==read(equipment,sql),table)
        bills(p,case,raw,allocation)
        if inp is None:
            continue
        with ZipFile(L/(case+'.zip')) as z:
            zones.monitoring(p,z,plistlib.loads(zones.attachment(p,'noria_persisted_session_v1')))
        exported=inp.read_text()
        sections=lab.sections(exported)
        actual,blob=desktop(p,sections)
        if original is None:
            original=blob
        else:
            require(original==blob,'changed desktop NRTS')
            print('identical NRTS after reopen')
        sensors(raw,actual,'desktop',str(inp.relative_to(D)))
        for engine,trace,base in zip(('ep22','ep30'),lab.gis.run(tmp,exported),ref):
            summary,_,_,districts=hydraulics.verify(name,text,trace,engine,fixed,dma,cuts)
            balances.append([str(inp.relative_to(D))]+summary+[max(abs(r[-1]) for r in districts)])
            print('balance',summary,'max DMA L/s',max(abs(r[-1]) for r in districts))
            for k in ('N','L'):
                deltas=[lab.gis.delta(x,y,k) for x,y in ((trace,base),(actual,base),(actual,trace))]
                print(inp.name,engine,k,'export-I2, desktop-I2, desktop-export',deltas)
                require(max(deltas)<.01,k)
            sensors(raw,trace,engine)

comparisons=[['case','export','device','host','role','samples','desktop_max_abs','unit']]
balances=[['export']+(L.parent/'I/summary.csv').read_text().splitlines()[0].split(',')[:-2]+['max_dma_residual_Lps']]
with TemporaryDirectory() as folder:
    tmp=Path(folder)
    lab.assets.compile_reader(tmp)
    lab.pumps.compile_tools(tmp)
    run(tmp,'high','L-high-15000',14100)
    run(tmp,'low','L-low-6000',5790)
    if len(sys.argv)==2:
        out=Path(sys.argv[1])
        out.mkdir()
        for level in ('high','low'):
            raw=tmp/level
            layers=lab.assets.read_layers(tmp,raw/'gis')
            txt=lab.assets.reconstruct(layers,(raw/'runtime.inc').read_text()).replace('BaguaTown K GIS','BaguaTown L')
            require(txt==(D/level/'equipment.inp').read_text(),level)
            (out/(level+'-equipment.inp')).write_text(txt,encoding='ascii')
        for file, data in [('sensors.csv',comparisons),('balance.csv',balances)]:
            with (out/file).open('x',newline='') as stream:
                csv.writer(stream,lineterminator='\n').writerows(data)
    print('PASS')
