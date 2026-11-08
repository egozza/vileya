from pathlib import Path
import json, re, math, hashlib, zipfile, collections
import ezdxf

R=Path(__file__).resolve().parent
O=R/'pk-option'; O.mkdir(exist_ok=True)
C=R.parent/'terrace-option/cad-geometry.json'
c=json.loads(C.read_text())
model=json.loads((R/'model-3d.json').read_text())
original=json.loads((R/'model-3d.json').read_text())
checks={}
source_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [C,R/'model-3d.json',R/'vileya-project.dxf',R/'vileya-project.html']}
F=[[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]
def box(rect,z0,z1):
    x0,y0,x1,y1=rect
    assert x1>x0 and y1>y0 and z1>z0
    return [[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]]
def element(id,name,category,floor,color,rects,z0,z1,note,extra=None):
    vs=[];fs=[]
    for rect in rects:
        n=len(vs);vs.extend(box(rect,z0,z1));fs.extend([[i+n for i in f] for f in F])
    e=dict(id='pk-'+id,name=name,category=category,floor=floor,color=color,status='proposed',source='terrace-option/cad-geometry.json; '+note,inferred=True,vertices=vs,faces=fs)
    if extra:e.update(extra)
    model['elements'].append(e)
    return e
levels=c['levels']
for p in c['panels']:
    inside=p['zone']=='inside'
    z0=levels['inside_panel_bottom'] if inside else levels['outside_panel_bottom']
    z1=levels['inside_panel_top'] if inside else levels['outside_panel_top']
    zone={'inside':'внутри дома','terrace':'терраса','porch':'крыльцо'}[p['zone']]
    dims=f"{p['length']} × {p['width']} × {p['height']} мм"
    element(p['id'],f"{p['id']} · {p['mark']} · {zone} · {dims}",'hollow_core','first' if inside else 'external','#73b9cb' if inside else '#dab16a',[p['rect']],z0,z1,
        f"panels/{p['id']}; точный план ранее выданного CAD; отметки условные; направление {p['direction']}; опирание {p['bearing_mm']} мм — только геометрическое. Показан внешний габарит, пустоты не моделированы. Несущая марка и заводские узлы не назначены.",
        {'panel_id':p['id'],'panel_mark':p['mark'],'zone':p['zone'],'dimensions_mm':[p['length'],p['width'],p['height']],'direction':p['direction'],'bearing_mm':p['bearing_mm'],'display_envelope_only':True})
# Keep all infill cells from the SAME CAD source, grouped by zone; do not invent slab cuts.
for zone in c['regions']:
    inside=zone=='inside';cells=[i['rect'] for i in c['infill'] if i['zone']==zone]
    element('infill-'+zone,'Зона доборов/поясов/швов · '+zone,'infill_zone','first' if inside else 'external','#a29785',cells,
        levels['inside_panel_bottom'] if inside else levels['outside_panel_bottom'],levels['inside_panel_top'] if inside else levels['outside_panel_top'],
        'infill/'+zone+'; условный объём до уровня панелей для показа раскладки. Толщина, армирование и состав доборов НЕ назначены. Не считать этот объём ведомостью бетона.')
for b in c['beams']:
    outside=b['id'].startswith(('T-','K-'))
    # Outer 400 mm depth is explicitly the pre-existing demonstration scenario.
    # Internal zones are thin location markers, not fabricated beam sections.
    top=levels['outside_panel_bottom'] if outside else levels['inside_panel_bottom']
    depth=levels['beam_height_demo_only'] if outside else 20
    element(b['id'],b['id']+(' · наружная балка, высота 400 условно' if outside else ' · зона балки, НЕ её сечение'),'beam_zone','external' if outside else 'first','#b47e74',[b['rect']],top-depth,top,
        'beams/'+b['id']+'; '+('глубина400 — сценарий старого CAD, не подбор сечения' if outside else '20мм — только видимый маркер положения, глубина не назначена')+'; опоры '+str(b['supports'])+('; КОНФЛИКТ С ШАХТОЙ H3 НЕ РЕШЁН' if b['id']=='B-02' else ''))
for col in c['columns']:
    if col['status']!='proposed':continue
    x,y=col['point']
    element(col['id'],'Новая опора '+col['id']+' · ось, сечение не назначено','support_axis','external','#df8172',[[x-15,y-15,x+15,y+15]],0,levels['outside_panel_bottom']-levels['beam_height_demo_only'],
        'columns/'+col['id']+'; 30мм — символ оси, НЕ размер колонны. Нужны новые рассчитанные основания; их геометрия не назначена.')
model['metadata']['name']='Вилея · исходный дом + предварительная раскладка ПК'
model['metadata']['status_notes']['proposed']='3D строго по cad-geometry.json и 2D PROPOSED; не смешано с review-alternative/structure-loads. Отметки условные; пустоты и армирование не моделированы.'
model['metadata']['pk_option']={'source':str(C),'sha256':source_hashes[str(C)],'levels':levels,'panels':len(c['panels']),'counts_by_zone':dict(collections.Counter(p['zone'] for p in c['panels'])),'warning':'ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА. БалкаB-02/шахтаH3, отметки/просвет, опоры/основания, выходы и нагрузки не согласованы. Толщины показанных пирогов не добавлены; наружное покрытие и двери не спроектированы.'}
assert original['elements']==model['elements'][:len(original['elements'])]
for e in model['elements']:
    assert all(math.isfinite(v) for pt in e['vertices'] for v in pt)
    assert all(len(f)==3 and len(set(f))==3 and max(f)<len(e['vertices']) and min(f)>=0 for f in e['faces'])
checks['original_elements_unchanged']=True
checks['panels_by_zone']=model['metadata']['pk_option']['counts_by_zone']
checks['panels']=len([e for e in model['elements'] if e['category']=='hollow_core'])
assert checks['panels']==17
(O/'model-3d-pk.json').write_text(json.dumps(model,ensure_ascii=False,indent=2))

# Read prior standalone HTML data; no re-rendering or alteration of the original sheets.
oldhtml=(R/'vileya-project.html').read_text()
data_match=re.search(r'<script id="projectData" type="application/json">(.*?)</script>',oldhtml,re.S)
assert data_match
project=json.loads(data_match.group(1));assert len(project['sheets'])==39
project['model']=model
html=(R/'viewer-template.html').read_text()
def change(old,new):
    global html
    assert html.count(old)==1,(old[:70],html.count(old))
    html=html.replace(old,new)
change('<h2>Этажи</h2>','<h2>Вариант перекрытий</h2><select id="variant"><option value="pk">Пустотные плиты — предложение</option><option value="original">Исходный монолит</option></select><button id="layoutFocus" style="margin-top:8px;width:100%">Показать раскладку</button><button id="wholeHouse" style="margin-top:5px;width:100%">Дом целиком</button><h2>Этажи</h2>')
change("roof_main:'Основная крыша'","hollow_core:'Пустотные плиты (габариты)',infill_zone:'Доборы / пояса / швы — зоны',beam_zone:'Балки — проектные зоны',support_axis:'Оси новых опор',roof_main:'Основная крыша'")
change("floors:new Set(floorOrder)","floors:new Set(floorOrder.filter(f=>!['second','roof'].includes(f)))")
change("statuses:new Set(['original'])","variant:'pk',statuses:new Set(['original','proposed'])")
change("if(key==='statuses')updateSheets();draw()","if(key==='statuses'){if(v==='proposed'){state.variant=i.checked?'pk':'original';$('variant').value=state.variant}updateSheets()}draw()")
change("function visible(e){return ","function visible(e){if(e.status==='proposed'&&state.variant!=='pk')return false;if(state.variant==='pk'&&state.statuses.has('proposed')&&(e.id==='vileya-3d-0003'||(e.status==='original'&&e.name.startsWith('Лёгкая крыша'))))return false;return ")
change("updateSheets();const images=",'''function setVariant(v){state.variant=v;$('variant').value=v;v==='pk'?state.statuses.add('proposed'):state.statuses.delete('proposed');document.querySelector('#statuses input[data-key="proposed"]').checked=v==='pk';updateSheets();draw()}
$('variant').onchange=e=>setVariant(e.target.value);
function floorPreset(all){state.floors=new Set(all?floorOrder:floorOrder.filter(f=>!['second','roof'].includes(f)));document.querySelectorAll('#floors input').forEach(i=>i.checked=state.floors.has(i.dataset.key));showTab('3d');state.zoom=1;state.pan=[0,0];draw()}
$('layoutFocus').onclick=()=>{setVariant('pk');floorPreset(false)};$('wholeHouse').onclick=()=>floorPreset(true);
updateSheets();const images=''' )
change("+'\\nГрани: '+e.faces.length", "+(e.panel_id?'\\nГабарит: '+e.dimensions_mm.join(' × ')+' мм\\nПустоты не смоделированы; марка по размерам, не по нагрузке.':'')+'\\nГрани: '+e.faces.length")
change('ПК/открытые площадки — неутверждённый отдельный эскиз; его расчёт и CAD используют разные схемы.','Вариант ПК добавлен в 3D строго по раскладке CAD, не по альтернативным расчётам. Показаны габариты изделий, не пустоты. Отметки условные. Балка B-02 пересекает шахту H3; прочность, опоры, выходы и просвет не согласованы. НЕ ДЛЯ МОНТАЖА.')
change('Семь колонн показаны по проекту; факт возведения неизвестен.','Семь колонн показаны по проекту; факт возведения неизвестен. Красные тонкие стойки — только оси шести предлагаемых опор, не их сечение. Высоты старых колонн и новых балок пока не согласованы.')
html=html.replace('__PROJECT_DATA__',json.dumps(project,ensure_ascii=False).replace('</','<\\/'))
(O/'vileya-project-pk.html').write_text(html)

# Add proposal geometry to the existing complete CAD, retaining original sheets and groups.
d=ezdxf.readfile(R/'vileya-project.dxf')
oldlayouts={l.name:len(l) for l in d.layouts if l.name!='Model'}
oldvp={e.dxf.handle:e.dxfattribs() for l in d.layouts if l.name!='Model' for e in l.query('VIEWPORT')}
if 'VILEYA_PK' not in d.appids:d.appids.new('VILEYA_PK')
for e in model['elements'][len(original['elements']):]:
    layer=e['floor']+'__'+e['category']+'__proposed'
    if layer not in d.layers:d.layers.new(layer,dxfattribs={'true_color':int(e['color'][1:],16)})
    entities=[]
    for f in e['faces']:
        pts=[e['vertices'][i] for i in f]
        ent=d.modelspace().add_3dface(pts,dxfattribs={'layer':layer,'true_color':int(e['color'][1:],16)})
        ent.set_xdata('VILEYA_PK',[(1000,e['id']),(1000,'PRELIMINARY NOT FOR CONSTRUCTION')]);entities.append(ent)
    g=d.groups.new(name='integrated_'+e['id'],description=e['name']);g.extend(entities)
# Separate removable light roofs from main roof for future independent CAD layer toggles.
for e in original['elements']:
    if e['name'].startswith('Лёгкая крыша'):
        layer='roof__light_roof__original'
        if layer not in d.layers:d.layers.new(layer)
        for ent in d.groups.get('integrated_'+e['id']):ent.dxf.layer=layer
# Start CAD focused on the layout, like the viewer; source is preserved, merely hidden.
for layer in d.layers:
    name=layer.dxf.name
    if name in ['first__slab__original','roof__light_roof__original'] or name.startswith('second__') or name.startswith('roof__'):
        layer.off()
d.saveas(O/'vileya-project-pk.dxf')
r=ezdxf.readfile(O/'vileya-project-pk.dxf');audit=r.audit()
assert not audit.errors and not audit.fixes
assert oldlayouts=={l.name:len(l) for l in r.layouts if l.name!='Model'}
assert oldvp=={e.dxf.handle:e.dxfattribs() for l in r.layouts if l.name!='Model' for e in l.query('VIEWPORT')}
for e in model['elements'][len(original['elements']):]:
    actual=list(r.groups.get('integrated_'+e['id']));assert len(actual)==len(e['faces'])
    # DXF GROUP membership is unordered after reload: compare triangle multisets.
    canonical=lambda pts:tuple(sorted(tuple(round(float(x),7) for x in p) for p in pts))
    expected=collections.Counter(canonical([e['vertices'][i] for i in f]) for f in e['faces'])
    found=collections.Counter(canonical([ent.dxf.get('vtx'+str(n)) for n in range(3)]) for ent in actual)
    assert expected==found,e['id']
checks.update({'dxf_errors':len(audit.errors),'dxf_fixes':len(audit.fixes),'original_layouts_preserved':len(oldlayouts),'viewports_preserved':len(oldvp),'proposal_mesh_coordinates_equal':True,'proposal_elements':len(model['elements'])-len(original['elements']),'model_elements':len(model['elements']),'triangles':sum(len(e['faces']) for e in model['elements'])})
checks['source_files_unchanged']=all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in source_hashes.items());assert checks['source_files_unchanged']
(O/'build-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
print(json.dumps(checks,ensure_ascii=False,indent=2))
