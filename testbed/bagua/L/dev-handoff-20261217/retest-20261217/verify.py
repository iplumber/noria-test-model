"""Run from testbed with python3 -B. Use the original desktop checks on post-fix samples."""
from pathlib import Path
import sys
import ast
import hashlib

out = Path(__file__).resolve().parent
old = out.parents[1] / 'desktop-20261217/check.py'
# Reuse imports and read-only validators, excluding the old campaign's execution block.
body = old.read_bytes()
if hashlib.sha256(body).hexdigest() != 'b3893ed826b1753d19499be060c1aab51344d50eb1266d2fd7cca075ce03a070':
    raise RuntimeError('Original validation script changed')
tree = ast.parse(body, filename=str(old))
tree.body = [s for s in tree.body if isinstance(s, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
sys.path.insert(0, 'bagua/L')
exec(compile(tree, str(old), 'exec'))

def geometry(rows):
    bends = {}
    for link,x,y in rows['[VERTICES]']:
        bends.setdefault(link, []).append((float(x),float(y)))
    return {(k,i):pt for k,v in bends.items() for i,pt in enumerate(v)}

def check_geom(actual, expected, n):
    assert len(actual)==n
    missing = set(expected)-set(actual)
    assert missing == ({('F1',0),('F2',0)} if n==276 else set())
    err=max(math.dist(xy,expected[key]) for key,xy in actual.items())
    assert err < .001
    return err

def groups(rows, section):
    g = {}
    for k,*v in rows[section]:
        g.setdefault(k,[]).extend(map(float,v))
    return g

def controls(rows):
    return sorted((obj.upper(),k.upper(),float(v),at.upper(),mode.upper(),
                   sum(int(ti)*factor for ti,factor in zip(t.split(':'),(3600,60,1))))
                  for obj,k,v,at,mode,t in rows['[CONTROLS]'])

with TemporaryDirectory() as d:
    tmp=Path(d)
    raw=tmp/'raw'
    with ZipFile('bagua/L/L-high-15000.zip') as z:
        z.extractall(raw)
    with ZipFile(old.parent/'evidence.zip') as z:
        original=z.read('working/from-raw.inp').decode()
        z.extract('stages/meters.enp',tmp)
    source=l.sections(original)
    expected=geometry(source)
    assert len(expected)==278
    def meters(db):
        return dict(db.execute('SELECT meter_id,node_id FROM meters'))
    baseline=meters(database(tmp/'stages/meters.enp'))
    assert len(baseline)==24159
    for name,count in [('earlier/saved-equipment',278),('update/memory',276),
                       ('update/equipment-saved',278),('update/check',278)]:
        db=database(out/(name+'.enp'))
        assert meters(db)==baseline
        meta=dict(db.execute('SELECT key,value FROM project_meta'))
        assert json.loads(meta['noria.project_crs_v1'])['epsg']==32644 and meta['flow_units']=='LPS'
        counts=tuple(db.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ('nodes','links','meters','link_vertices'))
        assert counts==(112,148 if count==276 else 156,24159,count)
        kinds=['[PIPES]'] if count==276 else ['[PIPES]','[PUMPS]','[VALVES]']
        assert {k:(u,v) for k,u,v in db.execute('SELECT id,from_node,to_node FROM links')} == {
            k:(u,v) for kind in kinds for k,u,v,*_ in source[kind]}
        pts={(k,i):(x,y) for k,i,x,y in db.execute('SELECT link_id,seq,x,y FROM link_vertices')}
        print(name,counts,'max offset m',check_geom(pts,expected,count))
    for name,n in [('earlier/unsaved',276),('update/memory22',278),('update/reopen22',278),('direct/second',278)]:
        inp=l.sections((out/(name+'.inp')).read_text())
        print(name,'vertices',n,'max offset m',check_geom(geometry(inp),expected,n))
    for name,unit in [('as-gpm','GPM'),('empty','LPS')]:
        db=database(out/'units'/(name+'.enp'))
        assert db.execute("SELECT value FROM project_meta WHERE key='flow_units'").fetchone()==(unit,)
        assert db.execute('SELECT count(*) FROM nodes').fetchone()==(0,)
        print(name,unit,'ok')
    l.assets.compile_reader(tmp)
    l.pumps.compile_tools(tmp)
    text,allocation=l.reconstruct(tmp,raw)
    assert text==original
    reports=[]
    for name in ('first','direct'):
        reports.append(inspect_enp(out/name/'network.enp',source,allocation,lambda k:l.records(raw/k)))
    a,b=reports
    assert a[:408]==b[:408] and struct.unpack_from('<4s4I',a)==(b'NRTS',2,97,112,156)
    times=struct.unpack_from('<97i',a,20)
    assert times==tuple(range(0,86401,900))
    print('NRTS byte-identical',a==b,'sha256',*[hashlib.sha256(r).hexdigest() for r in reports])
    candidate=(out/'direct/second.inp').read_text()
    assert (out/'direct/second.inp').read_bytes()==(out/'direct/first.inp').read_bytes()
    after=l.sections(candidate)
    for section,count in [('[PATTERNS]',13),('[CURVES]',4),('[EMITTERS]',8)]:
        g,h=groups(source,section),groups(after,section)
        assert g.keys()==h.keys() and len(g)==count
        assert all(len(g[k])==len(h[k]) for k in g)
        err=max(abs(x-y) for k in g for x,y in zip(g[k],h[k]))
        print(section,count,err)
        assert err<1e-10
    assert len(after['[CONTROLS]'])==4 and controls(after)==controls(source)
    day=3.6*sum(sum(v) for v in l.pumps.demands(after).values())
    print('Fixed m3/day',day)
    assert abs(day-14100)<.001
    fields={key:[struct.unpack_from(fmt,r,offset) for r in reports] for key,fmt,offset in
            [('N','<10864f',408),('L','<15132f',408+4*4*10864)]}
    for key,(before,after) in fields.items():
        assert all(math.isfinite(x) for x in before+after)
        diff=max(abs(x-y) for x,y in zip(before,after))
        print(key,'desktop first vs reopened',diff)
        assert diff<.01
    ids={'N':[r[0] for k in ('[JUNCTIONS]','[RESERVOIRS]','[TANKS]') for r in source[k]],
         'L':[r[0] for k in ('[PIPES]','[PUMPS]','[VALVES]') for r in source[k]]}
    dma,cuts=l.partition(source)
    for engine,trace,ref in zip(('ep22','ep30'),l.gis.run(tmp,candidate),l.gis.run(tmp,text)):
        for key,pair in fields.items():
            labels=ids[key]
            diff=max((abs(values[i*len(labels)+j]-trace[t][key][k]),t,k,stage)
                     for stage,values in enumerate(pair,1) for i,t in enumerate(times) for j,k in enumerate(labels))
            delta=l.gis.delta(trace,ref,key)
            print(engine,key,'desktop vs export',diff,'export vs original',delta)
            assert diff[0]<.01 and delta<.01
        summary,_,_,zones=hydraulics.verify('I2-high-15000',text,trace,engine,14100,dma,cuts)
        errors=l.compare(raw,trace)
        print(engine,'pump m3',summary[2],'DMA max L/s',max(abs(r[-1]) for r in zones),
              'SCADA maximum',[(u,max(r[4] for r in errors[1:] if r[-1]==u)) for u in ('m','L/s')])
        assert max(r[4] for r in errors[1:])<.01
print('PASS (file and numerical checks only)')
