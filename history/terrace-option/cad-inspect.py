from pathlib import Path
import ezdxf,json,collections,hashlib
P=Path('/Users/user/personal/house-vileya'); O=P/'terrace-option'; ox=-3911.62735669265; oy=5434.679927429498
res={}
for n in ['4','5','17','21','22','28','10','11','35']:
 f=P/'extracted'/f'{n}-Вид-1.dxf'
 if not f.exists():continue
 d=ezdxf.readfile(f); rows=[]
 for e in d.modelspace():
  t=e.dxftype(); row={'handle':e.dxf.handle,'type':t,'layer':e.dxf.layer}
  if t=='LINE':row['points']=[[round(v.x-ox,3),round(oy-v.y,3)] for v in [e.dxf.start,e.dxf.end]]
  elif t=='LWPOLYLINE':row['points']=[[round(v[0]-ox,3),round(oy-v[1],3)] for v in e.get_points()]
  elif t=='INSERT':row.update(name=e.dxf.name,point=[round(e.dxf.insert.x-ox,3),round(oy-e.dxf.insert.y,3)])
  elif t=='HATCH':
   row['paths']=[]
   for path in e.paths:
    if hasattr(path,'vertices'):row['paths'].append([[round(v[0]-ox,3),round(oy-v[1],3)] for v in path.vertices])
    elif hasattr(path,'edges'):row['paths'].append([[round(v.start[0]-ox,3),round(oy-v.start[1],3)] for v in path.edges if hasattr(v,'start')])
  else:continue
  rows.append(row)
 res[n]=rows
 print(n,collections.Counter(r['type'] for r in rows))
 if n in ['4','21']:
  for r in rows:
   pts=r.get('points',sum(r.get('paths',[]),[]))
   if (r['layer']=='A-COLS') or (pts and all(v[1]<-100 or v[1]>9450 for v in pts) and r['layer'] in ['A-WALL','A-WALL-PATT','A-FLOR-PATT']):print(r)
(O/'cad-source-geometry.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
hashes={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for root in [P,Path('/Users/user/Downloads/вилея.dwg')] for f in root.rglob('*') if f.is_file() and 'terrace-option' not in f.parts and '__pycache__' not in f.parts}
(O/'cad-original-hashes.json').write_text(json.dumps(hashes,ensure_ascii=False,indent=2))
print('hashes',len(hashes))
