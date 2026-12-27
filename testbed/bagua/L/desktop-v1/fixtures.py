"""Generate internal L handoff data in a NEW directory. Python 3.9+, run with -B."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

L = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(L))
import project as lab
from project import assets, shapes, pumps, check, sections, records
from hydraulics import render

# Adapt the E1/E3 chamber construction to L, keeping both measured PRV outlets.
POINT = dict(ID=31, ELEV=(12, 4), KIND=12, DIAM=(10, 3), STATUS=8, LOSS=(9, 4),
             THROTTLE=(10, 4), TARGET=(10, 4), INLET=31, OUTLET=31)


def adapt(layers, raw, form):
    if form == 'L2':
        return
    valves = layers.pop('valve')
    stations = {r['id']: r for r in records(raw/'isolators.csv')}
    nodes = {x['ID']: x for x in layers['junction']}
    pipes = {x['ID']: x for x in layers['pipe']}
    points = []
    for row in valves:
        k, a, b = (row[f] for f in ('ID', 'NODE1', 'NODE2'))
        prv = row['TYPE'] == 'PRV'
        if prv and form == 'L3':
            layers.setdefault('valve', []).append(row)
            continue
        inlet, = [p for p in pipes.values() if p['NODE2'] == a]
        check(sum(a in (p['NODE1'], p['NODE2']) for p in pipes.values()) == 1, a)
        start, end = nodes.pop(a), nodes[b]
        check(not start['PATTERN'] and not start['EMITTER'] and float(start['DEMAND']) == 0, a)
        if prv:
            donor, = [p for p in pipes.values() if p['NODE1'] == b]
            z, label = end['ELEV'], '减压阀'
            xy = tuple(round((x+y)/2, 3) for x,y in zip(start['path'][0], end['path'][0]))
        else:
            donor = inlet
            rec = stations[k]
            check((rec['from'], rec['to'], rec['pipe']) == (a, b, inlet['ID']), k)
            xy = float(rec['east_m']), float(rec['north_m'])
            label = {'gate':'闸阀','butterfly':'蝶阀'}[rec['type']]
            z = '%.4f' % ((float(start['ELEV']) + float(end['ELEV']))/2)
        check(float(donor['LENGTH']) > .5 and float(donor['LOSS']) == 0 and donor['STATUS']=='OPEN', k)
        donor['LENGTH'] = '%.3f' % (float(donor['LENGTH'])-.5)
        inlet['NODE2'], inlet['path'][-1] = k, xy
        tail = inlet['ID']+'T'
        check(tail not in pipes, tail)
        pipes[tail] = dict(donor, ID=tail, NODE1=k, NODE2=b, LENGTH='0.500', path=[xy, end['path'][0]])
        points.append(dict(ID=k, ELEV=z, KIND=label, DIAM=row['DIAM'], STATUS='OPEN', LOSS=row['LOSS'],
                           THROTTLE='' if prv else row['SETTING'], TARGET=row['SETTING'] if prv else '',
                           INLET=inlet['ID'], OUTLET=tail, path=[xy]))
    layers.update(junction=list(nodes.values()), pipe=list(pipes.values()), pointvalve=points)


def replay(tmp, dest, allocation):
    # Use the product's Swift file decoder, then explicitly split the point valves
    # for the reference solves. No application point expansion or ENP writes here.
    paths = sorted(dest.glob('*.shp'), key=lambda p:p.stem in ('pipe','valve','pump'))
    data = json.loads(subprocess.check_output([tmp/'readgis', *paths]))
    for layer in data.values():
        check(layer['epsg']==32644 and not any(f['problems'] for f in layer['rows']), 'Geometry')
    points = data.pop('pointvalve', {}).get('rows', [])
    text = assets.reconstruct({k:data[k] for k in shapes.SCHEMA if k in data}, (dest/'runtime.inc').read_text())
    r = sections(text)
    edges = {p[0]:p for p in r['[PIPES]']}
    for f in points:
        a = f['attributes']
        k = a['ID']
        i, o = edges[a['INLET']], edges[a['OUTLET']]
        check(i[2]==o[1]==k and sum(k in p[1:3] for p in edges.values())==2, k)
        i[2], o[1] = k+'-A', k+'-B'
        for side in (i[2], o[1]):
            r['[JUNCTIONS]'].append([side, a['ELEV'], '0'])
            r['[COORDINATES]'].append([side, *map(str, f['path'][0])])
        kind = 'PRV' if a['KIND']=='减压阀' else 'TCV'
        r.setdefault('[VALVES]', []).append([k,i[2],o[1],a['DIAM'],kind,a['TARGET'] or a['THROTTLE'],a['LOSS']])
    demand = {a[0]: a[-1] for a in allocation[1:]}
    for n in r['[JUNCTIONS]']:
        if n[0] in demand:
            check(float(n[2]) == 0, n)
            n[2] = demand.pop(n[0])
    check(not demand and len(r['[VALVES]'])==5 and len(r['[VERTICES]'])==278, 'Inventory')
    return render(r, dest.parent.name+' '+dest.name, float(r['[TANKS]'][0][2]))


def delta(a, b, field):
    keys = a[0][field].keys() & b[0][field].keys()
    check(len(keys) >= (107 if field=='N' else 156), field)
    return max(abs(a[t][field][k]-b[t][field][k]) for k in keys for t in pumps.TIMES)


def probes(tmp, folder, data):
    folder.mkdir()
    for case, extra in [('missing-end',dict(NODE2='ABSENT')),('reverse',dict(NODE1='OUT',NODE2='R01'))]:
        d = folder/case
        d.mkdir()
        sample = dict(next(p for p in data['pump'] if p['ID']=='V1'), **extra)
        for ext,blob in shapes.encode('pump',[sample],32644).items():
            (d/f'pump.{ext}').write_bytes(blob)
    # Two-pipe point pump for import regression only, independent of all L station IDs.
    d = folder/'point-pump'
    d.mkdir()
    xy = [(568000.+x,4784000.) for x in (0,10,20)]
    j = [dict(ID=k,ELEV='1200',DEMAND='0',PATTERN='',SITE='',EMITTER='',path=[xy[i]])
         for k,i in [('S1',0),('S2',2)]]
    schemas = dict(ID=31,ELEV=(10,3),DIAM=(8,2),POWER=(10,3),SPEED=(8,3),INLET=31,OUTLET=31,STATUS=8)
    shapes.SCHEMA['pointpump'] = schemas
    pp = [dict(ID='M1',ELEV='1200',DIAM='150',POWER='15',SPEED='1',INLET='A',OUTLET='B',STATUS='OPEN',path=[xy[1]])]
    edges = [dict(ID=k,NODE1=a,NODE2=b,LENGTH='10',DIAM='150',ROUGH='120',LOSS='0',
                  STATUS='OPEN',DN_MM='150',MATERIAL='',LAID_YEAR='',path=xy[i:i+2])
             for i,(k,a,b) in enumerate([('A','S1','M1'),('B','M1','S2')])]
    for kind, rows in [('junction',j),('pointpump',pp),('pipe',edges)]:
        for ext,blob in shapes.encode(kind,rows,32644).items():
            (d/f'{kind}.{ext}').write_bytes(blob)
    del shapes.SCHEMA['pointpump']
    decoded=json.loads(subprocess.check_output([tmp/'readgis',d/'junction.shp',d/'pointpump.shp',d/'pipe.shp']))
    check(not any(r['problems'] for layer in decoded.values() for r in layer['rows']), 'Point pump')
    # Same two-pipe feed, once as an explicit link and once as a point.
    for as_point in (False,True):
        d=folder/('simple-point' if as_point else 'simple-line')
        d.mkdir()
        coords={'R':[568000.,4784000.], 'U':[568010.,4784000.], 'D':[568012.,4784000.],
                'J':[568022.,4784000.], 'V':[568011.,4784000.]}
        basic={'reservoir':[dict(ID='R',HEAD='1230',path=[coords['R']])],
               'junction':[dict(j[0],ID='J',DEMAND='5',path=[coords['J']])]}
        if as_point:
            basic['pointvalve']=[dict(ID='V',ELEV='1200',KIND='闸阀',DIAM='150',STATUS='OPEN',LOSS='0.15',
                                     THROTTLE='1',TARGET='',INLET='A',OUTLET='B',path=[coords['V']])]
        else:
            basic['junction'].extend(dict(j[0],ID=k,path=[coords[k]]) for k in ('U','D'))
            basic['valve']=[dict(ID='V',NODE1='U',NODE2='D',DIAM='150',TYPE='TCV',SETTING='1',
                                 LOSS='.15',path=[coords['U'],coords['D']])]
        basic['pipe']=[dict(p,NODE1=a,NODE2=b,path=[coords[a],coords[b]])
                       for p,(a,b) in zip(edges,[('R','V' if as_point else 'U'),('V' if as_point else 'D','J')])]
        shapes.SCHEMA['pointvalve']=POINT
        for kind, rows in basic.items():
            for ext,blob in shapes.encode(kind,rows,32644).items():
                (d/f'{kind}.{ext}').write_bytes(blob)
        del shapes.SCHEMA['pointvalve']
        (d/'runtime.inc').write_text('[STATUS]\nV OPEN\n[OPTIONS]\nUNITS LPS\nHEADLOSS H-W\n')
        paths=sorted(d.glob('*.shp'), key=lambda p:p.stem in ('pipe','valve'))
        decoded=json.loads(subprocess.check_output([tmp/'readgis',*paths]))
        check(not any(r['problems'] for layer in decoded.values() for r in layer['rows']), 'Simple valve')
    tests = {
        'select.inp':'[JUNCTIONS]\nJ2032541109 0 999\n[COORDINATES]\nJ2032541109 0 0\n[STATUS]\nGV103 CLOSED\n[END]\n',
        'bad-ref.inc':'[STATUS]\nGV103 CLOSED\n[CONTROLS]\nLINK ABSENT CLOSED AT TIME 7:00\n',
        'units.inc':'[OPTIONS]\nUNITS GPM\nHEADLOSS D-W\n',
        'bad-curve.inc':'[CURVES]\nHV 0 30\nHV 1 broken\n',
        'repeat.inc':'[PATTERNS]\nTEST 1 2\nTEST 3 4\n',
        'change.inc':'[PATTERNS]\nTEST 0.5 0.7\n'}
    for name,body in tests.items():
        (folder/name).write_text(body)


def main(out, tmp):
    out.mkdir()
    assets.compile_reader(tmp)
    pumps.compile_tools(tmp)
    summary = [['form','load','solver','steps','vs_L2_m','vs_L2_Lps','scada_m','scada_Lps','cross_m','cross_Lps']]
    for load in lab.LOADS:
        raw = tmp/load
        with ZipFile(L/f'L-{load}.zip') as z:
            z.extractall(raw)
        base, allocation = lab.reconstruct(tmp, raw)
        layers = assets.read_layers(tmp, raw/'gis')
        ref = {e:pumps.run(tmp,base,e) for e in ('ep22','ep30')}
        for form in ('L2','L1','L3'):
            dest = out/form/load
            dest.mkdir(parents=True)
            (dest/'runtime.inc').write_bytes((raw/'runtime.inc').read_bytes())
            data = {k:[dict(r['attributes'], path=list(r['path'])) for r in v['rows']] for k,v in layers.items()}
            adapt(data,raw,form)
            shapes.SCHEMA['pointvalve'] = POINT
            for kind, features in data.items():
                for ext, blob in shapes.encode(kind,features,32644).items():
                    (dest/f'{kind}.{ext}').write_bytes(blob)
            del shapes.SCHEMA['pointvalve']
            if form=='L2' and load=='high-15000':
                probes(tmp,out/'probes',data)
            control = replay(tmp,dest,allocation)
            (out/'reference').mkdir(exist_ok=True)
            (out/'reference'/f'{form}-{load}.inp').write_text(control)
            traces = {e:pumps.run(tmp,control,e) for e in ref}
            cross = [delta(*traces.values(),f) for f in ('N','L')]
            for e,t in traces.items():
                sensors = lab.compare(raw,t)[1:]
                check(sum(x[3] for x in sensors)==2952, 'SCADA')
                err = [delta(t,ref[e],f) for f in ('N','L')]
                obs = [max(x[4] for x in sensors if x[0].startswith(p)) for p in ('P_', 'Q_')]
                check(max(err+obs+cross)<.01, (e,err,obs,cross))
                summary.append([form,load,e,len(t),*('%.10f'%v for v in err+obs+cross)])
                print(*summary[-1])
    lab.csv(out/'checks.csv', summary)


if __name__ == '__main__':
    with TemporaryDirectory() as scratch:
        main(Path(sys.argv[1]).resolve(),Path(scratch))
