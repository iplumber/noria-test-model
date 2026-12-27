"""Read the archived L-REV01 desktop run. A failed hydraulic check returns 1."""
import json, math, sqlite3, struct, subprocess, sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
from verify import check_export, check_enp, lab, L, CASES, require, rows, unique, litres

def query(path, sql):
    con = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()

def equipment(path):
    tank = query(path, "select init_level from nodes where id='T1'")
    pumps = query(path, "select id,pump_curve,pump_pattern,pump_power from links where link_type=1 order by id")
    valves = query(path, "select id,minor_loss from links where link_type=2 order by id")
    print(path.name, tank, pumps, valves)
    return tank, pumps, valves

def billing(case, path):
    with ZipFile(L/(case+'.zip')) as z:
        bills = unique(rows(z.read('revenue.csv')), '用水编号')
        nodes = unique(rows(z.read('nodes.csv')), 'node')
    zones = L/'zones-v1/data'
    cross = unique(rows((zones/(case+'-exceptions.csv')).read_bytes()), 'point')
    require(len(cross)==311, 'cross-zone count')
    totals, counts, dma, roles = (Counter() for _ in range(4))
    zeros = 0
    for mid,node,x,y,body in query(path, 'select meter_id,node_id,x,y,properties from meters'):
        ext = json.loads(body)['ext']
        b = bills.pop(mid)
        role,point = ext['meteringRole'],ext['servicePointId']
        require((ext['waterUseNumber'],role,point,node,x,y,ext['districtNote']) ==
                (mid,b['计量角色'],b['表位'],b['关联节点'],float(b['x']),float(b['y']),b['分区']),mid)
        if point in cross:
            require(cross.pop(point)['node']==node, point)
        roles[role]+=1
        if role!='MASTER':
            amount = litres(str(ext['dailyUsageRemote']))
            zeros += amount==0
            counts[node]+=1
            totals[node]+=amount
            dma[nodes[node]['dma']]+=amount
    require(not bills and not cross and zeros==1200 and roles==dict(DIRECT=4851,SUB=19173,MASTER=135),case)
    require(dma=={r['dma']:int(r['net_L']) for r in rows((zones/(case+'-summary.csv')).read_bytes())},'DMA')
    actual = {k:(q,p) for k,q,p in query(path, 'select id,base_demand,demand_pattern from nodes')}
    expected = rows((D.parent/'fixtures'/case/'expected.csv').read_bytes())
    errors=[]
    for r in expected:
        k=r['node']
        q,p=actual[k]
        require((totals[k], counts[k], p)==(int(r['litres']),int(r['accounts']),r['profile']),k)
        errors.append(abs(q-float(r['demand_Lps'])))
    require(len(errors)==len(totals)==91 and max(errors)<1e-8,case)
    print(roles,'zero',zeros,'311 retained',sorted(dma.items()),'max L/s',max(errors))

def simulation(case, tmp, path):
    ref=lab.pumps.run(tmp,(L/'answers'/case/'network.inp').read_text(),'ep30')
    inp=D/'desktop'/(path.stem+'_epanet22.inp')
    code=subprocess.run([tmp/'ep22',inp],cwd=tmp,capture_output=True)
    print('ep22 exit:',code.returncode,code.stderr.decode().strip())
    if code.returncode:
        print((tmp/'bagua22.rpt').read_text().split('*****\n')[-1].strip()[-200:])
    run=lab.pumps.run(tmp,inp.read_text(),'ep30')
    blob=query(Path(str(path)+'-ts'),"select data from attachments where name='noria_persisted_timeseries_v1'")[0][0]
    require(struct.unpack_from('<4s4I',blob)==(b'NRTS',2,97,112,156),case)
    times=struct.unpack_from('<97i',blob,20)
    require(times==tuple(range(0,86401,900))==tuple(run)==tuple(ref),case)
    sections=lab.sections(inp.read_text())
    ok=code.returncode==0
    for key,offset,kinds in [('N',408,['JUNCTIONS','RESERVOIRS','TANKS']),('L',408+16*10864,['PIPES','PUMPS','VALVES'])]:
        ids=[r[0] for kind in kinds for r in sections['['+kind+']']]
        values=struct.unpack_from('<%df'%(97*len(ids)),blob,offset)
        require(all(map(math.isfinite,values)),key)
        for source in ('desktop','export'):
            diff=max((abs((values[i*len(ids)+j] if source=='desktop' else run[t][key][k])-ref[t][key][k]),t,k)
                     for i,t in enumerate(times) for j,k in enumerate(ids))
            print(source,'vs reference 3.0',key,'max,second,ID',diff)
            ok &= diff[0]<.01
    return ok

# Retain the previous campaign's billing and NRTS checks above for direct comparison.
from hashlib import sha256
old=D.parent/'verified-20261220'
inputs={line[66:]:line[:64] for line in (D/'inputs.sha256').read_text().splitlines()}

def preserved(before,after,eq):
    require(equipment(after)==eq, after)
    for table in ('controls','emitters','link_vertices','curves','patterns'):
        sql='select * from '+table+' order by 1,2'
        require(query(after,sql)==query(before,sql),(after,table))
    sql="select elevation,init_level,min_level,max_level,diameter from nodes where id='T1'"
    require(query(after,sql)==query(before,sql),after)

with TemporaryDirectory() as temp:
    tmp=Path(temp)
    lab.pumps.compile_tools(tmp)
    for case,level in zip(CASES,('high','low')):
        pre=old/'isolation'/(level+'-cancel.enp')
        require(sha256(pre.read_bytes()).hexdigest()==inputs[level+'.enp']==(D/(level+'-unsaved.txt')).read_text()[:64],level)
        check_enp(pre,case,False)
        eq=equipment(pre)
        for name in (level,case):
            print('CASE',case,name)
            for stage in ('first','desktop'):
                path=D/stage/(name+'.enp')
                print(stage)
                check_enp(path,case,True)
                preserved(pre,path,eq)
                billing(case,path)
            export=D/'desktop'/(name+'_epanet22.inp')
            fixture=D.parent/'fixtures'/case
            base=lab.sections((fixture/'before.inp').read_text())
            data=lab.sections(export.read_text())
            for key in ('[TANKS]','[PUMPS]'):
                require(base[key]==data[key],key)
            key='[EMITTERS]'
            require(len(data[key])==len(base[key])==8,key)
            for (node,q),(out,value) in zip(base[key],data[key]):
                require(node==out and format(float(value),'.12f')==q.ljust(14,'0'),node)
            print('emitter export max abs at full precision',max(abs(float(a[1])-float(b[1])) for a,b in zip(base[key],data[key])))
            for key in ('[VALVES]',):
                require([(r[:-1],float(r[-1])) for r in base[key]]==
                        [(r[:-1],float(r[-1])) for r in data[key]],key)
            require([[r[0].title(),*r[1:-1],r[-1]+':00'] for r in base['[CONTROLS]']]==data['[CONTROLS]'],'controls')
            nodes={r[0]:r for r in data['[JUNCTIONS]']}
            errors=[]
            for row in rows((fixture/'expected.csv').read_bytes()):
                node=nodes[row['node']]
                require(node[3]==row['profile'],node)
                errors.append(abs(float(node[2])-float(row['demand_Lps'])))
            require(len(errors)==91 and max(errors)<1e-8,'export demand')
            print('export equipment, controls, emitters and profiles OK, max L/s',max(errors))
            check_export(export,case)
            require(simulation(case,tmp,path),path)
        sql='select id,base_demand from nodes where demand_pattern is not null order by id'
        a,b=[dict(query(D/'desktop'/(k+'.enp'),sql)) for k in (level,case)]
        require(a.keys()==b.keys(),case)
        err=max(abs(a[k]-b[k]) for k in a)
        require(err<1e-8,case)
        print('max difference between paths L/s',err)

empty=old/'checks/empty.enp'
for name in ('sample','mismatch','pending','mixed'):
    p=D/'checks'/(name+'.enp')
    assigned=query(p,"select id,base_demand from nodes where base_demand!=0 and demand_pattern!='OTHER'")
    print(name,assigned)
    if name=='sample':
        require(len(assigned)==1 and assigned[0][0]=='J1939924903' and abs(assigned[0][1]-39039/86400)<1e-8,name)
        preserved(empty,p,equipment(empty))
    else:
        require(not assigned and sha256(p.read_bytes()).hexdigest()==inputs[p.name],name)
print('PASS billing, equipment, saved timeseries, exports and regression controls')
