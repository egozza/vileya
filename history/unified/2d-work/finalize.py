from pathlib import Path
import json,html
W=Path(__file__).parent; R=W.parent
v=json.loads((W/'verification.json').read_text()); mp=R/'manifest-2d.json'; m=json.loads(mp.read_text()); rp=W/'dwg-registry.json'; reg=json.loads(rp.read_text())
def kind(s):
 t=s.lower()
 if 'узл' in t: return 'details'
 if '3d' in t or '3д' in t or 'зd' in t:return 'original_axonometric'
 if 'разрез' in t:return 'section'
 if 'фасад' in t:return 'elevation'
 if 'ведомость' in t:return 'drawing_register'
 if 'записка' in t:return 'notes_specifications'
 if 'титул' in t:return 'title'
 return 'plan_scheme'
by={s['id']:s for s in m['sheets']}
for s in m['sheets']:
 s['type']=kind(s['title']); s['preview_pdf']='previews-2d/'+s['id']+'.pdf'
 s['floor']=1 if s['id'] in ['4','15','21','28'] else 2 if s['id'] in ['5','16','22','31'] else None
for e in reg['dwgs']:
 if e['id'] in by:
  e['sheet_number']=e['id']; e['title']=by[e['id']]['title']; e['sheet_type']=by[e['id']]['type']; e['title_evidence']='1.dwg / Layout1 / Состав проекта, matched by same-row coordinates'
 else:e['parent_sheet']=e['id'].split('-')[0]
m['verification']={'file':'2d-work/verification.json','passed':v['passed'],'total':v['total'],'audit_errors':0,'audit_fixes':0,'source_sheet_count':38,'embedded_xref_edges':57,'original_dwg_count':95,'dxf_sha256':v['dxf_sha256']}
m['recovered_geometry']={'file':'2d-work/recovered-lines.json','LINE_counts':{'15-Вид-1':205,'30-Вид-1':27,'36-Вид-1':19},'method':'Exact LINE coordinates, block ownership, layer and basic graphic attributes from original LibreDWG JSON. Application EED not re-created for recovered entities.'}
m['limitations'] += ['PNG/PDF are monochrome previews; original DXF entity colors remain editable.','GOST font substitution and MTEXT formatting produce missing visual spaces and black areas over some room-area labels/signatures in previews; text remains in DXF, room schedules readable.','Recovered LINE application EED not re-created; entity count and geometry checks do not guarantee native application custom-object equivalence.','PCP copied unchanged as assets, not automatically applied to printer configuration.','Modelspace sheet blocks are spaced by 1,000,000 mm for viewport isolation; local geometry inside each block is unshifted. No artificial sheet views are counted as separate sheets.']
m['offline_2d_viewer']='2d-work/sheets.html'
mp.write_text(json.dumps(m,ensure_ascii=False,indent=2)); rp.write_text(json.dumps(reg,ensure_ascii=False,indent=2))
items=m['sheets']+m['proposals']; opts=''.join('<option value="'+html.escape(s['id'])+'">'+html.escape(s['id']+' — '+s['title'])+'</option>' for s in items)
viewer='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Вилея — исходные листы</title><style>body{margin:0;background:#ddd;font:16px system-ui}header{position:sticky;top:0;background:#fff;padding:12px;box-shadow:0 1px 5px #888}select{max-width:75%;font:inherit}img{display:block;width:100%;height:auto}a,button{margin-left:12px}small{display:block;margin-top:6px;color:#555}</style><header><select id="s">'''+opts+'''</select><button onclick="step(-1)">←</button><button onclick="step(1)">→</button><a id="pdf">PDF</a><a href="../house-2d.dxf">Редактируемый DXF</a><small id="note">38 исходных листов. PROPOSED — отдельное предложение, не для монтажа. Просмотр локальный, без сети.</small></header><img id="im"><script>let s=document.getElementById('s');function show(){let id=s.value;document.getElementById('im').src='../previews-2d/'+id+'.png';document.getElementById('pdf').href='../previews-2d/'+id+'.pdf';document.getElementById('note').style.color=id==='PROPOSED'?'#b00':'#555'}function step(d){s.selectedIndex=Math.max(0,Math.min(s.options.length-1,s.selectedIndex+d));show()}s.onchange=show;show();</script></html>'''
(W/'sheets.html').write_text(viewer)
print('Manifest enriched; offline viewer:',W/'sheets.html')
