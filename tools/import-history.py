#!/usr/bin/env python3
"""One-time import of existing local materials, without changing the originals."""
from pathlib import Path
import hashlib,json,shutil
R=Path(__file__).resolve().parents[1]
OLD=Path('/Users/user/personal/house-vileya')
SOURCE=Path('/Users/user/Downloads/вилея.dwg')

def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.exists():
        assert dst.read_bytes()==src.read_bytes(), f'Destination differs: {dst}'
    else:shutil.copy2(src,dst)

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

inventory=[]
for src in sorted(SOURCE.rglob('*')):
    if not src.is_file():continue
    dst=R/'sources/dwg'/src.relative_to(SOURCE)
    copy(src,dst)
    inventory.append({'path':str(dst.relative_to(R)),'bytes':dst.stat().st_size,'sha256':digest(dst)})
(R/'sources/inventory.json').write_text(json.dumps({'imported_on':'2026-11-08','origin':str(SOURCE),'files':inventory},ensure_ascii=False,indent=2))

# Keep previous analyses as historical evidence, with their scripts and assumptions.
for folder in ['','terrace-option','unified','unified/2d-work','unified/3d-work','slab-ground-evidence','krasnoyarsk-evidence']:
    srcdir=OLD/folder
    for src in srcdir.iterdir():
        if src.is_file() and src.suffix in {'.md','.py','.json','.csv'}:
            copy(src,R/'history'/folder/src.name)
copy(OLD/'unified/model-3d.json',R/'model/house.json')
copy(OLD/'unified/pk-option/model-3d-pk.json',R/'variants/rejected-mixed-pk/model.json')
copy(OLD/'terrace-option/cad-geometry.json',R/'variants/rejected-mixed-pk/layout.json')
copy(OLD/'terrace-option/cad-layout.dxf',R/'variants/rejected-mixed-pk/layout.dxf')
copy(OLD/'terrace-option/cad-layout.pdf',R/'variants/rejected-mixed-pk/layout.pdf')
copy(OLD/'unified/pk-option/browser-checks.json',R/'variants/rejected-mixed-pk/legacy-browser-checks.json')

# Preserve all sheet previews locally, so the viewer build is reproducible offline.
m=json.loads((OLD/'unified/manifest-2d.json').read_text())
for s in m['sheets']+m['proposals']:
    src=OLD/'unified'/s['preview'];dst=R/'assets/sheets'/src.name;copy(src,dst)
    s['origin_source']=s['source']
    if s['status']=='original':s['source']='sources/dwg/'+Path(s['source']).name
    else:
        s['source']='variants/rejected-mixed-pk/layout.dxf'
        s['title']='ОТКЛОНЁННЫЙ ВАРИАНТ: '+s['title']
        s['warning']='Отклонён владельцем: большие зоны монолита не отвечают цели быстрого монтажа. Не применять для заказа или стройки.'
    s['preview']=str(dst.relative_to(R))
    s.pop('preview_pdf',None)
(R/'model/sheets.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
copy(OLD/'unified/viewer-template.html',R/'web/viewer.html')

large=[]
for rel in ['Вилея-обзор-чертежей.pdf','unified/vileya-project.dxf','unified/vileya-project.html','unified/vileya-project.zip','unified/pk-option/vileya-project-pk.dxf','unified/pk-option/vileya-project-pk.html','unified/pk-option/vileya-project-pk.zip']:
    p=OLD/rel
    if p.exists():large.append({'path':str(p),'bytes':p.stat().st_size,'sha256':digest(p),'status':'historical_local_export_not_git_source'})
(R/'history/local-artifacts.json').write_text(json.dumps(large,ensure_ascii=False,indent=2))
print(json.dumps({'source_files':len(inventory),'dwg':sum(x['path'].endswith('.dwg') for x in inventory),'original_sheets':len(m['sheets']),'previews':len(m['sheets'])+len(m['proposals']),'large_exports_left_in_place':len(large)},ensure_ascii=False))
