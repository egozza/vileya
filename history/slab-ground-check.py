#!/usr/bin/env python3
"""Вилея: условные пути нагрузки и полоса плиты на односторонних пружинах.
Python 3.9+, только stdlib. python3 slab-ground-check.py
Не проект, не оценка фактических модулей. Старые файлы только читаются.
Единицы м, кН, кПа; раздел capacity использует мм, Н, МПа.
"""
import json, math, hashlib
from pathlib import Path
B = Path(__file__).resolve().parent
G = 9.80665
A, AF, FOOT = 86.02, 70.09, 15.93
OLD = json.loads((B/'foundation-krasnoyarsk-results.json').read_text())
BASE = next(x for x in OLD['loads'] if x['scenario']=='central')['combinations']['SLS_full_occupancy_leading']['kN']
PROTECTED = ['foundation-krasnoyarsk-check.md','foundation-krasnoyarsk-check.py','foundation-krasnoyarsk-results.json']

def hashes():
    return {p:hashlib.sha256((B/p).read_bytes()).hexdigest() for p in PROTECTED}

def solve_spd(a, f, bw=3):
    """Cholesky для симметричной положительной матрицы с полушириной bw."""
    n=len(f); c=[[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(max(0,i-bw), i+1):
            v=a[i][j]-sum(c[i][k]*c[j][k] for k in range(max(0,i-bw,j-bw),j))
            c[i][j]=math.sqrt(v) if i==j else v/c[j][j]
    y=[0.0]*n
    for i in range(n):
        y[i]=(f[i]-sum(c[i][j]*y[j] for j in range(max(0,i-bw),i)))/c[i][i]
    x=[0.0]*n
    for i in range(n-1,-1,-1):
        x[i]=(y[i]-sum(c[j][i]*x[j] for j in range(i+1,min(n,i+bw+1))))/c[i][i]
    return x

def beam(L=3.15, q=7.75, k=5000., factor=1., gap_mm=0., profile='uniform', n=60, initial_pressure=0.):
    """Полоса1м, шарниры на лентах; основание k*max(w-gap,0).
    EI=30ГПа*I*factor. Жёсткие по вертикали ленты; нет связи на момент.
    initial_pressure=0: затвердевшая ненапряжённая плита, затем приложена q.
    initial_pressure=5: при твердении уже действовало равномерное давление5кПа
    без изгиба (идеализированная стадия бетонирования на засыпке).
    q всегда полная нагрузка, gap — последующее смещение поддержки относительно лент.
    Моделирует только идеализированное равномерное начальное обжатие,
    не реальные неравномерные деформации при бетонировании и общую осадку дома.
    """
    EI=30e6*.2**3/12*factor; h=L/n; nd=2*(n+1)
    K=[[0.0]*nd for _ in range(nd)]; F=[0.0]*nd
    t=[[12,6*h,-12,6*h],[6*h,4*h*h,-6*h,2*h*h],[-12,-6*h,12,-6*h],[6*h,2*h*h,-6*h,4*h*h]]
    ke=[[v*EI/h**3 for v in row] for row in t]
    fe=[q*h/2,q*h*h/12,q*h/2,-q*h*h/12]
    for e in range(n):
        ids=[2*e+i for i in range(4)]
        for i in range(4):
            F[ids[i]]+=fe[i]
            for j in range(4): K[ids[i]][ids[j]]+=ke[i][j]
    free=[i for i in range(nd) if i not in (0,2*n)]
    index={v:i for i,v in enumerate(free)}
    gaps=[]
    for j in range(n+1):
        x=j/n
        mult=1. if profile=='uniform' else (1. if 1/3<=x<=2/3 else 0.) if profile=='middle' else x
        gaps.append(gap_mm/1000*mult-(initial_pressure/k if k else 0.))
    active=set(range(1,n)) if k else set()
    seen=set()
    for it in range(100):
        key=tuple(sorted(active))
        if key in seen: raise ArithmeticError('active-set cycling')
        seen.add(key)
        mat=[[K[i][j] for j in free] for i in free]; rhs=[F[i] for i in free]
        for j in active:
            z=index[2*j]; spring=k*h
            mat[z][z]+=spring; rhs[z]+=spring*gaps[j]
        u=solve_spd(mat,rhs); d=[0.0]*nd
        for j,i in enumerate(free): d[i]=u[j]
        nxt={j for j in range(1,n) if k and d[2*j]>gaps[j]+1e-12}
        if nxt==active: break
        active=nxt
    else: raise ArithmeticError('no contact convergence')
    edge_ground=[k*h/2*max(-gaps[j],0) for j in (0,n)]
    rg=sum(k*h*max(d[2*j]-gaps[j],0) for j in range(1,n))+sum(edge_ground)
    end=[-(sum(K[i][j]*d[j] for j in range(nd))-F[i]) for i in (0,2*n)]
    end=[x-y for x,y in zip(end,edge_ground)]
    moments=[]
    for e in range(n):
        v=d[2*e:2*e+4]
        for s in (0.,.5,1.):
            dd=[(-6+12*s)/h**2,(-4+6*s)/h,(6-12*s)/h**2,(-2+6*s)/h]
            moments.append(-EI*sum(x*y for x,y in zip(v,dd)))
    return dict(L_m=L,q_kPa=q,k_kN_m3=k,EI_factor=factor,EI_kNm2=EI,gap_mm=gap_mm,profile=profile,initial_pressure_kPa=initial_pressure,
                ground_kN_per_strip=rg,ground_fraction=rg/(q*L),end_reactions_kN=end,
                force_residual_kN=rg+sum(end)-q*L,contact_fraction_length=len(active)/n,
                w_max_mm=max(d[::2])*1000,M_max_kNm_m=max(moments),M_min_kNm_m=min(moments),
                p_max_kPa=max(k*max(d[2*j]-gaps[j],0) for j in range(n+1)),iterations=it+1,n=n)

def capacity(d_eff=152., rs=350., rb=13.):
    steel=math.pi*12**2/4*1000/250
    x=rs*steel/(rb*1000)
    return dict(h0_mm=d_eff,As_mm2_m=steel,Rs_MPa=rs,Rb_eff_MPa=rb,x_mm=x,
                M_Rd_kNm_m=rs*steel*(d_eff-x/2)/1e6,
                min_As_mm2_m=.001*1000*d_eff)

def cracked(L,q,d_eff=152.):
    As=math.pi*12**2/4*4; E=30000.; Es=200000.; h=200.; a=200-d_eff
    # Symmetric pair of top/bottom grids at the same ordinate in this direction.
    ys=[a,d_eff]; alpha=Es/E; lo,hi=0.,h
    for _ in range(70):
        c=(lo+hi)/2
        force=1000*c*c/2+sum(As*(alpha-1 if y<c else alpha)*(c-y) for y in ys)
        if force>0: hi=c
        else: lo=c
    c=(lo+hi)/2
    I=1000*c**3/3+sum(As*(alpha-1 if y<c else alpha)*(y-c)**2 for y in ys)
    EI=E*I/1e9 # Nmm2 -> kNm2
    M=q*L*L/8
    return dict(L_m=L,q_kPa=q,h0_mm=d_eff,neutral_axis_mm=c,EI_cracked_kNm2=EI,
                EI_ratio=I/(1000*200**3/12),sigma_bottom_MPa=alpha*M*1e6*(d_eff-c)/I,
                w_elastic_cracked_mm=5*q*L**4/(384*EI)*1000,
                note='Без растянутого бетона и ползучести; не проверка ширины трещин/предельного прогиба')

def calculate():
    routes=[]
    for f in (0.,.5,1.,AF/A):
        direct=f*5*A; strips=BASE-direct
        routes.append(dict(fraction_selfweight=f,N_strips_kN=strips,N_strips_t=strips/G,
            N_direct_kN=direct,N_direct_t=direct/G,N_ground_building_kN=BASE,
            reduction_of_original_percent=100*direct/BASE,p_mean_strips_kPa=strips/FOOT,
            p_direct_on_fill_kPa=direct/AF))
    pressure=[]
    for model in ('oneway','twoway45'):
        rx=next(x for x in OLD['reactions'] if x['method']==model and x['limit']=='SLS')
        # Original reactions use snow-leading SLS, not occupancy-leading BASE.
        for f in (0.,.5,1.):
            for row in rx['rows']:
                q=row['q_kN_m']-f*5*A*row['tributary_fraction']/row['length_m']
                pressure.append(dict(model=model,f=f,line=row['line'],q_kN_m=q,p_mean_kPa=q/.3,
                    p_edge_e30_kPa=q/.3*1.6,R_required_if_edge12_kPa=max(q/.3,q/.3*1.6/1.2)))
    layers=[]
    # Deliberate sensitivity ranges, NOT manufacturer's elastic moduli or site measurements.
    for ex in (2000.,5000.,10000.,20000.):
        for mf in (10000.,30000.,80000.):
            for ks in (1000.,5000.,20000.):
                k=1/(.1/ex+.4/mf+1/ks)
                layers.append(dict(M_xps_kPa=ex,M_fill_kPa=mf,k_subgrade_kN_m3=ks,k_effective_kN_m3=k))
    picked=[layers[0],next(x for x in layers if x['M_xps_kPa']==5000 and x['M_fill_kPa']==30000 and x['k_subgrade_kN_m3']==5000),layers[-1]]
    cases=[]
    for L in (3.,3.15):
        for layer_id,layer in enumerate(picked):
            for factor in (1.,.2,.08):
                for gap in (0.,1.,3.,5.,10.):
                    for q in (5.,7.75):
                        cases.append(dict(layer_id=layer_id,**beam(L,q,layer['k_effective_kN_m3'],factor,gap)))
        for factor in (1.,.2,.08):
            for profile in ('middle','ramp'):
                cases.append(dict(layer_id=1,**beam(L,7.75,picked[1]['k_effective_kN_m3'],factor,5.,profile)))
        for layer_id,layer in enumerate(picked):
            for factor in (1.,.2,.08):
                for gap in (0.,1.,3.,5.,10.):
                    cases.append(dict(layer_id=layer_id,**beam(L,7.75,layer['k_effective_kN_m3'],factor,gap,initial_pressure=5.)))
    bridge=[]
    for L in (3.,3.15):
        for case,q in [('selfweight',5.),('service_floor',7.75),('design_floor',9.075),('design_floor_heavy_finish',10.05)]:
            bridge.append(dict(case=case,L_clear_scenario_m=L,L_model_m=L,q_kPa=q,M_kNm_m=q*L**2/8,V_kN_m=q*L/2,
                w_gross_mm=5*q*L**4/(384*20000)*1000,
                add_M_center_line_5kN_m=5*L/4))
        Le=L+.3
        bridge.append(dict(case='design_floor_support_axis_sensitivity',L_clear_scenario_m=L,L_model_m=Le,q_kPa=9.075,
                    M_kNm_m=9.075*Le**2/8,V_kN_m=9.075*Le/2))
    return dict(warning='Условные сценарии; фактическая пригодность дома не установлена',
        source_baseline_kN=BASE,source_baseline_t=BASE/G,geometry=dict(slab_m2=A,fill_clear_m2=AF,footing_m2=FOOT),
        load_routes=routes,local_strip_pressure=pressure,layers_all=layers,layers_selected=picked,contact_cases=cases,
        bridge=bridge,slab_capacity=[capacity(d,rs,rb) for d in (152.,164.,170.) for rs in (340.,350.,435.) for rb in (10.,13.)],
        sls_cracked=[cracked(L,q,d) for L in (3.,3.15,3.3,3.45) for q in (7.75,6.775) for d in (152.,164.)],
        fill_gross=[dict(gamma_kN_m3=g,volume_m3=.4*AF,weight_kN=.4*AF*g,weight_t=.4*AF*g/G) for g in (18.,20.,22.)])

def verify(r):
    tests=[]
    def ck(name,value):
        assert value,name
        tests.append(name)
    ck('slab weight430.1',abs(A*5-430.1)<1e-8)
    ck('areas partition',abs(AF+FOOT-A)<1e-8)
    ck('all load-route equilibria',all(abs(x['N_strips_kN']+x['N_direct_kN']-BASE)<1e-8 for x in r['load_routes']))
    ck('contact force equilibrium',all(abs(x['force_residual_kN'])<1e-5 for x in r['contact_cases']))
    ck('nonnegative contact',all(x['ground_fraction']>=0 and min(x['end_reactions_kN'])>=-1e-6 for x in r['contact_cases']))
    ck('contact no tensile pressure',all(x['p_max_kPa']>=0 for x in r['contact_cases']))
    ck('series stiffness bounded',all(x['k_effective_kN_m3']<min(x['M_xps_kPa']/.1,x['M_fill_kPa']/.4,x['k_subgrade_kN_m3']) for x in r['layers_all']))
    for L in (3.,3.15):
        x=beam(L,7.75,0)
        ck('bridge exact moment '+str(L),abs(x['M_max_kNm_m']/(7.75*L**2/8)-1)<.001)
        ck('bridge exact deflection '+str(L),abs(x['w_max_mm']/(5*7.75*L**4/(384*20000)*1000)-1)<1e-6)
    for layer in r['layers_selected']:
        k=layer['k_effective_kN_m3']; coarse=beam(3.15,7.75,k,.2,1,n=60); fine=beam(3.15,7.75,k,.2,1,n=120)
        ck('mesh ground force '+str(k),abs(coarse['ground_fraction']-fine['ground_fraction'])<.005)
        ck('mesh moment '+str(k),abs(coarse['M_max_kNm_m']-fine['M_max_kNm_m'])<.1)
    # Beam contact share decreases with a larger uniform gap at constant loading.
    for lid in (0,1,2):
        seq=sorted([x for x in r['contact_cases'] if x['L_m']==3.15 and x['layer_id']==lid and x['EI_factor']==.2 and x['q_kPa']==7.75 and x['profile']=='uniform' and x['initial_pressure_kPa']==0],key=lambda x:x['gap_mm'])
        ck('gap monotonic '+str(lid),all(a['ground_fraction']>=b['ground_fraction']-1e-8 for a,b in zip(seq,seq[1:])))
    x=beam(3.15,5.,4285.714285714285,.2,0,initial_pressure=5.)
    ck('casting preload selfweight equilibrium',abs(x['ground_fraction']-1)<.001 and x['M_max_kNm_m']<.01)
    return tests

if __name__=='__main__':
    before=hashes(); r=calculate(); tests=verify(r)
    assert before==hashes(), 'Old files changed'
    r['verification']=dict(passed=len(tests)+1,tests=tests+['protected old files unchanged'],protected_sha256=before)
    (B/'slab-ground-results.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(routes=r['load_routes'],layers=r['layers_selected'],bridge=r['bridge'],
        capacity_reference=capacity(),sls_reference=cracked(3.15,7.75),verification=r['verification']),ensure_ascii=False,indent=2))
