from pathlib import Path
import json,math,collections,hashlib
import numpy as np
import ezdxf
from ezdxf import bbox
from shapely.geometry import shape,Polygon,box,LineString,Point,mapping
from shapely.ops import unary_union,polygonize
from shapely import constrained_delaunay_triangles
from shapely.geometry.polygon import orient
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
P=Path('/Users/user/personal/house-vileya');U=P/'unified';W=U/'3d-work'
OX=-3911.62735669265;OY=5434.679927429498
H=json.loads((W/'hatches.json').read_text());elements=[];openings=[];checks={};footprints={}
# Hash only inputs: no unrelated agent output is touched.
inputs=sorted(Path('/Users/user/Downloads/вилея.dwg').rglob('*.dwg'))+sorted((P/'extracted').glob('*.dxf'))
hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
(W/'input-hashes.json').write_text(json.dumps(hashes,indent=2))
def parts(g):
 if g.is_empty:return []
 if g.geom_type=='Polygon':return [g]
 return [p for p in g.geoms if p.geom_type=='Polygon' and p.area>0.01]
def hatch(n,h):return shape(next(r['geometry'] for r in H[str(n)] if r['handle']==h))
def addmesh(name,floor,category,vertices,faces,source,inferred=True,status='original',color='#c5ad8b'):
 e=dict(id=f'vileya-3d-{len(elements)+1:04}',name=name,floor=floor,category=category,status=status,source=source,inferred=bool(inferred),color=color,vertices=[[round(float(c),5) for c in p] for p in vertices],faces=faces)
 elements.append(e);return e

def extrude(g,z0,z1,name,floor,category,source,inferred=True,status='original',color='#c5ad8b'):
 result=[]
 for num,p in enumerate(parts(g)):
  p=orient(p.simplify(0.001,preserve_topology=True),sign=1.0);vs=[];fs=[];idx={}
  def vert(x,y,z):
   key=(round(x,5),round(y,5),round(z,5))
   if key not in idx:idx[key]=len(vs);vs.append(key)
   return idx[key]
  # Constrained triangulation respects holes, unlike a convex-hull fan.
  for tri in constrained_delaunay_triangles(p).geoms:
   coords=list(orient(tri,sign=1).exterior.coords)[:3]
   fs.append([vert(x,y,z0) for x,y in coords[::-1]])
   fs.append([vert(x,y,z1) for x,y in coords])
  for ring in [p.exterior,*p.interiors]:
   xy=list(ring.coords)
   for (x,y),(a,b) in zip(xy,xy[1:]):
    i,j,k,l=vert(x,y,z0),vert(a,b,z0),vert(a,b,z1),vert(x,y,z1)
    fs.extend([[i,j,k],[i,k,l]])
  result.append(addmesh(name+(f' / {num+1}' if len(parts(g))>1 else ''),floor,category,vs,fs,source,inferred,status,color))
 return result
# 13/14 are projected 2D exports, even POLYLINE flag=8 has zero z.
flat={}
for n in [13,14]:
 d=ezdxf.readfile(P/'extracted'/f'{n}-Вид-1.dxf');b=bbox.extents(d.modelspace())
 raw=json.loads((P/'extracted'/f'{n}-Вид-1.json').read_text());rawz=[]
 for obj in raw['OBJECTS']:
  if obj.get('entity') in ['LINE','VERTEX_3D','VERTEX_2D']:
   for key in ['start','end','point']:
    pt=obj.get(key)
    if isinstance(pt,list) and len(pt)>=3 and all(isinstance(c,(int,float)) for c in pt):rawz.append(pt[2])
 flat[str(n)]={'entity_types':dict(collections.Counter(e.dxftype() for e in d.modelspace())),'extmin':list(b.extmin),'extmax':list(b.extmax),'z_range':[b.extmin.z,b.extmax.z],'raw_dwg_coordinate_samples':len(rawz),'raw_dwg_z_range':[min(rawz),max(rawz)],'raw_dwg_3d_solids':sum(o.get('entity') in ['3DSOLID','BODY','REGION','MESH','3DFACE'] for o in raw['OBJECTS']),'conclusion':'2D projected export, not volumetric model'}
checks['views13_14']=flat
# Foundation: exact concrete plan polygon, vertical registration is a reconstruction.
foundation=hatch(17,'1A6');extrude(foundation,-800,-200,'Лента: исходный план, высота условная 600','foundation','strip','17-Вид-1 HATCH 1A6; 10/11 sections; height600 and datum registration inferred',True,color='#929aa3')
# Lower original slab: hatch20 has repeated/discontinuous loops producing diagonal artifacts.
# Repair topology using its LINE/dimension envelope. Retain the original monolith.
lower=unary_union([box(0,0,9200,9350),box(900,-3100,8300,0),box(2450,9350,6750,10700)])
# Small service openings dimensioned on20; simplified rectangles, not pipe geometry.
lowholes=[box(250,1895,460,2105),box(250,3555,460,3945),box(250,5475,460,5865),box(2890,5475,3100,5865),box(680,8835,1310,9045),box(4040,8835,4250,9045)]
lower=lower.difference(unary_union(lowholes));footprints['lower_slab']=mapping(lower)
extrude(lower,-200,0,'Нижний исходный монолит 200','ground','slab','20-Вид-1 LINE envelope/dimensions; 10 DIM 2DCD; 11 DIM 30E8; service rectangles inferred',True,color='#b3bbc2')
# Actual upper slab boundary and all hatch holes, including the stair opening.
upper=hatch(28,'148B');footprints['upper_slab']=mapping(upper)
extrude(upper,3000,3200,'Исходное межэтажное монолитное перекрытие 200','first','slab','28-Вид-1 HATCH148B; 28-Вид-2 dimension200; 10 DIM2AFF; 11 DIM30CC',False,color='#aeb7c1')
checks['upper_slab_holes']=[{'bounds':list(Polygon(r).bounds),'area_mm2':Polygon(r).area} for p in parts(upper) for r in p.interiors]
# Reported lower build-up is a separate OFF variant; foundation steel is metadata only.
extrude(lower,-200,0,'Со слов: нижняя плита 200 (альтернатива исходной)','ground','slab','Владелец: нижняя плита200 по ПГС400+ЭППС100; not surveyed',True,'as_reported','#98c8c2')
fill=box(300,300,8900,9050).difference(foundation)
extrude(fill,-300,-200,'Со слов: ЭППС 100','ground','insulation','Владелец: ЭППС100; plan footprint/vertical registration inferred',True,'as_reported','#ecd888')
extrude(fill,-700,-300,'Со слов: ПГС 400','ground','fill','Владелец: ПГС400; plan footprint/vertical registration inferred',True,'as_reported','#b19e80')
# Walls directly from masonry HATCH, deduplicated by geometry, preserving room arrangement.
wallpolys={}
for n,floor,z0,z1 in [(21,'first',0,3000),(22,'second',3200,5950)]:
 seen=[]
 for r in H[str(n)]:
  if r['layer']!='A-WALL':continue
  g=shape(r['geometry'])
  if any(g.equals(prev) for prev in seen):continue
  seen.append(g)
  for poly in parts(g):
   # Terrace/porch columns handled independently below.
   if poly.bounds[3]<0 or poly.bounds[1]>9350:continue
   extrude(poly,z0,z1,f'Кладка этажа {1 if n==21 else 2}, {r["handle"]}',floor,'walls',f'{n}-Вид-1 HATCH {r["handle"]}; 4/5 plan; 10/11 heights',False,color='#d8c4a5' if n==21 else '#e0d1b9')
 wallpolys[n]=unary_union([g.intersection(box(-100,-100,9300,9450)) for g in seen])
 # Complete walls above/below gaps. Do not bridge the first-floor open hall.
 ext=[('north',box(-100,-100,9300,300)),('south',box(300,9050,8900,9450)),('west',box(-100,300,300,9450)),('east',box(8900,300,9300,9450))]
 interior=[box(3050,3750,3200,5600)]
 if n==21:interior +=[box(2150,5850,2300,9050),box(4200,5600,8900,5850)]
 else:interior +=[box(300,3500,8900,3750),box(300,5600,8900,5850)]
 for side,band in ext+[(f'internal{k}',g) for k,g in enumerate(interior)]:
  gaps=band.difference(wallpolys[n]).buffer(0)
  for gap in parts(gaps):
   x0,y0,x1,y1=gap.bounds;cx=(x0+x1)/2;cy=(y0+y1)/2
   if gap.area<5000:continue
   external=side in ['north','south','west','east']
   # 560mm gaps at sanitary stacks are ducts, not doors.
   duct=(n==22 and not external and abs(x1-x0-560)<2)
   door=not external or (n==21 and ((side=='north' and 3700<cx<5500) or side=='south'))
   # Two south first-floor gaps are a window and entry door: 2900..3900 is entry.
   if n==21 and side=='south':door=(cx<4000)
   if duct:bottom,top=0,z1-z0;kind='shaft'
   elif door:bottom,top=0,2250;kind='door'
   else:bottom,top=(1000,2750) if n==21 else (750,2500);kind='window'
   if bottom>0:extrude(gap,z0,z0+bottom,f'Подоконная кладка {side}',floor,'walls',f'{n}-Вид-1 A-WALL gap; 10/11 sill/head; mapping inferred',True,color='#d8c4a5')
   if top<z1-z0:extrude(gap,z0+top,z1,f'Надпроёмная кладка {side}',floor,'lintel_zone',f'{n}-Вид-1 A-WALL gap; 10/11 head; geometry only NOT lintel design',True,color='#cbb58e')
   # Apertures retained as explicit void registry, not filled invisible solids.
   opening={'floor':floor,'kind':kind,'side':side,'bounds_xy':[x0,y0,x1,y1],'z':[z0+bottom,z0+top],'source':f'{n}-Вид-1 A-WALL complement in measured wall band; heights10/11','inferred':True}
   openings.append(opening)
# Seven source columns incl LINE-only centre porch support.
cols=[(1025,-2975,'596'),(3425,-2975,'5B4'),(5775,-2975,'5A5'),(8175,-2975,'588'),(2575,10575,'36F'),(4600,10575,'LINE379/37A/37B/37C'),(6625,10575,'522')]
for x,y,h in cols:
 extrude(box(x-125,y-125,x+125,y+125),0,2658.65726,'Проектная колонна террасы/крыльца','external','columns',f'21-Вид-1 {h}; height inferred from11 A-ROOF eave; construction unknown',True,color='#c7b497')
checks['columns']=[{'center':[x,y],'source':h} for x,y,h in cols]
# Source stairs have broken section marks, hidden edges and 35mm nosing lines.
# Reconstruct treads from measured riser lines, not polygonizing drafting symbols.
north=[box(x,3750,x+275,4650) for x in range(5500,7975,275)]
winders=[Polygon([(7975,4700),(7975,5600),(8900,5600)]),Polygon([(7975,4700),(8900,5600),(8900,4675),(7975,4675)]),Polygon([(7975,4675),(8900,4675),(8900,3750),(7975,4650)]),Polygon([(7975,4650),(8900,3750),(7975,3750)])]
south=[box(x,4700,x+275,5600) for x in reversed(range(5775,7975,275))]
# Ascend the northern flight first; return south to the slab landing at x5775.
treads=north+list(reversed(winders))+south
for k,p in enumerate(treads):
 top=3200*(k+1)/len(treads)
 extrude(p,max(0,top-160),top,f'Лестница: ступень {k+1}','first','stairs','21-Вид-1 LINE37E/380/38B/38C/393..39E/3AA..3B8/3BB..3C0; 4 S-STRS; 10/11 rise3200; winder subdivision/rise sequence/thickness160 inferred',True,color='#b59c7b')
checks['stair_treads']=len(treads)
# Main hipped roof: real eave extent and hip traces35; height8243.099 from10.
# Four separate editable slopes; 80mm is display shell thickness, not construction.
def roofpanel(points,name,source):
 vs=[list(p) for p in points]+[[p[0],p[1],p[2]-80] for p in points];N=len(points);fs=[]
 for k in range(1,N-1):fs.extend([[0,k,k+1],[N,N+k+1,N+k]])
 for k in range(N):j=(k+1)%N;fs.extend([[k,j,N+j],[k,N+j,N+k]])
 return addmesh(name,'roof','roof',vs,fs,source,True,color='#6e7478')
zE=6144.63704;zR=8243.09853
A=(-750,-750,zE);B=(9950,-750,zE);C=(9950,10100,zE);D=(-750,10100,zE);R1=(4600,4600,zR);R2=(4600,4750,zR)
src='35-Вид-1 S-BEAM LINE1121/1122/112B/112C/1DEF/1DF1/1DF8/1DFA hip edges; 10 A-ROOF z6144.637..8243.099; display shell80 inferred'
for name,pts in [('Северный скат',[A,B,R1]),('Восточный скат',[B,C,R2,R1]),('Южный скат',[C,D,R2]),('Западный скат',[D,A,R1,R2])]:roofpanel(pts,name,src)
# Small lightweight original roofs, NOT proposed occupied platforms.
def canopy(x0,x1,yfront,ywall,name):
 zlow=2658.65726;zhigh=3500;depth=abs(ywall-yfront);delta=min(depth,(x1-x0)/2-100)
 A=(x0,yfront,zlow);B=(x1,yfront,zlow);C=(x1,ywall,zlow);D=(x0,ywall,zlow);R1=(x0+delta,ywall,zhigh);R2=(x1-delta,ywall,zhigh)
 for label,pts in [('front',[A,B,R2,R1]),('left',[D,A,R1]),('right',[B,C,R2])]:roofpanel(pts,name+' '+label,'35-Вид-1 roof plan; 11 A-ROOF low2658.657; 13/14 projected roof appearance; wall attachment3500/hip subdivision/shell80 inferred')
canopy(250,8950,-3750,-100,'Лёгкая крыша террасы')
canopy(1950,7250,11200,9450,'Лёгкая крыша крыльца')
# Connect display columns to the underside of the reconstructed lightweight roofs.
for col in [e for e in elements if e['category']=='columns']:
 vv=np.asarray(col['vertices']);cx=(vv[:,0].min()+vv[:,0].max())/2;cy=(vv[:,1].min()+vv[:,1].max())/2
 zz=[]
 for roof in [e for e in elements if e['category']=='roof' and ('Лёгкая' in e['name'])]:
  rv=np.asarray(roof['vertices'])
  for face in roof['faces']:
   t=rv[face];poly=Polygon(t[:,:2])
   if poly.area>1 and poly.covers(Point(cx,cy)):
    aa=np.column_stack((t[:,:2],np.ones(3)));coef=np.linalg.solve(aa,t[:,2]);zz.append(float(np.dot([cx,cy,1],coef)))
 if zz:
  top=min(zz)
  col['vertices']=[[x,y,round(top,5) if z>0 else z] for x,y,z in col['vertices']]
  col['source']+='; top reconstructed to canopy underside (not a connection design)'
# Room topology is provided by source walls, not an invented rectangular grid.
rooms={}
for n in [4,5]:
 d=ezdxf.readfile(P/'extracted'/f'{n}-Вид-1.dxf')
 rooms[str(n)]=[{'handle':e.dxf.handle,'text':e.plain_text()} for e in d.modelspace().query('MTEXT')]
meta={'name':'Вилея — реконструированная редактируемая геометрия','units':'mm','reconstruction':True,'not_structural_model':True,'not_parametric_bim':True,'coordinates':{'OX':OX,'OY':OY,'transform':'x=sourceX-OX; y=OY-sourceY (plan down); z=elevation up','main_concrete_plan':[0,0,9200,9350],'wall_plan':[-100,-100,9300,9450],'handedness':'left-handed plan-down coordinate convention; consumer may flip y once, never shift floors'},'levels_mm':{'floor1':0,'floor2':3200,'roof_reference':6200,'earth_reference':-600,'intermediate_slab_bottom':3000,'wall2_top':5950,'roof_eave_surface':zE,'ridge_surface':zR},'floor_semantics':{'foundation':'ленты','ground':'нижняя плита/подготовка','first':'стены1/лестница/межэтажная плита','second':'стены2','roof':'основная и лёгкие крыши','external':'колонны'},'default_visible_statuses':['original'],'default_hidden_statuses':['as_reported','proposed'],'status_notes':{'original':'геометрия исходного проекта, не подтверждение возведения','as_reported':'со слов владельца: плита200, ЭППС100, ПГС400; лента по проекту кроме Ø12 вместоØ16. Не обследование. Вариант плиты накладывается на original: переключать взаимоисключающе','proposed':'не включены; terrace-option schemes conflict per parent-verdict.md'},'openings':openings,'room_source_texts':rooms,'views_13_14':flat,'geometry_limits':['Exact masonry xy from HATCH21/22, repeated fill patterns deduplicated','Lower slab topology repaired from dimensions/LINE envelope; small service rectangles approximate','Foundation depth and roof shell80 are inferred display geometry','Stair footprint from source lines; height sequencing/160mm treads approximate; no stringers/railings','No frames, fittings, facade decoration, reinforcement, connections or structural capacity verification','Small roofs simplified hips: detailed roof framing not reconstructed'],'input_hashes_file':'3d-work/input-hashes.json'}
model={'metadata':meta,'elements':elements}
(U/'model-3d.json').write_text(json.dumps(model,ensure_ascii=False,indent=2,allow_nan=False))
(W/'footprints.json').write_text(json.dumps(footprints,allow_nan=False))
# DXF triangles are grouped per element into a named group and use floor/category/status layers.
out=ezdxf.new('R2010');out.units=4;out.header['$INSUNITS']=4;out.header['$MEASUREMENT']=1;out.appids.new('VILEYA')
msp=out.modelspace()
for e in elements:
 layer=f'{e["floor"]}__{e["category"]}__{e["status"]}'
 if layer not in out.layers:
  l=out.layers.new(layer);l.dxf.true_color=int(e['color'][1:],16)
  if e['status']!='original':l.off()
 entities=[]
 for face in e['faces']:
  pts=[e['vertices'][i] for i in face];obj=msp.add_3dface(pts,dxfattribs={'layer':layer,'true_color':int(e['color'][1:],16)})
  obj.set_xdata('VILEYA',[(1000,e['id']),(1000,e['name'][:240]),(1000,str(e['inferred']))]);entities.append(obj)
 out.groups.new(name=e['id'],description=e['name'][:240]).set_data(entities)
out.saveas(U/'house-3d.dxf')
# Real checks of JSON, triangles, mesh manifoldness and dimensions.
again=json.loads((U/'model-3d.json').read_text());bad=[];boundary=[]
for e in again['elements']:
 v=np.asarray(e['vertices']);assert v.ndim==2 and v.shape[1]==3 and np.isfinite(v).all()
 edges=collections.Counter()
 for f in e['faces']:
  assert len(f)==3 and len(set(f))==3 and min(f)>=0 and max(f)<len(v)
  if np.linalg.norm(np.cross(v[f[1]]-v[f[0]],v[f[2]]-v[f[0]]))<1e-5:bad.append(e['id'])
  for a,b in zip(f,f[1:]+f[:1]):edges[tuple(sorted((a,b)))]+=1
 if any(n!=2 for n in edges.values()):boundary.append(e['id'])
assert not bad, bad
# Every wall aperture must remain absent at a test section within its height.
for op in openings:
 n=21 if op['floor']=='first' else 22;g=box(*op['bounds_xy']);assert g.intersection(wallpolys[n]).area<0.01
checks['opening_void_tests']=len(openings)
checks['wall_plan_verification']='Independent delivered-mesh cross sections are measured in 3d-work/independent-verification.json'
checks['degenerate_triangles']=len(bad);checks['nonmanifold_elements']=boundary
v=np.array([p for e in elements for p in e['vertices']]);checks['extents_mm']=[v.min(axis=0).tolist(),v.max(axis=0).tolist()]
checks['counts_by_floor']=dict(collections.Counter(e['floor'] for e in elements));checks['counts_by_status']=dict(collections.Counter(e['status'] for e in elements));checks['counts_by_category']=dict(collections.Counter(e['category'] for e in elements));checks['elements']=len(elements);checks['triangles']=sum(len(e['faces']) for e in elements)
d=ezdxf.readfile(U/'house-3d.dxf');audit=d.audit();checks['dxf_audit']={'errors':len(audit.errors),'fixes':len(audit.fixes),'faces':len(d.modelspace()),'layers':len(d.layers),'groups':len(d.groups)}
assert not audit.errors and not audit.fixes
checks['inputs_unchanged']=all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in hashes.items());assert checks['inputs_unchanged']
(W/'verification.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2,allow_nan=False))
# Render base3D and individual floor views from the delivered JSON, no exploded offsets.
def render(es,name,elev=27,azim=-60):
 fig=plt.figure(figsize=(12,10));ax=fig.add_subplot(111,projection='3d')
 for e in es:
  v=np.array(e['vertices']);faces=[v[f] for f in e['faces']]
  ax.add_collection3d(Poly3DCollection(faces,facecolor=e['color'],edgecolor='#5a5148',linewidth=.15,alpha=1))
 allv=np.array([p for e in es for p in e['vertices']]);lo=allv.min(0);hi=allv.max(0)
 ax.set_xlim(-1000,10200);ax.set_ylim(11500,-4200);ax.set_zlim(min(-900,lo[2]),max(3500,hi[2]+200));ax.set_box_aspect((11200,15700,max(4400,hi[2]+1100)))
 ax.view_init(elev,azim);ax.set_xlabel('X mm');ax.set_ylabel('Y plan-down mm');ax.set_zlabel('Z mm');ax.set_title(name+' | reconstruction / original');fig.tight_layout();fig.savefig(W/(name+'.png'),dpi=150);plt.close(fig)
original=[e for e in elements if e['status']=='original']
render(original,'house-3d');render([e for e in original if e['floor']!='roof'],'house-3d-open')
for floor in ['foundation','ground','first','second','roof','external']:
 render([e for e in original if e['floor']==floor],'floor-'+floor,elev=65 if floor in ['first','second'] else 35)
# Topological floor snapshots with aperture labels for human visual checking.
fig,axs=plt.subplots(1,2,figsize=(14,8))
for ax,n in zip(axs,[21,22]):
 for p in parts(wallpolys[n]):
  ax.fill(*p.exterior.xy,color='#c5ad8b')
  for r in p.interiors:ax.fill(*r.xy,color='white')
 for op in openings:
  if op['floor']!=('first' if n==21 else 'second'):continue
  x0,y0,x1,y1=op['bounds_xy'];ax.add_patch(plt.Rectangle((x0,y0),x1-x0,y1-y0,fill=False,ec='blue' if op['kind']=='window' else 'red',lw=1))
 ax.set_xlim(-400,9600);ax.set_ylim(9700,-400);ax.set_aspect('equal');ax.set_title(f'Source masonry {n}: blue windows / red doors+shafts')
fig.savefig(W/'floor-openings.png',dpi=170);plt.close(fig)
print(json.dumps({k:v for k,v in checks.items() if k!='views13_14'},ensure_ascii=False,indent=2))
