"""ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА. Независимые проверки данных, не прочности."""
from pathlib import Path
import json, math
import ezdxf, pymupdf
P=Path(__file__).parent
d=json.loads((P/'review-alternative.json').read_text());tests=[]
def ck(n,v):
    assert v,n
    tests.append(n)
ps=d['panels'];ck('total panel count17',len(ps)==17)
ck('catalogue dimensions',all(sorted([p['rect_mm'][2]-p['rect_mm'][0],p['rect_mm'][3]-p['rect_mm'][1]])==sorted({'ПК35':[3480,1190],'ПК21':[2080,1190],'ПК29':[2880,1190],'ПК42':[4180,1190]}[p['catalogue_family']]) for p in ps))
ck('seven original four proposed',len(d['original_project_columns'])==7 and len(d['proposed_columns'])==4)
ck('cold terrace separate facade',all(p['rect_mm'][3]<=-150 for p in ps if p['region']=='terrace'))
ck('cold porch separate facade',all(p['rect_mm'][1]>=9500 for p in ps if p['region']=='porch'))
for name,states in d['reaction_scenarios'].items():
    for st,v in states.items():
        t=v['terrace_inner_beam'];f=sum(v['terrace_original_column_reactions_kN'])+t['R_left_kN']+t['R_right_kN']
        ck(name+st+' terrace force',math.isclose(f,v['q_terrace_kPa']*d['areas_m2']['terrace'],rel_tol=1e-10))
        ck(name+st+' porch force',math.isclose(sum(b['R_left_kN']+b['R_right_kN'] for b in v['porch_side_beams']),v['q_porch_kPa']*d['areas_m2']['porch'],rel_tol=1e-10))
        # Independent uniform beam scale: small width gaps/end20mm explain <1% difference.
        approx=t['load_kN']*7.15/8
        ck(name+st+' inner beam M scale',abs(t['M_positive_kNm']/approx-1)<.01)
cad=ezdxf.readfile(P/'review-alternative.dxf')
ck('DXF audit',not cad.audit().errors)
ck('proposal layer', 'ПРЕДЛАГАЕТСЯ' in cad.layers)
ck('CAD warning',any('ПРЕДВАРИТЕЛЬНО' in e.dxf.text for e in cad.modelspace().query('TEXT')))
for fn in ['review-alternative.pdf','review-source-fragments.pdf','review-roof-manufacturer-source.pdf']:
    pdf=pymupdf.open(P/fn)
    ck(fn+' warning every page',all('ПРЕДВАРИТЕЛЬНО' in p.get_text() for p in pdf))
ck('report warning','ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА' in (P/'review-catalogue.md').read_text())
result=dict(warning=d['warning'],passed=len(tests),tests=tests,files={f.name:f.stat().st_size for f in P.glob('review-*') if f.is_file()},total_panels=len(ps))
(P/'review-independent-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False,indent=2))
