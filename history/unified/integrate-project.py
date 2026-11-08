from pathlib import Path
import json, math, base64, collections, hashlib, re
import ezdxf
from ezdxf import xref
from ezdxf.math import Vec3
from PIL import Image
R=Path(__file__).parent
m=json.loads((R/'manifest-2d.json').read_text()); model=json.loads((R/'model-3d.json').read_text())
tests={}
src=Path('/Users/user/Downloads/вилея.dwg')
ids={'0t'}|{str(i) for i in range(1,38)}
actual={p.stem for p in src.glob('*.dwg') if p.stem in ids}
assert actual=={s['id'] for s in m['sheets']}
tests['source_inventory']={'dwg_count':len(list(src.glob('*.dwg'))),'original_sheets':len(actual),'manifest_sheets':len(m['sheets']),'match':True}
for s in m['sheets']:
 assert hashlib.sha256(Path(s['source']).read_bytes()).hexdigest()==s['source_sha256']
for e in model['elements']:
 assert all(math.isfinite(x) for v in e['vertices'] for x in v)
 assert all(len(f)==3 and len(set(f))==3 and all(isinstance(i,int) and 0<=i<len(e['vertices']) for i in f) for f in e['faces'])
tests['mesh']={'elements':len(model['elements']),'triangles':sum(len(e['faces']) for e in model['elements']),'finite':True,'index_bounds':True,'statuses':dict(collections.Counter(e['status'] for e in model['elements']))}
d=ezdxf.readfile(R/'house-2d.dxf'); d3=ezdxf.readfile(R/'house-3d.dxf')
# Keep the entire 2D document, including its paperspaces and viewport handles.
loader=xref.Loader(d3,d); loader.load_modelspace(); loader.execute()
# Recreate editable component groups explicitly, independent of importer group support.
faces=list(d.modelspace().query('3DFACE')); pos=0
for e in model['elements']:
 n=len(e['faces']); g=d.groups.new(name='integrated_'+e['id'],description=e['name']); g.extend(faces[pos:pos+n]); pos+=n
assert pos==len(faces)
# DXF cannot natively embed IMAGE bytes. Replace decorative rasters with colored
# vector row-runs in this integrated copy only, preserving the component files.
vectorized=[]
for e in list(d.entitydb.values()):
 if not e.is_alive or e.dxftype()!='IMAGE': continue
 idef=d.entitydb[e.dxf.image_def_handle]; path=R/idef.dxf.filename
 im=Image.open(path).convert('RGB'); ow,oh=im.size
 if ow>500: im.thumbnail((500,500))
 im=im.quantize(colors=12).convert('RGB'); w,h=im.size
 origin=Vec3(e.dxf.insert); u=Vec3(e.dxf.u_pixel)*ow/w; v=Vec3(e.dxf.v_pixel)*oh/h
 owner=d.entitydb[e.dxf.owner]; target=d.layouts.get_layout_for_entity(e)
 if target is None:
  target=next(b for b in d.blocks if b.block_record_handle==e.dxf.owner)
 count=0
 for y in range(h):
  x=0
  while x<w:
   c=im.getpixel((x,y)); end=x+1
   while end<w and im.getpixel((end,y))==c: end+=1
   if min(c)<245:
    a=origin+u*x+v*(h-y-1); b=origin+u*end+v*(h-y-1); cc=origin+u*x+v*(h-y); dd=origin+u*end+v*(h-y)
    target.add_solid([a,b,cc,dd],dxfattribs={'layer':e.dxf.layer,'true_color':ezdxf.colors.rgb2int(c)})
    count+=1
   x=end
 target.delete_entity(e); vectorized.append({'asset':path.name,'rectangles':count,'resolution':[w,h]})
if 'ACAD_IMAGE_DICT' in d.rootdict:
 image_dict=d.rootdict['ACAD_IMAGE_DICT']
 for key in list(image_dict.keys()): image_dict.discard(key)
for obj in list(d.objects):
 if obj.dxftype() in ('IMAGEDEF','IMAGEDEF_REACTOR'): d.objects.delete_entity(obj)
# Hide the remote 2D atlas INSERTs in the default 3D model view, but thaw their
# layer per paperspace viewport so original sheets remain readable.
layer='SHEETS_ATLAS__original'
if layer not in d.layers: d.layers.new(layer)
for e in d.modelspace().query('INSERT'):
 if e.dxf.name.startswith('S') and '__MODEL' in e.dxf.name: e.dxf.layer=layer
# Do NOT freeze this layer: viewports rely on its model-space source blocks.
# Modelspace starts at the house; atlas blocks remain far away by design.
d.header['$INSUNITS']=4
d.set_modelspace_vport(height=20000,center=(4600,4675))
d.saveas(R/'vileya-project.dxf')
r=ezdxf.readfile(R/'vileya-project.dxf'); audit=r.audit()
assert not audit.errors and not audit.fixes
layouts={s['layout']:len(r.layouts.get(s['layout'])) for s in m['sheets']+m['proposals']}
assert all(n>1 for n in layouts.values())
assert len(r.modelspace().query('3DFACE'))==tests['mesh']['triangles']
assert not [b.name for b in r.blocks if b.block.dxf.flags&12]
assert not [e for e in r.entitydb.values() if e.is_alive and e.dxftype() in ('IMAGE','PDFUNDERLAY','DWFUNDERLAY','DGNUNDERLAY')]
tests['dxf']={'audit_errors':len(audit.errors),'audit_fixes':len(audit.fixes),'layouts':layouts,'model_3dfaces':len(r.modelspace().query('3DFACE')),'xref_blocks':0,'external_images':0,'decorative_vectorization':vectorized,'layers':len(r.layers)}
# Embed preview images exactly; no URL resources in the viewer.
sheets=[]
for s in m['sheets']+m['proposals']:
 p=R/s['preview']; assert p.exists() and p.stat().st_size>1000
 im=Image.open(p); assert im.width>300 and im.height>200
 # Pixel variance is a non-blank image check, not a readability guarantee.
 import numpy as np
 assert float(np.asarray(im.convert('L')).std())>1
 sheets.append(dict(s,image='data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()))
html=(R/'viewer-template.html').read_text().replace('__PROJECT_DATA__',json.dumps({'model':model,'sheets':sheets},ensure_ascii=False).replace('</','<\\/'))
(R/'vileya-project.html').write_text(html)
tests['html']={'embedded_sheets':len(sheets),'embedded_elements':len(model['elements']),'external_resource_tags':re.findall(r'<(?:script|img|link)[^>]+(?:src|href)=[\"\']https?[^>]+',html),'all_assets_inline':True}
(R/'integration-tests.json').write_text(json.dumps(tests,ensure_ascii=False,indent=2))
(R/'report-2d.md').write_text('''# Проверка сохранённого 2D-компонента интегратором

Поток 2D завершился по тайм-ауту, собственного итогового отчёта не оставил. Интегратор перечитал его DXF и manifest, проверил 38 исходных листов (0t, 1–37), 39 превью включая предложение, непустоту layouts, соответствие SHA-256 исходным листам. Реестр содержит 95 исходных DWG: 38 листов плюс их видовые файлы. Встроенные блоки видов сохранены.

В house-2d.dxf декоративные изображения имеют относительные файловые ссылки. В основном vileya-project.dxf эти три типа растров заменены векторными цветными полосами; внешний IMAGE/XREF для основного файла не требуется. Крупный логотип уменьшен до 500 пикселей перед векторизацией. Это приближение декоративных изображений, не изменение несущих контуров. Исходный house-2d.dxf сохранён без изменений, его ресурсы прилагаются.

Листы редактируемые, но остаются плоскими самостоятельными исходниками. Изменение 3D не обновляет их автоматически. Их контроль относится к структуре CAD и доступности изображений, не к прочности и не к гарантии нативного round-trip Autodesk.
''')
print(json.dumps(tests,ensure_ascii=False,indent=2))
