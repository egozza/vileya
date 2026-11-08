#!/usr/bin/env python3
"""Portable project checks/builds. No old calculation scripts are executed."""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8'))

def validate_mesh(model):
    ids = set()
    assert model['metadata']['units'] == 'mm'
    for e in model['elements']:
        assert e['id'] not in ids, 'duplicate element ID'
        ids.add(e['id'])
        assert e['status'] in ('original', 'as_reported', 'proposed')
        assert e['source'] and isinstance(e['inferred'], bool)
        vertices = e['vertices']
        assert vertices and e['faces']
        assert all(len(v) == 3 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in v) for v in vertices), 'invalid vertex'
        assert all(len(f) == 3 and len(set(f)) == 3 and all(isinstance(i, int) and 0 <= i < len(vertices) for i in f) for f in e['faces']), 'invalid face'
    return len(ids)

def verify():
    project = read('project.json')
    inv = read('sources/inventory.json')['files']
    for row in inv:
        p = ROOT / row['path']
        assert p.is_file(), row['path']
        assert p.stat().st_size == row['bytes'], row['path']
        assert hashlib.sha256(p.read_bytes()).hexdigest() == row['sha256'], row['path']
    assert len({r['path'] for r in inv}) == len(inv)
    dwg = sum(r['path'].lower().endswith('.dwg') for r in inv)
    assert dwg == project['source_dwg_count']
    sheets = read('model/sheets.json')
    assert {s['id'] for s in sheets['sheets']} == {'0t'} | {str(i) for i in range(1, 38)}
    assert len(sheets['sheets']) == project['source_sheet_count']
    for s in sheets['sheets'] + sheets['proposals']:
        p = ROOT / s['preview']
        assert p.is_file() and p.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
        assert (ROOT / s['source']).is_file(), s['source']
        if s['status'] == 'original':
            assert hashlib.sha256((ROOT/s['source']).read_bytes()).hexdigest() == s['source_sha256']
    model = read(project['base_model'])
    n = validate_mesh(model)
    variant = read('variants/rejected-mixed-pk/model.json')
    vn = validate_mesh(variant)
    originals = {e['id']: e for e in model['elements']}
    assert all(e == originals[e['id']] for e in variant['elements'] if e['id'] in originals)
    assert set(originals).issubset({e['id'] for e in variant['elements']})
    status = read('variants/rejected-mixed-pk/status.json')
    assert status['status'] == 'rejected' and not status['active_design'] and not status['approved_for_construction']
    assert project['active_structural_alternative'] is None and not project['engineering_approval']
    layout = read('variants/rejected-mixed-pk/layout.json')
    counts = {zone: sum(p['zone'] == zone for p in layout['panels']) for zone in ['inside', 'terrace', 'porch']}
    assert counts == {'inside': 10, 'terrace': 6, 'porch': 1}
    for name in ['README.md', 'CHANGELOG.md', 'docs/PROJECT.md', 'docs/DECISIONS.md', 'docs/STATUS.md', 'docs/ENGINEERING.md', 'docs/WORKFLOW.md']:
        assert (ROOT/name).is_file(), name
    result = dict(passed=True, source_files=len(inv), dwg=dwg, original_sheets=len(sheets['sheets']), original_elements=n, archived_variant_elements=vn, rejected_panel_counts=counts, engineering_approval=False)
    out = ROOT / 'build'; out.mkdir(exist_ok=True)
    (out/'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result

def build_viewer(rejected=False):
    verify()
    m = read('model/sheets.json')
    model = read('variants/rejected-mixed-pk/model.json' if rejected else 'model/house.json')
    rows = m['sheets'] + (m['proposals'] if rejected else [])
    sheets = []
    for s in rows:
        image = base64.b64encode((ROOT/s['preview']).read_bytes()).decode('ascii')
        sheets.append(dict(s, image='data:image/png;base64,' + image))
    template = (ROOT/'web/viewer.html').read_text()
    if rejected:
        template = template.replace('<strong>ВИЛЕЯ</strong>', '<strong style="color:#edaa8d">ВИЛЕЯ · ВАРИАНТ ОТКЛОНЁН</strong>')
        template = template.replace("statuses:new Set(['original'])", "statuses:new Set(['original','proposed'])")
        template = template.replace('floors:new Set(floorOrder)', "floors:new Set(floorOrder.filter(f=>!['second','roof'].includes(f)))")
        template = template.replace('function visible(e){return ', "function visible(e){if(state.statuses.has('proposed')&&(e.id==='vileya-3d-0003'||(e.status==='original'&&e.name.startsWith('Лёгкая крыша'))))return false;return ")
        template = template.replace('Плоские листы не синхронизируются с 3D.', 'ОТКЛОНЕНО: большие монолитные зоны не ускоряют стройку. Не текущий проект. Показаны габариты ПК без пустот. Плоские листы не синхронизируются с 3D.')
    else:
        template = template.replace('ПК/открытые площадки — неутверждённый отдельный эскиз; его расчёт и CAD используют разные схемы.', 'Смешанная раскладка ПК отклонена. В этой сборке только исходный дом; новая преимущественно сборная схема ещё не разработана.')
    template = template.replace("roof_main:'Основная крыша'", "hollow_core:'ПК — отклонённый вариант',infill_zone:'Остаточные зоны',beam_zone:'Зоны балок',support_axis:'Оси предлагаемых опор',roof_main:'Основная крыша'")
    data = json.dumps({'model': model, 'sheets': sheets}, ensure_ascii=False).replace('</', '<\\/')
    assert template.count('__PROJECT_DATA__') == 1
    out = ROOT/'build'/('vileya-rejected-pk.html' if rejected else 'vileya.html')
    out.write_text(template.replace('__PROJECT_DATA__', data), encoding='utf-8')
    print(str(out))
    return out

def export_3d():
    import ezdxf
    verify()
    model = read('model/house.json')
    doc = ezdxf.new('R2013'); doc.units = 4
    doc.appids.new('VILEYA')
    for e in model['elements']:
        layer = '__'.join([e['floor'], e['category'], e['status']])
        if layer not in doc.layers:
            doc.layers.new(layer)
            if e['status'] != 'original': doc.layers.get(layer).off()
        color = int(e['color'].lstrip('#'), 16)
        entities = []
        for f in e['faces']:
            ent = doc.modelspace().add_3dface([e['vertices'][i] for i in f], dxfattribs={'layer':layer,'true_color':color})
            ent.set_xdata('VILEYA', [(1000,e['id']), (1000,e['status'])])
            entities.append(ent)
        doc.groups.new(name=e['id'], description=e['name']).extend(entities)
    doc.set_modelspace_vport(height=20000, center=(4600,4675))
    out = ROOT/'build/vileya-3d.dxf'; doc.saveas(out)
    reread = ezdxf.readfile(out); audit = reread.audit()
    assert not audit.errors and not audit.fixes
    assert len(reread.modelspace().query('3DFACE')) == sum(len(e['faces']) for e in model['elements'])
    print(json.dumps({'file':str(out),'scope':'3D component only, no original 2D sheets','audit_errors':len(audit.errors)}, ensure_ascii=False))

def main():
    p = argparse.ArgumentParser();p.add_argument('command', choices=['verify','status','viewer','export-3d']);p.add_argument('--rejected', action='store_true');a=p.parse_args()
    if a.command=='verify': verify()
    elif a.command=='viewer': build_viewer(a.rejected)
    elif a.command=='export-3d': export_3d()
    else:
        cfg=read('project.json');print(json.dumps({'project':cfg['name'],'active_alternative':cfg['active_structural_alternative'],'next_goal':cfg['next_goal'],'rejected_variant':read('variants/rejected-mixed-pk/status.json')['reason']},ensure_ascii=False,indent=2))

if __name__=='__main__': main()
