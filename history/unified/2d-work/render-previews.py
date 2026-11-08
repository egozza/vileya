from pathlib import Path
import json,sys,time
import ezdxf,pymupdf
from ezdxf.addons.drawing import Frontend,RenderContext,layout,config
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
W=Path(__file__).parent; R=W.parent; P=R/'previews-2d'; P.mkdir(exist_ok=True)
m=json.loads((R/'manifest-2d.json').read_text()); d=ezdxf.readfile(R/'house-2d.dxf')
cfg=config.Configuration(background_policy=config.BackgroundPolicy.WHITE,color_policy=config.ColorPolicy.BLACK,lineweight_scaling=0.5,min_lineweight=0.04)
items=m['sheets']+m['proposals']
for s in items:
 if len(sys.argv)>1 and s['id'] not in sys.argv[1:]: continue
 t=time.monotonic(); backend=PyMuPdfBackend()
 # Render an exact resource-loaded subset of the reopened final file.
 # Avoid spatial indexing all 38 sheets for each individual viewport.
 from ezdxf import xref
 sd=ezdxf.new('R2013'); sl=sd.layouts.get('Layout1')
 loader=xref.Loader(d,sd)
 if 'model_block' in s:
  loader.load_modelspace(filter_fn=lambda e:e.dxftype()=='INSERT' and e.dxf.name==s['model_block'])
 loader.load_paperspace_layout_into(d.layouts.get(s['layout']),sl)
 loader.execute()
 ctx=RenderContext(sd)
 Frontend(ctx,backend,config=cfg).draw_layout(sl)
 pdf=backend.get_pdf_bytes(layout.Page(420,297,layout.Units.mm))
 (P/(s['id']+'.pdf')).write_bytes(pdf)
 pd=pymupdf.open(stream=pdf,filetype='pdf'); pd[0].get_pixmap(matrix=pymupdf.Matrix(2.5,2.5)).save(P/(s['id']+'.png'))
 print(s['id'],len(pdf),'seconds',round(time.monotonic()-t,2),flush=True)
