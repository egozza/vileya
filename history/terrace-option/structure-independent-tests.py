#!/usr/bin/env python3
"""ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА. Independent arithmetic checks, no strength approval."""
import ast,json,hashlib,csv
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
source=(P/'structure-check.py').read_text(); tree=ast.parse(source)
funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('check','beam')]
ns={'np':np,'checks':[]};exec(compile(ast.Module(body=funcs,type_ignores=[]),'<beam-functions>','exec'),ns)
b=ns['beam'];tests=[]
def check(name,val):
    assert val,name
    tests.append(name)
r=b([0.,4.],[0.,4.],lambda x:8.)
check('UDL reaction analytic',max(abs(x-16) for x in r['reactions_kN'])<1e-6)
check('UDL moment analytic',abs(r['Mabs_kNm']-16)<1e-6)
check('UDL deflection analytic',abs(r['deflection_per_unit_EI']-5*8*4**4/384)<1e-6)
r2=b([0.,4.],[0.,4.],lambda x:16.)
check('linear load scale',abs(r2['Mabs_kNm']/r['Mabs_kNm']-2)<1e-7)
r3=b([0.,4.],[0.,4.],lambda x:8.,EI=2.)
check('stiffness changes displacement not reactions',abs(r3['deflection_per_unit_EI']/r['deflection_per_unit_EI']-.5)<1e-7 and max(abs(x-y) for x,y in zip(r3['reactions_kN'],r['reactions_kN']))<1e-6)
r4=b([0.,2.,4.],[0.,2.,4.],lambda x:10.)
check('continuous beam analytic 3 support reactions',max(abs(a-bb) for a,bb in zip(r4['reactions_kN'],[7.5,25,7.5]))<1e-6)
# Eccentric partial span patch: total 20 kN, resultant x=1 in span4 ->15/5.
r5=b([0.,2.,4.],[0.,4.],lambda x:10. if x<2 else 0.)
check('partial patch analytical reactions',max(abs(a-bb) for a,bb in zip(r5['reactions_kN'],[15.,5.]))<1e-6)
d=json.loads((P/'structure-loads.json').read_text())
check('delta independently reconstructed',abs(d['net_dead_change_kN']-(-402.5+9*1.24*9.80665+.785*9.80665+(80.5-9*3.48*1.19-2.08*1.19)*5.5+11+sum(p['Gk_kN']-p['old_roof_Gk_kN'] for p in d['parts'])))<1e-7)
with (P/'structure-loads.csv').open() as f:ll=list(csv.DictReader(f))
check('CSV delta independent sum',abs(sum(float(r['Gk_kN']) for r in ll if r['part']!='BASE_UNCHANGED')-d['net_dead_change_kN'])<1e-7)
with (P/'structure-reactions.csv').open() as f:rr=list(csv.DictReader(f))
with (P/'structure-columns.csv').open() as f:cc=list(csv.DictReader(f))
check('CSV cases exact count',len(rr)==len(d['cases']))
check('CSV columns exact count',len(cc)==sum(len(r['columns']) for r in d['cases']))
check('every pressure uses LOCAL 300x250 not entire strip',all(abs(c['p_strip_local_250mm_length_no_spreading_kPa']-c['base_SLS_including_column_scenario_kN']/.075)<1e-7 for r in d['cases'] for c in r['columns']))
check('no dilution into other foundations',all(abs(c['Areq_R250_m2']*250-c['base_SLS_including_column_scenario_kN'])<1e-7 for r in d['cases'] for c in r['columns']))
check('no lower slab removal',all(float(r['Gk_kN'])>0 for r in ll if r['part']=='BASE_UNCHANGED'))
hashes=json.loads((P/'structure-original-hashes.json').read_text())
check('all old content hashes unchanged',all(hashlib.sha256(Path(s).read_bytes()).hexdigest()==h for s,h in hashes.items()))
report=(P/'structure-review.md').read_text()
check('report warning present',report.count('ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА')>=2)
check('critical drawing discrepancy disclosed','не совпадает с21' in report and '125мм' in report)
check('no mandatory roof9 snow-plus-people', 'НЕ учитываются одновременно со снегом' in report)
result={'warning':'ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА','passed':len(tests),'tests':tests,'cases':len(d['cases']),'column_case_rows':len(cc),'load_ledger_rows':len(ll),'unchanged_originals':len(hashes)}
(P/'structure-independent-tests.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False,indent=2))
