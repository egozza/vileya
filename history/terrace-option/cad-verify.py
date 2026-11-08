"""Independent read-back of real deliverables. ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА."""
from pathlib import Path
import json,hashlib,math
import ezdxf,pymupdf
O=Path('/Users/user/personal/house-vileya/terrace-option')
g=json.loads((O/'cad-geometry.json').read_text());d=ezdxf.readfile(O/'cad-layout.dxf');m=d.modelspace();checks=[]
def check(n,v):
 assert v,n
 checks.append(n)
ox=g['coordinate_system']['world_transform']['OX'];oy=g['coordinate_system']['world_transform']['OY']
# Match actual saved vector vertices, not just JSON records against each other.
polys=[]
for e in m.query('LWPOLYLINE'):
 pts=[(round(v[0]-ox,4),round(oy-v[1],4)) for v in e.get_points()]
 polys.append((e.dxf.layer,set(pts)))
for p in g['panels']:
 x,y,X,Y=p['rect'];want={(x,y),(X,y),(X,Y),(x,Y)};layer='PANELS_INSIDE' if p['zone']=='inside' else 'PANELS_OUTSIDE'
 check('saved panel vertices '+p['id'],sum(l==layer and pts==want for l,pts in polys)==1)
check('unique element ids',len({p['id'] for p in g['panels']}|{b['id'] for b in g['beams']}|{c['id'] for c in g['columns']})==len(g['panels'])+len(g['beams'])+len(g['columns']))
check('no embedded pictures',len(m.query('IMAGE PDFUNDERLAY DWFUNDERLAY DGNUNDERLAY'))==0)
check('no missing xrefs',not any(e.dxftype()=='INSERT' and d.blocks[e.dxf.name].block.is_xref for e in m))
check('dimensions are real',len(m.query('DIMENSION'))>=10)
check('units mm',d.units==4)
check('version2010',d.dxfversion=='AC1024')
a=d.audit();check('audit clean',not a.errors and not a.fixes)
check('source4terraceaxes',sorted(c['point'][0] for c in g['columns'] if c['status']=='original' and c['zone']=='terrace')==[1025,3425,5775,8175])
check('source3porchaxes',sorted(c['point'][0] for c in g['columns'] if c['status']=='original' and c['zone']=='porch')==[2575,4600,6625])
# Independent statics: same uniform patch, one global resultant. Forces about x and y exactly match.
ro=g['reactions']['terrace_outer'];ri=g['reactions']['terrace_inner'];sx=ro['nodes_m']
check('terrace global F',math.isclose(sum(ro['reactions_kN_per_kPa'])+sum(ri['reactions_kN_per_kPa']),22.015,abs_tol=1e-9))
check('terrace global moment y',math.isclose(sum(ro['reactions_kN_per_kPa'])*(-2.975)+sum(ri['reactions_kN_per_kPa'])*(-.225),22.015*(-1.6125),abs_tol=1e-9))
check('terrace global moment x',math.isclose(sum(x*(a+b) for x,a,b in zip(sx,ro['reactions_kN_per_kPa'],ri['reactions_kN_per_kPa'])),22.015*4.6,abs_tol=1e-9))
kp=g['reactions']['porch_each_side_beam'];check('porch global F',math.isclose(2*sum(kp['reactions_kN_per_kPa']),5.375,abs_tol=1e-9))
check('headroom arithmetic',2630-400-250==g['levels']['clearance_if400'])
checks_manifest=json.loads((O/'cad-unresolved-collisions.json').read_text());check('unresolved structural geometry disclosed',any(x['beam']=='B-02' and x['hole']=='H3' for x in checks_manifest['beam_hole_conflicts']))
pdf=pymupdf.open(O/'cad-layout.pdf');check('one real PDF page',len(pdf)==1);check('PDF A2 landscape',abs(pdf[0].rect.width-594/25.4*72)<2 and abs(pdf[0].rect.height-420/25.4*72)<2)
for f in ['cad-layout.png','cad-plan-detail.png','cad-sections-detail.png']:
 pix=pymupdf.Pixmap(str(O/f));check('PNG nonempty '+f,pix.width>1000 and pix.height>1000)
hs=json.loads((O/'cad-original-hashes.json').read_text());check('all originals preserved',all(hashlib.sha256(Path(s).read_bytes()).hexdigest()==h for s,h in hs.items()))
r={'warning':'ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА','passed':len(checks),'checks':checks,'files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in O.glob('cad-*') if p.is_file() and p.suffix in ['.dxf','.pdf','.png','.md']},'not_checked':['structural strength','settlement/frost','manufacturer bearing approval','new footing interference']}
(O/'cad-independent-tests.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps(r,ensure_ascii=False,indent=2))
