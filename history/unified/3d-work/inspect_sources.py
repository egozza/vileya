from pathlib import Path
import json,ezdxf,collections
from ezdxf import path,bbox
from shapely.geometry import Polygon,mapping
from shapely.ops import unary_union
P=Path('/Users/user/personal/house-vileya');O=P/'unified/3d-work';ox=-3911.62735669265;oy=5434.679927429498
out={}
for n in [4,5,17,20,21,22,28,35]:
 d=ezdxf.readfile(P/'extracted'/f'{n}-Вид-1.dxf');rows=[]
 for e in d.modelspace().query('HATCH'):
  polys=[]
  for q in path.from_hatch(e):
   pts=[(round(v.x-ox,5),round(oy-v.y,5)) for v in q.flattening(0.5)]
   if len(pts)>3:
    g=Polygon(pts).buffer(0)
    if not g.is_empty and not any(g.equals(prev) for prev in polys):polys.append(g)
  # DXF boundary loop nesting: XOR handles voids and islands
  g=Polygon()
  for poly in polys:g=g.symmetric_difference(poly)
  rows.append(dict(handle=e.dxf.handle,layer=e.dxf.layer,geometry=mapping(g),area=g.area,bounds=g.bounds))
 out[str(n)]=rows
(O/'hatches.json').write_text(json.dumps(out))
for n,hs in out.items():
 if n in ['17','20','28']:
  print('SHEET',n)
  for r in hs:print(r['handle'],r['layer'],round(r['area']),r['bounds'],r['geometry']['type'])
for n in [35]:
 d=ezdxf.readfile(P/'extracted'/f'{n}-Вид-1.dxf');print('ROOF LONG LINES')
 for e in d.modelspace().query('LINE'):
  a=e.dxf.start;b=e.dxf.end
  if (b-a).magnitude>4500:print(e.dxf.handle,e.dxf.layer,[(round(v.x-ox,1),round(oy-v.y,1)) for v in [a,b]])
