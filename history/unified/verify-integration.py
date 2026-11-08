from pathlib import Path
import json,hashlib,math,collections
import ezdxf,numpy as np,pymupdf
from ezdxf import xref
from ezdxf.addons.drawing import Frontend,RenderContext,layout,config
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
R=Path(__file__).parent;t=json.loads((R/'integration-tests.json').read_text());m=json.loads((R/'manifest-2d.json').read_text());model=json.loads((R/'model-3d.json').read_text())
original_hashes=json.loads((R/'3d-work/input-hashes.json').read_text()); mismatches=[]
for path,h in original_hashes.items():
 if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=h:mismatches.append(path)
assert not mismatches
t['originals_unchanged']={'checked_files':len(original_hashes),'mismatches':mismatches}
d=ezdxf.readfile(R/'vileya-project.dxf');s=ezdxf.readfile(R/'house-2d.dxf')
vp=0
for sheet in m['sheets']+m['proposals']:
 before=s.layouts.get(sheet['layout']);after=d.layouts.get(sheet['layout'])
 for e in before:
  # Original non-image entities keep handles and full DXF properties.
  if e.dxftype()=='IMAGE':continue
  other=d.entitydb[e.dxf.handle]
  assert e.dxftype()==other.dxftype()
  if e.dxftype()=='VIEWPORT':
   for attr in ('center','view_center_point','view_height','width','height','id','status'):
    assert e.dxf.get(attr)==other.dxf.get(attr),(sheet['id'],attr)
   vp+=1
 if 'model_block' in sheet:assert len(d.blocks[sheet['model_block']])==len(s.blocks[sheet['model_block']])
assert not d.audit().errors
faces=list(d.modelspace().query('3DFACE'));n=0;maxerr=0
for el in model['elements']:
 for tri in el['faces']:
  face=faces[n];n+=1
  assert face.dxf.layer==el['floor']+'__'+el['category']+'__'+el['status']
  for i,j in enumerate(tri):
   v=face.dxf.get('vtx'+str(i));maxerr=max(maxerr,max(abs(v[k]-el['vertices'][j][k]) for k in range(3)))
 assert len(d.groups.get('integrated_'+el['id']))==len(el['faces'])
assert maxerr<1e-5
columns=[e for e in model['elements'] if e['category']=='columns'];assert len(columns)==7
centers=[]
for e in columns:
 a=np.array(e['vertices']);centers.append(((a.min(axis=0)+a.max(axis=0))/2)[:2].tolist())
assert any(abs(x-4600)<1e-4 and abs(y-10575)<1e-4 for x,y in centers)
assert sum(y>9350 for x,y in centers)==3
assert sum(y<0 for x,y in centers)==4
status_layers={l.dxf.name:{'off':l.is_off(),'frozen':l.is_frozen()} for l in d.layers if '__as_reported' in l.dxf.name or '__original' in l.dxf.name}
assert all(v['off'] for k,v in status_layers.items() if '__as_reported' in k)
# Geometric guards: the two original slab levels and roofs are not substituted.
slabs=[e for e in model['elements'] if e['category']=='slab' and e['status']=='original'];assert len(slabs)==2
slab_z=[sorted(set(v[2] for v in e['vertices'])) for e in slabs]
assert [-200.0,0.0] in slab_z and [3000.0,3200.0] in slab_z
assert len([e for e in model['elements'] if e['category']=='roof' and e['status']=='original'])==10
rendered=[]
for id in ['0t','4','37']:
 sheet=next(x for x in m['sheets'] if x['id']==id)
 sd=ezdxf.new('R2013');sl=sd.layouts.get('Layout1');loader=xref.Loader(d,sd)
 loader.load_modelspace(filter_fn=lambda e:e.dxftype()=='INSERT' and e.dxf.name==sheet['model_block']);loader.load_paperspace_layout_into(d.layouts.get(sheet['layout']),sl);loader.execute()
 backend=PyMuPdfBackend();cfg=config.Configuration(background_policy=config.BackgroundPolicy.WHITE,color_policy=config.ColorPolicy.BLACK,lineweight_scaling=.5,min_lineweight=.04)
 Frontend(RenderContext(sd),backend,config=cfg).draw_layout(sl)
 pdf=backend.get_pdf_bytes(layout.Page(420,297,layout.Units.mm));doc=pymupdf.open(stream=pdf,filetype='pdf');pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5));assert np.frombuffer(pix.samples,dtype=np.uint8).std()>5
 path=R/'integration-screenshots'/('dxf-readback-sheet-'+id+'.png');pix.save(path);rendered.append(str(path.relative_to(R)))
 print('rendered integrated layout',id,flush=True)
t['integration_readback']={'preserved_viewports':vp,'all_original_layout_handles_retained':True,'source_model_blocks_preserved':True,'3d_vertex_max_error_mm':maxerr,'groups_checked':len(model['elements']),'column_centers_xy_mm':centers,'original_slab_z_mm':slab_z,'status_layers':status_layers,'rendered_primary_dxf_layouts':rendered}
(R/'integration-tests.json').write_text(json.dumps(t,ensure_ascii=False,indent=2));print(json.dumps(t['integration_readback'],ensure_ascii=False,indent=2))
