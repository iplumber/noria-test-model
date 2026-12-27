from pathlib import Path
import shutil
s=Path('Audit.swift').read_text().replace('let c=NetworkSHPImportRules','let c=["ZQA":"NODE1","ZQB":"NODE2","ZQC":"CURVE","ZQD":"PATTERN","ZQE":"SETTING"].first(where:{ src.columns.contains($0.key) && ["上游节点":"NODE1","下游节点":"NODE2","扬程曲线":"CURVE","相对转速模式":"PATTERN","阀门设定":"SETTING"][f]==$0.value })?.key ?? NetworkSHPImportRules')
s=s.replace('for _ in 0..<(stages.contains("repeat") ? 2:1)','for i in 0..<(stages.contains("repeat") ? 3:1)').replace('path.appendingPathComponent("runtime.inc")','path.appendingPathComponent(i==2 ? "edited.inc":"runtime.inc")').replace(' where ["CONTROLS","STATUS","REPORT"].contains(item.section)',' where ["OPTIONS","CONTROLS"].contains(item.section)').replace('item.status,item.selected','item.status,item.oldValue,item.selected')
Path('Extra.swift').write_text(s)
for form in ['L1','L2']:
 f=Path('data')/form/'custom'
 shutil.copytree(f.parent/'high-15000',f)
 (f/'edited.inc').write_text((f/'runtime.inc').read_text().replace('35.24 AT','36.24 AT'))
 for name in ['pump','valve']:
  p=f/(name+'.dbf')
  if not p.exists():continue
  b=bytearray(p.read_bytes())
  for j in range(32,int.from_bytes(b[8:10],'little')-1,32):
   for k,col in enumerate([b'NODE1',b'NODE2',b'CURVE',b'PATTERN',b'SETTING']):
    if b[j:j+11].rstrip(b'\0')==col:b[j:j+11]=('ZQ'+chr(65+k)).encode().ljust(11,b'\0')
  p.write_bytes(b)
