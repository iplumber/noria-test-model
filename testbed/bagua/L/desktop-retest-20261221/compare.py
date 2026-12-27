"""Run from the archived evidence folder. No edits to exports or ENPs."""
from check import *
from collections import defaultdict
import hydraulics as h
import json
def table(t):
 d=defaultdict(list)
 for line in t.splitlines():
  s=line.split(';')[0].strip()
  if not s:continue
  if s.startswith('['):k=s.upper()
  else:d[k].append(s.split())
 return d
def probe(tmp):
 for eng in ['ep22','ep30']:
  vals=[]
  for d in ['recheck/simple-line','recheck/simple-point','recheck/convert','live']:
   p=Path(d)/'network.enp'
   used={x for pair in get(p,'select from_node,to_node from links') for x in pair}
   assert used=={r[0] for r in get(p,'select id from nodes')}
   if d in ['recheck/convert','live']:
    rec,=json.loads(dict(get(p,'select key,value from project_meta'))['noria.line_valve_conversion_v1'])
    assert rec==dict(valveID='V',node1='U',node2='D',node1X=568010,node2X=568012,node1Y=4784000,node2Y=4784000,node1Elev=1200,node2Elev=1200,inlet='A',outlet='B')
   for fn in (['network_epanet22.inp'] if d=='live' else ['first22.inp','again22.inp']):
    out=subprocess.check_output([tmp/eng,(p.parent/fn).resolve()],cwd=tmp,text=True)
    z={(k,n):float(v[0]) for k,n,*v in map(str.split,out.splitlines()) if k in ('L','N')}
    assert all(abs(z['L',id]-5)<.01 for id in ['A','B','V'])
    vals.append(z['N','J'])
    print('simple',eng,d,fn,'J',vals[-1],'B',z['L','B'])
  assert max(vals)-min(vals)<.01
 assert get(Path('recheck/point-pump/network.enp'),'select id,inlet_link_id,outlet_link_id,power,speed from point_pumps')==[('M1','A','B',15,1)]
 assert get(Path('recheck/prefer/network.enp'),'select count(*) from point_valves')==[(0,)]
 for d in ['extra-L1','extra-L2','ui-L1-high','ui-L2-high','single-L1','notation']:
  for p in sorted(Path(d).glob('*.enp')):
   if p.name!='gis.enp':print(p,get(p,'select * from controls'))
 for n in ['L1','L2']:
  r=table(Path('extra-'+n+'/again22.inp').read_text())
  assert len(r['[CONTROLS]'])==4 and float(r['[CONTROLS]'][0][2])==36.24
  assert len(r['[VALVES]'])==5 and len(r['[PUMPS]'])==3
def test(tmp):
 lab.pumps.compile_tools(tmp)
 probe(tmp)
 for load,fixed,depth in [('high-15000',14100,3.44838687),('low-6000',5790,4.28731644)]:
  level=load.split('-')[0]
  for form in ['L2','L3','L1']:
   d=Path('recheck')/(form+'-'+level)
   ref=(L/'desktop-v1/data/reference'/(form+'-'+load+'.inp')).read_text()
   s=lab.sections(ref)
   if form=='L2':
    dma,cuts=h.partition(s)
    base={}
   req=h.demands(s)
   em={k:float(x) for k,x in s['[EMITTERS]']}
   assert all(n in dma for n in em) and all(n in dma for n,v in req.items() if any(v))
   for f in ['gis','first','network']:
    p=d/(f+'.enp')
    assert abs(get(p,"select init_level from nodes where id='T1'")[0][0]-depth)<1e-8
    if f=='gis':assert get(p,"select count(*),sum(base_demand=0) from nodes where demand_pattern!='OTHER'")==[(91,91)]
    print(p,'controls',get(p,'select count(*) from controls')[0][0])
   for fname in ['first22.inp','again22.inp','network_epanet22.inp']:
    txt=(d/fname).read_text()
    a=table(txt)
    assert {tuple(r) for r in a['[STATUS]']}=={(k,'OPEN') for k in ['GV103','GV104','BV120']}
    assert {tuple(r) for r in a['[PUMPS]']}=={(k,'R01','OUT','HEAD','H'+k[0],'PATTERN','RUN'+k) for k in h.PUMPS}
    assert all(['PUMP',k,'EFFIC','E'+k[0]] in a['[ENERGY]'] for k in h.PUMPS)
    assert ['NODES','ALL'] in a['[REPORT]'] and ['LINKS','ALL'] in a['[REPORT]']
    assert abs(float(a['[TANKS]'][0][2])-depth)<1e-8
    assert {k:float(loss) for k,_,_,_,kind,v,loss in a['[VALVES]'] if kind=='TCV' and float(v)==1}=={'GV103':.15,'GV104':.15,'BV120':.3}
    for eng in ('ep22','ep30'):
     x=run(tmp,txt,eng)
     assert isinstance(x,dict),x
     if eng=='ep22':other=x
     if form=='L2':base[fname,eng]=x
     l2=[delta(x,base[fname,eng],k)[0] for k in ('N','L')]
     cross=[delta(x,other,k)[0] for k in ('N','L')]
     residual=defaultdict(float)
     city=volume=0.
     for t,row in x.items():
      q,p=row['L'],row['N']
      local=defaultdict(float)
      for k,(left,right) in cuts.items():
       local[left]-=q[k];local[right]+=q[k]
      need=0.
      for n,ds in req.items():
       if n not in dma:continue
       value=ds[t//3600%24]+em.get(n,0)*math.sqrt(p[n])
       local[dma[n]]-=value
       need+=value
      for area in [*h.SEEDS,'H','L']:
       residual[area]=max(residual[area],abs(sum(local[j] for j in h.SEEDS if j.startswith(area))))
      if t<86400:
       city+=.9*(sum(q[k] for k in h.PUMPS)-need)
       volume+=.9*sum(ds[t//3600] for ds in req.values())
     assert abs(volume-fixed)<.001
     city-=h.AREA*(x[86400]['N']['T1']-x[0]['N']['T1'])
     ok=max(l2+cross)<.01 and abs(city)<.02 and max(residual.values())<.002 and len(a['[CONTROLS]'])==4
     print(d.name,fname,eng,'PASS' if ok else 'FAIL','controls',len(a['[CONTROLS]']),'vsL2,cross,city_m3,zone_Lps,DN_N(7,23)',*(round(v,8) for v in l2+cross+[city,max(residual.values()),x[25200]['N']['DN_N'],x[82800]['N']['DN_N']]))
if __name__=='__main__':
 with TemporaryDirectory() as d:test(Path(d))
