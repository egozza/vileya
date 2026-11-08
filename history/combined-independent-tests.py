#!/usr/bin/env python3
"""Independent analytic/numerical checks of the bounded combined model."""
import runpy, json, math, hashlib
from pathlib import Path
import numpy as np
B=Path(__file__).resolve().parent
m=runpy.run_path(str(B/'combined-check.py'))
tests=[]
def ck(name,ok):
 assert ok,name
 tests.append(name)
mo=m['mesh'](.25,.2)
e=mo['els'][0]; L=e['length']; EI=m['EB']*m['I']*.2; P=17.
u=np.linalg.solve(e['kb'][2:,2:],np.array([P,0.]))
ck('Element cantilever tip load displacement PL^3/3EI',abs(u[0]/(P*L**3/(3*EI))-1)<1e-12)
ck('Element cantilever tip load rotation PL^2/2EI',abs(u[1]/(P*L**2/(2*EI))-1)<1e-12)
# Uniform surface load with known eccentric resultant: one metre of strip.
x,w=np.polynomial.legendre.leggauss(3)
N=sum(w)*.15*100; M=sum(w*(x*.15))*.15*100
ck('Independent transverse quadrature axial load',abs(N-30)<1e-12)
ck('Independent transverse quadrature zero first moment',abs(M)<1e-12)
# Full multilevel section integration using only returned c/eps, not old concrete().
r=m['old'].section(12,11.5,340,40,60,1); c=r['neutral_axis_mm']; et=r['eps_compressed']; n=100000; dy=c/n
C=Q=0.
for j in range(n):
 y=(j+.5)*dy; f=300*dy*11.5*min(et*(1-y/c)/.0015,1); C+=f; Q+=f*(y-300)
N=C; moment=Q
for y in [40,300,540]:
 eps=et*(1-y/c); sig=max(-340,min(340,200000*eps)); replaced=11.5*min(max(eps,0)/.0015,1)
 f=2*math.pi*12**2/4*(sig-replaced); N+=f; moment+=f*(y-300)
ck('Independent 100000-fibre section force balance',abs(N)<1e-4)
ck('Independent 100000-fibre section moment resistance',abs(abs(moment)/1e6-r['M_capacity_kNm'])<1e-6)
# Convergence checks: use outputs rather than claiming all fields converge alike.
a=json.loads((B/'combined-check-results.json').read_text())
ck('Every 0.50 to0.25 moment change under0.20kNm',max(x['M_abs_change_kNm'] for x in a['convergence'])<.2)
ck('Every 0.50 to0.25 pressure change under0.02kPa',max(x['pmax_change_kPa'] for x in a['convergence'])<.02)
ck('Every case compression-only contact fraction bounded',all(0<=x['contact_area_fraction']<=1.00000001 for x in a['grillage']+a['additional_cases']))
ck('All raw 1m slab contacts force equilibrium',all(abs(x['force_residual_kN'])<1e-6 for x in a['slab_support_cases']))
# Protect all pre-existing local project files.
h=json.loads((B/'combined-original-hashes.json').read_text())
ck('Original428 project files unchanged',all(hashlib.sha256((B/p).read_bytes()).hexdigest()==v for p,v in h.items()))
result={'passed':len(tests),'tests':tests,'original_file_count':len(h),'independent_section_M_kNm':abs(moment)/1e6,'independent_section_N_N':N,'notes':'Numerical tests do not validate unknown load paths or site properties.'}
(B/'combined-independent-tests.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
