from pathlib import Path
import sys,struct,sqlite3,math,csv,subprocess,re,plistlib,hashlib
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import importlib.util
L=Path('/Users/iamxp/xcode-cursor/testModel/testbed/bagua/L')
sys.path.insert(0,str(L))
import project as lab
spec=importlib.util.spec_from_file_location('zones',L/'zones-v1/verify.py')
zones=importlib.util.module_from_spec(spec);spec.loader.exec_module(zones)
def get(p,sql):return zones.read(p.resolve(),sql)
def blob(p):return zones.attachment(Path(str(p.resolve())+'-ts'),'noria_persisted_timeseries_v1')
def decode(p):
 b=blob(p)
 assert struct.unpack_from('<4s4I',b)==(b'NRTS',2,97,112,156)
 ts=struct.unpack_from('<97i',b,20)
 assert list(ts)==lab.pumps.TIMES
 result={t:{} for t in ts}
 for key,table,off in [('N','nodes',408),('L','links',408+16*112*97)]:
  ids=[r[0] for r in get(p,'select id from '+table+' order by rowid')]
  for i,t in enumerate(ts):
   vals=struct.unpack_from('<%df'%len(ids),b,off+i*len(ids)*4)
   assert all(map(math.isfinite,vals))
   result[t][key]=dict(zip(ids,vals))
 return result
def delta(x,y,k):
 keys=x[0][k].keys()&y[0][k].keys()
 assert len(keys)>=(107 if k=='N' else 156)
 return max((abs(x[t][k][a]-y[t][k][a]),a,t) for a in keys for t in x)
def run(tmp,text,engine):
 path=tmp/'run.inp'
 path.write_text(text)
 out=subprocess.run([tmp/engine,path],cwd=tmp,text=True,capture_output=True)
 if out.returncode:
  lines=[line.strip() for line in (tmp/'bagua22.rpt').read_text().splitlines() if 'Error ' in line] if engine=='ep22' else [out.stderr[:180]]
  return ' | '.join(lines)
 result={}
 for line in out.stdout.splitlines():
  k,id,*v=line.split()
  if k=='T': row=result[int(id)]={'N':{},'L':{}}
  elif k in row:
   assert math.isfinite(float(v[0]));row[k][id]=float(v[0])
 assert list(result)==lab.pumps.TIMES
 return result
def readings(load):
 with ZipFile(L/f'L-{load}.zip') as z:
  catalog={f['device']:f['host'] for f in zones.records(z,'devices')}
  for kind,code in [('pressure','N'),('flow','L')]:
   for r in zones.records(z,kind+'-series'):
    t=int((lab.datetime.fromisoformat(r['time'])-lab.START).total_seconds())
    yield t,code,catalog[r['scadaID']],float(r['value'])
def check_sidecar(p,z):
 p=p.resolve()
 session=plistlib.loads(zones.attachment(p,'noria_persisted_session_v1'))
 day=session["offlineMonitoringArchive"]["days"]["2026-12-14"]
 devices={k:(kind,h,x,y) for k,kind,h,x,y in get(p,"select device_id,kind,model,x,y from scada_devices")}
 import json
 mapping=json.loads(dict(get(p,'select key,value from project_meta'))['scada_mapping_json'])
 for kind,table,n,key in [('pressure','nodes',816,'epanetNodeIdByPressureModelId'),('flow','links',2136,'epanetLinkIdByFlowModelId')]:
  ids=set(x[0] for x in get(p,'select id from '+table))
  for row in zones.records(z,kind+'-devices'):
   host=row['MODEL']
   assert devices.pop(row['ID'])==(kind,host,float(row['X']),float(row['Y'])) and host in ids
  pairs={(r['scadaID'],int((lab.datetime.fromisoformat(r['time'])-lab.START).total_seconds())):struct.pack('<f',float(r['value'])) for r in zones.records(z,kind+'-series')}
  assert len(pairs)==n
  for name,series in day[kind+'ByDeviceId'].items():
   assert len(series['t'])==len(series['v'])
   for t,v in zip(series['t'],series['v']):assert pairs.pop((name,t))==struct.pack('<f',v)
  assert not pairs
  print(kind,n,'observations, coordinates, MODEL IDs match; explicit mapping size',len(mapping[key]))
 assert not devices
 print('tables',[(t,get(p,'select count(*) from '+t)[0][0]) for t in ['nodes','links','point_valves','controls','emitters','link_vertices']])
 print('head',get(p,"select diameter,init_level from nodes where id='T1'"))
 assert get(p,'pragma integrity_check')==[('ok',)]
def main(tmp):
 lab.pumps.compile_tools(tmp)
 for folder in sorted(Path('recheck').glob('L*-*')):
  if not folder.is_dir():continue
  form,load=folder.name.split('-')
  suffix=load+('-6000' if load=='low' else '-15000')
  obs=list(readings(suffix))
  assert len(obs)==2952
  model=L/'desktop-v1/data/reference'/(form+'-'+suffix+'.inp')
  ref=model.read_text()
  refs={e:run(tmp,ref,e) for e in ['ep22','ep30']}
  def metrics(label,e,x):
   if isinstance(x,str):
    print(folder.name,label,e,x);return
   y=refs[e]
   dp,dq=[delta(x,y,k) for k in ('N','L')]
   errors=[abs(x[t][k][n]-v) for t,k,n,v in obs]
   print(folder.name,label,e,*(f'{d[0]:.8f} {d[1]}@{d[2]}' for d in (dp,dq)),f"{x[25200]['N']['DN_N']:.6f}",'SCADA_FAIL',sum(v>=.01 for v in errors))
  a,b=[decode(folder/s) for s in ['first.enp','network.enp']]
  print('reopen drift',folder.name,delta(a,b,'N'),delta(a,b,'L'))
  metrics('first','ep30',a);metrics('reopen','ep30',b)
  text=(folder/'network_epanet22.inp').read_text()
  clean,count=re.subn(r'\bDIAMETER\s+1\s+(?=HEAD\b)','',text)
  assert count==3
  status=clean.replace('[STATUS]','[STATUS]\nGV103 OPEN\nGV104 OPEN\nBV120 OPEN')
  ctrl=ref.split('[CONTROLS]')[1].split('[')[0].strip()
  both=status.replace('[CONTROLS]','[CONTROLS]\n'+ctrl) if form=='L1' else status
  for label,source in [('ui',text),('pump',clean),('open',status),('all',both)]:
   for e in refs:metrics(label,e,run(tmp,source,e))
  p=folder/'network.enp'
  assert zones.districts(p.resolve())==0
  with ZipFile(L/f'L-{suffix}.zip') as z:check_sidecar(p,z)
  q=dict(get(p,'select id,base_demand from nodes'))
  rows=list(csv.DictReader((L/'answers'/('L-'+suffix)/'allocation.csv').open()))
  diff=max(abs(q[r['node']]-float(r['demand_Lps'])) for r in rows)
  assert len(rows)==91 and diff<1e-8
  assert get(p,'select count(*) from meters')==[(24159,)]
  assert get(p,'select count(*) from point_valves')==[({'L1':5,'L2':0,'L3':3}[form],)]
  assert get(p,'select count(*) from emitters')==[(8,)]
  assert get(p,'select count(*) from link_vertices')==[(278,)]
  assert {x[0]:x[1:] for x in get(p,'select id,from_node,to_node,pump_curve,pump_pattern from links where link_type=1')}=={k:('R01','OUT','HV' if k=='V1' else 'HF','RUN'+k) for k in ['V1','F1','F2']}
  expected=lab.sections(ref)['[VERTICES]']
  from collections import defaultdict
  bend=defaultdict(list)
  for key,x,y in expected:bend[key].append((float(x),float(y)))
  print('bend error',max(math.dist((x,y),bend[key][seq]) for key,seq,x,y in get(p,'select link_id,seq,x,y from link_vertices')))
  print('demand',folder.name,len(rows),diff,'meters',get(p,'select count(*) from meters')[0][0], 'pumps',get(p,'select id,pump_curve,pump_pattern from links where link_type=1'))
 for name in ['ui-L1-high' ,'ui-L2-high','recheck/overwrite']:
  print(name,'controls',get(Path(name)/'network.enp','select count(*) from controls'))
 for n in ['live','recheck/convert','recheck/simple-line','recheck/simple-point']:
  p=Path(n)/'network.enp'
  ids={t[0] for t in get(p,'select id from nodes')}
  for ends in get(p,'select from_node,to_node from links'):ids.difference_update(ends)
  print(n,'orphan nodes',sorted(ids))
if __name__=='__main__':
 with TemporaryDirectory() as d:main(Path(d))
