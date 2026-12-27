from verify import *
import re
for path in sorted(Path(sys.argv[1]).resolve().glob("*.enp")):
    print(path.name)
    check(districts(path)==0,"coordinates")
    rings={}
    for k,w,g in read(path,"select district_id,boundary,geometry from districts"):
        rings[k]=json.loads(g)["coordinates"][0]
        check([list(map(float,r.split())) for r in re.split(r'[()]',w)[2].split(',')]==rings[k],k)
    def area(x,y):
        return [k for k in rings if k not in ('high','low') and contains(rings[k],x,y)]
    print("WKT = GeoJSON",sum(map(len,rings.values())),rings["high"][31])
    def rows(file,sql):
        return sorted(read(file,sql))
    for sql,n in [('select link_id,seq,x,y from link_vertices',278),('select id,x,y from nodes',112),('select id,from_node,to_node from links',156),('select meter_id,node_id,x,y from meters',24159)]:
        actual=rows(path,sql)
        check(len(actual)==n and actual==rows(HERE/"desktop"/path.name,sql),sql)
    session=plistlib.loads(attachment(path,'noria_persisted_session_v1'))
    with ZipFile(L/"L-high-15000.zip") as z:
        revenue(path,z)
        if path.name=='Bagua-L-high-v1.enp': monitoring(path,z,session)
        dma={r["node"]:r["dma"] for r in records(z,"nodes")}
        meters={r["用水编号"]:r["表位"] for r in records(z,"revenue")}
    diff={}
    for m,node,x,y in actual:
        a,=area(x,y)
        if a!=dma[node]:diff[meters[m]]=(dma[node],a)
        if m in ('A13646','A13680','A13683','A13744','A16203','A16211'):print(m,node,a)
    expected={r["point"]:(r["dma"],r["spatial_dma"]) for r in table(DATA/"L-high-15000-exceptions.csv")}
    check(len(diff)==311 and diff==expected,'service connections')
    print('PASS 311 original exceptions preserved, 278 bends unchanged')
