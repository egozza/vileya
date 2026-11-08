from pathlib import Path
from collections import Counter
import json,hashlib,math
import ezdxf,pymupdf
from ezdxf import bbox
W=Path(__file__).parent; R=W.parent
m=json.loads((R/'manifest-2d.json').read_text()); reg=json.loads((W/'dwg-registry.json').read_text()); inv=json.loads((W/'source-files.json').read_text()); d=ezdxf.readfile(R/'house-2d.dxf'); a=d.audit()
checks={}
checks['38_original_ids']=set(s['id'] for s in m['sheets'])==set(['0t']+[str(i) for i in range(1,38)]) and len(m['sheets'])==38
checks['units_mm']=d.units==4
checks['R2010_or_newer']=d.dxfversion>='AC1024'
checks['audit_zero_errors']=not a.errors
checks['audit_zero_fixes']=not a.fixes
checks['no_external_dwg_blocks']=not any(b.block.is_xref or b.block.dxf.get('xref_path','') for b in d.blocks)
checks['source_hashes_unchanged']=all(hashlib.sha256(Path(x['source']).read_bytes()).hexdigest()==x['sha256'] for x in inv)
checks['all_auxiliary_assets_copied']=all((W/'assets'/x['name']).exists() and hashlib.sha256((W/'assets'/x['name']).read_bytes()).hexdigest()==x['sha256'] for x in inv if x['kind']!='.dwg')
checks['xref_edges_resolved']=all(r['resolved'] for doc in reg['dwgs'] for r in doc['xrefs'])
emb=json.loads((W/'embedding-log.json').read_text()); checks['all_embedded_counts_match']=all(e['source_count']==e['embedded_count'] for e in emb)
checks['all_blocks_exist']=all(e.dxf.name in d.blocks for e in d.entitydb.values() if e.is_alive and e.dxftype()=='INSERT')
checks['all_image_paths_exist']=all((R/o.dxf.filename).is_file() for o in d.objects if o.dxftype()=='IMAGEDEF')
rows=[]
for s in m['sheets']:
 l=d.layouts.get(s['layout']); b=d.blocks[s['model_block']]
 vps=[e for e in l.query('VIEWPORT') if e.dxf.id>1]
 bb=bbox.extents(b,fast=True)
 bound=[list(bb.extmin),list(bb.extmax)] if bb.has_data else None
 valid=bool(len(l)>1 and len(b)==s['source_model_entities'] and len(vps)==len(s['viewports']))
 if s['source_model_entities']:
  valid=valid and bound is not None and all(math.isfinite(z) for v in bound for z in v)
 p=R/s['preview']; pdf=R/'previews-2d'/(s['id']+'.pdf')
 preview_ok=p.exists() and p.stat().st_size>10000 and pdf.exists()
 if preview_ok:
  im=pymupdf.Pixmap(str(p)); preview_ok=im.width>=2500 and im.height>=1800
 rows.append({'id':s['id'],'layout_entities':len(l),'model_entities':len(b),'viewports':len(vps),'bounds':bound,'layout_ok':valid,'preview_ok':preview_ok})
checks['all_38_layouts_nonempty_with_matching_models']=all(r['layout_ok'] for r in rows)
checks['all_38_previews_exist']=all(r['preview_ok'] for r in rows)
# DWG entity subtype names are not missing DXF types: DIMENSION_LINEAR -> DIMENSION etc.
def norm(t):
 if t.startswith('DIMENSION_'): return 'DIMENSION'
 if t.startswith('POLYLINE_'): return 'POLYLINE'
 if t.startswith('VERTEX_'): return 'VERTEX'
 return t
loss=[]
for entry in reg['dwgs']:
 if 'dwg_entity_types' not in entry:
  loss.append({'id':entry['id'],'limitation':'No prior DWG JSON inventory available'}); continue
 raw=Counter()
 for t,n in entry['dwg_entity_types'].items(): raw[norm(t)]+=n
 got=entry['dxf_entity_types']; missing={t:{'dwg':n,'dxf':got.get(t,0)} for t,n in raw.items() if got.get(t,0)<n}
 if missing: loss.append({'id':entry['id'],'deficits':missing})
checks['dwg_to_dxf_no_entity_type_count_deficits']=not loss
result={'checks':checks,'passed':sum(checks.values()),'total':len(checks),'audit':{'errors':[x.message for x in a.errors],'fixes':[x.message for x in a.fixes]},'original_sheets':rows,'dwg_to_dxf_deficits':loss,'embedded_edges':len(emb),'source_counts':dict(Counter(x['kind'] for x in inv)),'source_dwg_count':len(reg['dwgs']),'dxf_bytes':(R/'house-2d.dxf').stat().st_size,'dxf_sha256':hashlib.sha256((R/'house-2d.dxf').read_bytes()).hexdigest(),'entity_types':dict(Counter(e.dxftype() for e in d.entitydb.values() if e.is_alive)),'proposed_entities':len(d.layouts.get('PROPOSED'))}
(W/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in result.items() if k not in ('original_sheets','entity_types')},ensure_ascii=False,indent=2))
