"""Run from testModel/testbed with python3 -B. The screenshots require separate visual review."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from collections import defaultdict
import math
import sqlite3
import struct
import sys

sys.path.insert(0, 'bagua/L')
import project as l

root = Path(__file__).resolve().parent
prior = root.parent / 'retest-20261217'
with ZipFile(root.parents[1] / 'desktop-20261217/evidence.zip') as archive:
    text = archive.read('working/from-raw.inp').decode()
source = l.sections(text)

def bends(rows):
    by_id = defaultdict(list)
    for key, x, y in rows['[VERTICES]']:
        by_id[key].append((float(x),float(y)))
    return {(k,i):xy for k,points in by_id.items() for i,xy in enumerate(points)}

def read_db(path, sql):
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        assert db.execute('pragma integrity_check').fetchone()==('ok',)
        return db.execute(sql).fetchall()

def check_vertices(points):
    assert len(points)==278 and points.keys()==expected.keys()
    error=max(math.dist(points[k],expected[k]) for k in points)
    assert error<.001
    return error

expected=bends(source)
assert {k:v for k,v in expected.items() if k[0] in ('F1','F2','V1')}=={
    ('F1',0):(566714.35,4785769.44),('F2',0):(566714.35,4785699.44)}
full=root/'check.enp'
for sql,n in [('select id,x,y from nodes',112),('select id,from_node,to_node from links',156),
              ('select meter_id,node_id from meters',24159)]:
    rows=read_db(full,sql)
    assert len(rows)==n and sorted(rows)==sorted(read_db(prior/'update/check.enp',sql))
    print(sql,n,'unchanged')
points=read_db(full,'select link_id,seq,x,y from link_vertices')
assert len(points)==278
print('ENP max offset m',check_vertices({(k,i):(x,y) for k,i,x,y in points}))
for path in ['first.inp','repeat.inp','reopened.inp']:
    data=(root/path).read_bytes()
    exported=l.sections(data.decode())
    assert exported['[PUMPS]']==source['[PUMPS]']
    match='update/reopen22.inp' if path=='reopened.inp' else 'direct/second.inp'
    assert data==(prior/match).read_bytes()
    print(path,'matches',match,'max offset m',check_vertices(bends(exported)))
assert (root/'first.inp').read_text().split('[JUNCTIONS]')[1]==(root/'reopened.inp').read_text().split('[JUNCTIONS]')[1]
sql="SELECT data FROM attachments WHERE name='noria_persisted_timeseries_v1'"
blob=read_db(root/'check.enp-ts',sql)[0][0]
old=read_db(prior/'update/check.enp-ts',sql)[0][0]
print('NRTS identical to prior update run:',blob==old)
assert struct.unpack_from('<4s4I',blob)==(b'NRTS',2,97,112,156)
times=struct.unpack_from('<97i',blob,20)
assert times==tuple(range(0,86401,900))
volume=3.6*sum(sum(v) for v in l.pumps.demands(exported).values())
print('fixed m3/day',volume)
assert abs(volume-14100)<.001
with TemporaryDirectory() as d:
    tmp=Path(d)
    l.pumps.compile_tools(tmp)
    for name,run,ref in zip(('ep22','ep30'),l.gis.run(tmp,data.decode()),l.gis.run(tmp,text)):
        for key,fmt,offset,kinds in [('N','<10864f',408,('JUNCTIONS','RESERVOIRS','TANKS')),
                                     ('L','<15132f',408+4*4*10864,('PIPES','PUMPS','VALVES'))]:
            ids=[r[0] for kind in kinds for r in source['['+kind+']']]
            series=struct.unpack_from(fmt,blob,offset)
            assert all(map(math.isfinite,series))
            diff=max((abs(series[i*len(ids)+j]-run[t][key][k]),t,k)
                     for i,t in enumerate(times) for j,k in enumerate(ids))
            delta=l.gis.delta(run,ref,key)
            print(name,key,'desktop vs export (max, seconds, ID)',diff,'export vs original',delta)
            assert diff[0]<.01 and delta<.01
print('PASS geometry, persistence and hydraulics')
