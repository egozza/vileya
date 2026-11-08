from pathlib import Path
import subprocess,sys
import ezdxf
from ezdxf.addons.drawing import RenderContext,Frontend,layout,config
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
import pymupdf
src=Path('/Users/user/Downloads/вилея.dwg'); out=Path('/Users/user/personal/house-vileya')
for name in sys.argv[1:]:
 try:
  dxf=out/'extracted'/(name+'.dxf')
  with (out/'extracted'/(name+'.dxf.log')).open('w') as log: subprocess.run(['dwg2dxf','-v0','-o',str(dxf),str(src/(name+'.dwg'))],stdout=log,stderr=log)
  doc=ezdxf.readfile(dxf)
  import re
  for e in doc.entitydb.values():
   if e.dxftype() in ('MTEXT','TEXT','ATTRIB','ATTDEF'):
    s=e.text if e.dxftype()=='MTEXT' else e.dxf.text
    s=s.replace('\\\\','\\')
    s=re.sub(r'\\U\+([0-9a-fA-F]{4})',lambda m: chr(int(m[1],16)),s)
    if e.dxftype()=='MTEXT': e.text=s
    else: e.dxf.text=s
  backend=PyMuPdfBackend(); cfg=config.Configuration(background_policy=config.BackgroundPolicy.WHITE,color_policy=config.ColorPolicy.BLACK)
  Frontend(RenderContext(doc),backend,config=cfg).draw_layout(doc.modelspace())
  pdf=backend.get_pdf_bytes(layout.Page(297,297,layout.Units.mm))
  (out/(name+'.pdf')).write_bytes(pdf)
  pd=pymupdf.open(stream=pdf,filetype='pdf'); pd[0].get_pixmap(matrix=pymupdf.Matrix(2,2)).save(str(out/(name+'.png')))
  print(name,'OK',len(pdf),flush=True)
 except Exception as e: print(name,'ERROR',repr(e),flush=True)
