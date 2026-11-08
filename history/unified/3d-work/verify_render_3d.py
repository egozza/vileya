from pathlib import Path
import json,collections,hashlib
import numpy as np
from PIL import Image,ImageDraw
from shapely.geometry import Polygon,Point,box,shape
from shapely.ops import unary_union
import ezdxf
P=Path('/Users/user/personal/house-vileya/unified');W=P/'3d-work'
m=json.loads((P/'model-3d.json').read_text());es=m['elements'];h=json.loads((W/'hatches.json').read_text())
def section(e,z):
 v=np.array(e['vertices']);pp=[]
 for f in e['faces']:
  t=v[f];pts=[]
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if abs(a[2]-z)<1e-5:pts.append(a[:2])
   if (a[2]-z)*(b[2]-z)<0:pts.append(a[:2]+(b[:2]-a[:2])*(z-a[2])/(b[2]-a[2]))
  if len(pts)>=2:
   from shapely.geometry import LineString
   pp.append(LineString(pts[:2]))
 from shapely.ops import polygonize
 from shapely import set_precision
 polys=list(polygonize(unary_union([set_precision(line,0.0001) for line in pp])))
 return unary_union([p for p in polys if sum(Polygon(q.exterior).contains(p.representative_point()) for q in polys if q!=p)%2==0])
r={'tests':[]}
def test(name,condition,value=None):
 r['tests'].append({'name':name,'passed':bool(condition),'value':value})
 if not condition:raise AssertionError(name+': '+str(value))
# Validate requested schema and exact enum fields.
allowed={'foundation','ground','first','second','roof','external'}
req={'id','name','floor','category','status','source','inferred','color','vertices','faces'}
test('unique_ids',len(set(e['id'] for e in es))==len(es))
test('schema',all(req<=e.keys() and e['floor'] in allowed and e['status'] in {'original','as_reported','proposed'} and type(e['inferred'])==bool for e in es))
# Compare actual model cross sections against source21/22, independent of builder.
for sheet,floor,z in [('21','first',500),('22','second',3500)]:
 source=unary_union([shape(a['geometry']).intersection(box(-100,-100,9300,9450)) for a in h[sheet] if a['layer']=='A-WALL'])
 model=unary_union([section(e,z) for e in es if e['floor']==floor and e['category']=='walls' and not e['inferred']])
 delta=source.symmetric_difference(model).area
 test('source_wall_cross_section_'+sheet,delta<.1,delta)
for op in m['metadata']['openings']:
 z=sum(op['z'])/2;p=box(*op['bounds_xy']).representative_point()
 # Triangulated extrusions are checked by section, not merely against source hatch.
 solids=unary_union([section(e,z) for e in es if e['floor']==op['floor'] and e['category'] in ['walls','lintel_zone']])
 test('void_'+str(len(r['tests'])),not solids.contains(p),{'floor':op['floor'],'kind':op['kind'],'point':[p.x,p.y,z]})
slab=next(e for e in es if e['name'].startswith('Исходное межэтажное'))
slabsec=section(slab,3100);source=shape(next(a['geometry'] for a in h['28'] if a['handle']=='148B'))
test('upper_slab_topology',slabsec.symmetric_difference(source).area<.1,slabsec.symmetric_difference(source).area)
# Stairwell is a boundary-connected notch, not an interior ring.
test('stairwell_not_filled',not slabsec.contains(Point(8000,4675)))
test('upper_slab_5_service_voids',len(source.interiors)==5,len(source.interiors))
test('seven_columns',len([e for e in es if e['category']=='columns'])==7)
test('middle_porch_column',any(np.allclose(np.mean(np.array(e['vertices'])[:,:2],axis=0),[4600,10575]) for e in es if e['category']=='columns'))
test('stair_tread_count',len([e for e in es if e['category']=='stairs'])==21)
collision_volume=0.0
for step in [e for e in es if e['category']=='stairs']:
 vv=np.array(step['vertices']);zlo=max(3000,float(vv[:,2].min()));zhi=min(3200,float(vv[:,2].max()))
 if zhi>zlo:collision_volume+=section(step,(zlo+zhi)/2).intersection(slabsec).area*(zhi-zlo)
test('stair_slab_no_solid_collision',collision_volume<1,collision_volume)
test('preserved_inputs',all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in json.loads((W/'input-hashes.json').read_text()).items()))
d=ezdxf.readfile(P/'house-3d.dxf');audit=d.audit();test('DXF_audit',not audit.errors and not audit.fixes,{'errors':len(audit.errors),'fixes':len(audit.fixes)})
test('DXF_faces_match_JSON',len(d.modelspace())==sum(len(e['faces']) for e in es))
test('DXF_original_on_reported_off',all(d.layers.get(f'{e["floor"]}__{e["category"]}__{e["status"]}').is_off()==(e['status']!='original') for e in es))
r['total']=len(r['tests']);r['passed']=sum(t['passed'] for t in r['tests']);(W/'independent-verification.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
# Accurate orthographic z-buffer (matplotlib's inter-collection painter order is insufficient).
def render(items,name,camera=(1,1,.85),width=1400,height=1200):
 cam=np.array(camera,dtype=float);cam/=np.linalg.norm(cam);right=np.cross([0,0,1],cam);right/=np.linalg.norm(right);up=np.cross(cam,right)
 M=np.stack([right,up,cam],axis=1)
 vs=np.array([p for e in items for p in e['vertices']]);pr=vs@M;lo=pr[:,:2].min(0);hi=pr[:,:2].max(0);scale=min((width-150)/(hi[0]-lo[0]),(height-170)/(hi[1]-lo[1]));center=(hi+lo)/2
 image=np.full((height,width,3),245,dtype=np.uint8);zb=np.full((height,width),-np.inf)
 for e in items:
  vv=np.array(e['vertices']);proj=vv@M;proj[:,0]=(proj[:,0]-center[0])*scale+width/2;proj[:,1]=height/2+40-(proj[:,1]-center[1])*scale
  base=np.array([int(e['color'][i:i+2],16) for i in [1,3,5]])
  for f in e['faces']:
   t=proj[f];orig=vv[f];a,b,c=t;den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
   if abs(den)<1e-7:continue
   x0=max(0,int(np.floor(t[:,0].min())));x1=min(width-1,int(np.ceil(t[:,0].max())));y0=max(0,int(np.floor(t[:,1].min())));y1=min(height-1,int(np.ceil(t[:,1].max())))
   if x1<x0 or y1<y0:continue
   yy,xx=np.mgrid[y0:y1+1,x0:x1+1];w1=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den;w2=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den;w3=1-w1-w2;dep=w1*a[2]+w2*b[2]+w3*c[2]
   mask=(w1>=-1e-7)&(w2>=-1e-7)&(w3>=-1e-7)&(dep>zb[y0:y1+1,x0:x1+1]);normal=np.cross(orig[1]-orig[0],orig[2]-orig[0]);normal/=max(1e-9,np.linalg.norm(normal));shade=.58+.42*abs(np.dot(normal,np.array([.35,.45,.82])))
   image[y0:y1+1,x0:x1+1][mask]=np.clip(base*shade,0,255).astype(np.uint8);zb[y0:y1+1,x0:x1+1][mask]=dep[mask]
 im=Image.fromarray(image);draw=ImageDraw.Draw(im);draw.text((30,25),name+' | mm | original reconstruction, not surveyed',fill='#333333');im.save(W/(name+'.png'))
original=[e for e in es if e['status']=='original']
render(original,'house-3d');render(original,'house-3d-terrace',(-1,-1,.7));render([e for e in original if e['floor']!='roof'],'house-3d-open')
for floor in ['foundation','ground','first','second','roof','external']:
 selected=[e for e in original if e['floor']==floor]
 render(selected,'floor-'+floor,(1,1,2.0))
# Cut away upper slab for first-floor inspection only; no model geometry changed.
render([e for e in original if e['floor']=='first' and e['category']!='slab'],'floor-first-walls',(1,1,2.0))
render([e for e in original if e['floor']=='second'],'floor-second-top',(0,-.01,1))
print(json.dumps({'tests':r['total'],'passed':r['passed'],'snapshots':'z-buffer generated'},ensure_ascii=False))
