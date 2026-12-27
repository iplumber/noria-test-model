"""Read only. Run after check.py and compare.py, in the evidence folder."""
from check import *
from compare import table
def controls(rows):
 def normalized(r):
  link,key,v,at,time,stamp=r
  assert (link.upper(),at.upper(),time.upper())==('LINK','AT','TIME')
  hh,mm,*ss=map(int,stamp.split(':'))
  return key,float(v),hh*3600+mm*60+sum(ss)
 assert list(map(normalized,rows))==[('PRV_N',35.24,25200),('PRV_N',29.24,82800),('PRV_S',36.78,25200),('PRV_S',30.78,82800)]
def validate(tmp):
 lab.pumps.compile_tools(tmp)
 for load in ['high-15000','low-6000']:
  level=load.split('-')[0]
  old=Path('old-L1-'+level)
  ui=Path('ui-L1-'+level)
  ref=(L/'desktop-v1/data/reference'/('L1-'+load+'.inp')).read_text()
  references={e:run(tmp,ref,e) for e in ('ep22','ep30')}
  obs=list(readings(load))
  def check_trace(name,x,e):
   dp,dq=[delta(x,references[e],k)[0] for k in ('N','L')]
   err=max(abs(x[t][k][n]-v) for t,k,n,v in obs)
   assert max(dp,dq,err)<.01,(name,dp,dq,err)
   print(name,e,'dP dQ maxObs',*(round(v,8) for v in (dp,dq,err)))
   for node in ['DN_N','DN_S']:
    p=[x[t]['N'][node] for t in (24300,25200,81900,82800)]
    print(node,'06:45 07:00 22:45 23:00',*(round(v,6) for v in p))
    assert p[1]-p[0]>5.9 and p[2]-p[3]>5.9
  for folder in [old,ui]+[Path('recheck')/(f+'-'+level) for f in ('L1','L2','L3')]:
   for p in sorted(folder.glob('*.enp')):
    if p.name=='gis.enp':continue
    controls([r[0].split() for r in get(p,'select text from controls order by idx')])
    if folder in [old,ui]:check_trace(p,decode(p),'ep30')
    print('DB controls PASS',p)
   for f in sorted(folder.glob('*22.inp')):
    text=f.read_text()
    controls(table(text)['[CONTROLS]'])
    if folder in [old,ui]:
     for e in references:check_trace(f,run(tmp,text,e),e)
  for form in ['L1','L2','L3']:
   log=Path('recheck/'+form+'-'+level+'.log').read_text()
   assert log.count('updated: 0, same: 37, skipped: 0, failed: 0, issues: [], unchanged: true')==1
  log=Path('old-L2-'+level+'.log').read_text()
  assert log.count('result true message none accuracy 1e-05')==2
  assert 'updated: 1, same: 36' in log and 'accuracy 2e-05' in log
 assert 'edited false' in Path('clean.log').read_text() and 'byte-identical' in Path('clean.log').read_text()
 stats=[r.split() for r in Path('results.txt').read_text().splitlines() if 'SCADA_FAIL' in r]
 assert len(stats)==52 and all(r[-1]=='0' and max(float(r[3]),float(r[5]))<.01 for r in stats)
 stats=[r for r in stats if r[1]=='ui']
 assert len(stats)==12
 print('UI max dP dQ',*(max(float(r[i]) for r in stats) for i in [3,5]))
 rows=[r.split() for r in Path('compare.txt').read_text().splitlines() if 'vsL2,cross' in r]
 assert len(rows)==36 and all(r[3]=='PASS' for r in rows)
 uirows=[r for r in rows if r[1]=='network_epanet22.inp']
 assert len(uirows)==12
 print('UI max vsL2,cross,city,zone',*(max(abs(float(r[i])) for r in uirows) for i in range(-8,-2)))
 print('B E PASS')
if __name__=='__main__':
 with TemporaryDirectory() as d:validate(Path(d))
