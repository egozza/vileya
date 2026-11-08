#!/usr/bin/env python3
"""Вилея: предварительные сценарии, НЕ исполнительный расчёт/разрешение нагружать.
Stdlib. Единицы: м/кН/кПа; только section() использует мм/МПа/Н.
Запуск python3 foundation-krasnoyarsk-check.py; JSON/CSV рядом со скриптом.
Исходные DWG и предыдущий расчёт не изменяются. Никакой сети.
"""
import math, json, csv, importlib.util
from pathlib import Path
B=Path(__file__).resolve().parent
G=9.80665

def union(rs):
    xs=sorted({v for r in rs for v in (r[0],r[2])}); ys=sorted({v for r in rs for v in (r[1],r[3])})
    return sum((x1-x0)*(y1-y0) for x0,x1 in zip(xs,xs[1:]) for y0,y1 in zip(ys,ys[1:])
               if any(a<=(x0+x1)/2<=c and b<=(y0+y1)/2<=d for a,b,c,d in rs))

def geometry():
    w,l,b=9.2,9.35,.3
    main=[(0,0,w,b),(0,l-b,w,l),(0,0,b,l),(w-b,0,w,l),(b,3.45,w-b,3.75),(b,5.60,w-b,5.90)]
    ter=[(1,l,1.3,l+3),(7.9,l,8.2,l+3),(1,l+2.7,8.2,l+3)]
    por=[(2.55,-1.25,2.85,0),(6.35,-1.25,6.65,0),(2.55,-1.25,6.65,-.95)]
    # Пояс29:300 снаружи/250 внутри. Один верхний пояс, h условно0.2.
    belt=[(0,0,w,.3),(0,l-.3,w,l),(0,0,.3,l),(w-.3,0,w,l),(b,3.5,w-b,3.75),(b,5.60,w-b,5.85)]
    opening=2.85*1.85+.275*.900
    # Наружная кладка: объединение стен без двойного счёта углов.
    wall_plan=9.4*9.55-8.6*8.75
    return dict(main_footprint_m2=union(main),terrace_footprint_m2=union(main+ter)-union(main),
                porch_footprint_m2=union(main+por)-union(main),total_footprint_m2=union(main+ter+por),
                slab0_m2=w*l,stair_opening_m2=opening,slab1_m2=w*l-opening,
                terrace_slab_m2=7.4*3.1,porch_slab_m2=4.3*1.35,
                roof_main_projected_m2=10.7*10.85,roof_terrace_projected_m2=8.7*3.65,
                roof_porch_projected_m2=5.3*1.75,external_wall_plan_m2=wall_plan,
                belt_plan_m2=union(belt),belt_volume_h200_m3=union(belt)*.2,
                ext_openings_floor1_m2=9.4*1.75+2.8*2.25,
                ext_openings_floor2_m2=12.4*1.75)

# Нелинейная диаграмма бетона: линейный подъём до epsb1, затем плато Rb.
# Растянутый бетон исключён. Es=200000; упругопластическая арматура, epssu=.025.
# epsb1=.0015 и epsbu=.0035 — условная кратковременная двухлинейная диаграмма.
def concrete(c,etop,rb,b=300.):
    if etop<=.0015:
        C=b*rb*etop/.0015*c/2
        return C,C*c/3
    t=c*.0015/etop; yp=c-t
    C=b*rb*(c-t/2)
    # Прямой интеграл прямоугольника и треугольника диаграммы:
    Q=b*rb*(yp*yp/2+(t/2)*(yp+t/3))
    return C,Q

def section(d,rb=13.,rs=350.,atop=40.,abot=60.,sign=1):
    A=math.pi*d*d/4; h=600.; b=300.; Es=200000.
    physical=[atop,300.,h-abot]
    ys=physical if sign==1 else [h-y for y in physical]
    def state(c):
        far=max(ys)
        etop=min(.0035,.025*c/max(far-c,1e-9))
        C,Q=concrete(c,etop,rb,b)
        N=C; moment=Q-C*h/2; bars=[]
        for y in ys:
            eps=etop*(1-y/c)
            sig=max(-rs,min(rs,Es*eps))
            # Вычет замещённого бетона на площади2стержней ряда.
            sc=rb*min(max(eps,0)/.0015,1.)
            f=2*A*(sig-sc)
            N+=f; moment+=f*(y-h/2)
            bars.append(dict(y_from_compressed_face_mm=y,eps=eps,stress_MPa=sig,force_kN=f/1000))
        return N,abs(moment)/1e6,etop,bars,C,Q
    lo,hi=.01,599.99
    for _ in range(90):
        c=(lo+hi)/2
        if state(c)[0]>0: hi=c
        else: lo=c
    c=(lo+hi)/2; N,M,etop,bars,C,Q=state(c)
    return dict(d_mm=d,Rb_eff_MPa=rb,Rs_MPa=rs,axis_top_mm=atop,axis_bottom_mm=abot,
                sign=sign,neutral_axis_mm=c,eps_compressed=etop,curvature_per_mm=etop/c,
                M_capacity_kNm=M,N_residual_N=N,bars=bars,concrete_force_kN=C/1000,
                concrete_centroid_mm=Q/C,steel_total_mm2=6*A,
                minimum_extreme_row_mm2=.001*b*(h-(abot if sign==1 else atop)),
                actual_extreme_row_mm2=2*A,steel_strain_max=max(abs(v['eps']) for v in bars),
                failure_mode='steel strain' if etop<.0035-1e-10 else 'concrete strain')

def sls(d,M,atop=40.,abot=60.,Eb=30000.):
    # Трещиноватое упругое сечение, N=0; без tension-stiffening/ползучести.
    A=math.pi*d*d/4; ys=[atop,300.,600-abot]; Es=200000.
    def force(c):
        return Eb*300*c*c/2+sum(2*A*(Es-Eb if y<c else Es)*(c-y) for y in ys)
    lo,hi=0.,600.
    for _ in range(75):
        c=(lo+hi)/2
        if force(c)>0: hi=c
        else: lo=c
    c=(lo+hi)/2
    D=Eb*300*c**3/3+sum(2*A*(Es-Eb if y<c else Es)*(y-c)**2 for y in ys)
    kap=M*1e6/D
    sigmax=max(Es*kap*(y-c) for y in ys)
    return dict(d=d,M_kNm=M,neutral_axis_mm=c,EI_Nmm2=D,
                steel_stress_MPa=[Es*kap*(y-c) for y in ys],concrete_edge_MPa=Eb*kap*c,
                crack_upper_short_mm=1.*.5*sigmax/Es*400,
                crack_upper_long_mm=1.4*.5*sigmax/Es*400,
                warning='Трещиноватая модель; crack_upper: psi_s=1, ls=400, phi2=.5, phi3=1; не фактические трещины; после текучести неприменима')

def loads(g,level):
    # Диапазоны — сценарии, не статистические доверительные границы.
    # rho — эффективная кладка с влагой/клеем; не паспортная сухая D.
    pars={'light':(.45,.75,.25,.30,30.,15.,0.),
          'central':(.55,1.25,.45,.45,45.,25.,0.),
          'heavy':(.65,2.,.65,1.0,65.,40.,.20)}
    rho,finish,attic,roof,stair,misc,extra=pars[level]
    A0,A1=g['slab0_m2'],g['slab1_m2']; Af=133.46
    # Первый этаж кладка3.0; второй2.55 с поясом200 отдельно. Подтверждать привязку.
    H1,H2=3.,2.55
    ext_v=g['external_wall_plan_m2']*(H1+H2)-.4*(g['ext_openings_floor1_m2']+g['ext_openings_floor2_m2'])
    # Внутренние250: две линии8.6; первый этаж проход2.30 и два1.0/0.9;
    # второй:4двери900х2250; вентиляция560х250 — только сценарная поправка.
    int_v=.25*(2*8.6*(H1+H2)-(2.3+1.+.9)*2.25-4*.9*2.25)-4*.56*.25*.25
    # Перегородки150 по планам: суммарно~18м, высота2.75, 6дверей0.8х2.25.
    part_v=.15*(18*2.75-6*.8*2.25)
    roofA=g['roof_main_projected_m2']/math.cos(math.radians(20))
    components=[('Лента основная',g['main_footprint_m2']*.6*25,1.1),
                ('Плита над лентой200',A0*.2*25,1.1),
                ('Межэтажная плита200 с вырезом',A1*.2*25,1.1),
                ('Наружная кладка с проёмами',ext_v*rho*G,1.1),
                ('Внутренняя несущая кладка250',int_v*rho*G,1.1),
                ('Перегородки150 сценарий',part_v*rho*G,1.1),
                ('Верхний пояс h200 сценарий',g['belt_volume_h200_m3']*25,1.1),
                ('Отделка полов/стяжки',finish*Af,1.3),
                ('Чердак дерево/утепление/потолок',attic*A0,1.2),
                ('Крыша стропила/покрытие по скатам',roof*roofA,1.2),
                ('Лестница сценарий',stair,1.1),
                ('Перемычки/сети/окна/прочее резерв',misc,1.3),
                ('Неопределённость стеновой отделки',extra*Af,1.3)]
    out=[dict(name=n,characteristic_kN=v,design_kN=v*f,gamma_f=f,equivalent_mass_t=v/G) for n,v,f in components]
    Gk=sum(v for n,v,f in components); Gd=sum(v*f for n,v,f in components)
    Q=1.5*Af; atticQ=.7*A0
    # Чердачная .7 по8.2.3 без снижения, как длительная; отдельный источник.
    S=1.35*g['roof_main_projected_m2']; Smap=1.5*g['roof_main_projected_m2']
    combos={
        'SLS_full_snow_leading':Gk+atticQ+S+.9*Q,
        'SLS_full_occupancy_leading':Gk+atticQ+Q+.9*S,
        'ULS_snow_leading':Gd+1.3*atticQ+1.4*S+.9*1.3*Q,
        'ULS_occupancy_leading':Gd+1.3*atticQ+1.3*Q+.9*1.4*S,
        'SLS_long_lower_snow05':Gk+atticQ+.35*Q+.95*.5*S,
        'SLS_long_snow10':Gk+atticQ+.35*Q+.95*S,
        'ULS_map15_occupancy_leading':Gd+1.3*atticQ+1.3*Q+.9*1.4*Smap}
    return dict(scenario=level,parameters=dict(rho_t_m3=rho,finish_kPa=finish,attic_dead_kPa=attic,roof_dead_on_slope_kPa=roof,
                stairs_kN=stair,misc_kN=misc,extra_finish_kPa=extra,occupied_area_m2=Af,
                external_wall_volume_m3=ext_v,internal_wall_volume_m3=int_v,partition_volume_m3=part_v),
                components=out,Gk_kN=Gk,Gk_t=Gk/G,Gd_kN=Gd,Qres_kN=Q,Qattic_kN=atticQ,
                snow_kN=S,snow_design_kN=1.4*S,combinations={k:dict(kN=v,t=v/G,p_mean_kPa=v/g['main_footprint_m2']) for k,v in combos.items()})

def reactions(g,lc,method,limit='SLS'):
    # Шесть неперекрывающихся расчётных полос, площади суммируются15.93.
    names=['Наружная поперечная1','Внутренняя1','Внутренняя2','Наружная поперечная2','Боковая1','Боковая2']
    L=[9.2,8.6,8.6,9.2,8.75,8.75]
    if method=='oneway':
        frac=[1.875/9.35,2.8/9.35,2.8/9.35,1.875/9.35,0.,0.]
    else:
        weights=[0.]*6
        for i,a in enumerate([3.45,2.15,3.45]):
            end=a*a/4; long=(8.9*a-2*end)/2
            weights[i]+=long; weights[i+1]+=long; weights[4]+=end; weights[5]+=end
        frac=[x/sum(weights) for x in weights]
    ck={x['name']:x['characteristic_kN'] if limit=='SLS' else x['design_kN'] for x in lc['components']}
    wall=ck['Наружная кладка с проёмами']; iw=ck['Внутренняя несущая кладка250']
    belt=ck['Верхний пояс h200 сценарий']; footing=ck['Лента основная']
    # Все плиты/полы/перегородки/чердак/крыша на одни6линий — вариант распределения, не FEM.
    distributed=sum(ck.values())-wall-iw-belt-footing
    vq=lc['Qres_kN']*(.9 if limit=='SLS' else .9*1.3)+lc['Qattic_kN']*(1 if limit=='SLS' else 1.3)+lc['snow_kN']*(1 if limit=='SLS' else 1.4)
    rows=[]
    extL=2*9.2+2*8.75
    for i,n in enumerate(names):
        N=(distributed+vq)*frac[i]+footing*(L[i]/sum(L))+belt*(L[i]/sum(L))
        if i in (1,2): N+=iw/2
        else: N+=wall*L[i]/extL
        q=N/L[i]; e=.03
        rows.append(dict(line=n,length_m=L[i],tributary_fraction=frac[i],N_kN=N,q_kN_m=q,p_mean_kPa=q/.3,
                         p_edge_e30_kPa=q/.3*(1+6*e/.3),
                         R_required_edge12_e30_kPa=max(q/.3,q/.3*(1+6*e/.3)/1.2)))
    return dict(method=method,limit=limit,rows=rows,total_kN=sum(x['N_kN'] for x in rows),
                target_kN=sum(ck.values())+vq,residual_kN=sum(x['N_kN'] for x in rows)-sum(ck.values())-vq)

def climate(g):
    snow=[]
    for Sg in (1.35,1.5):
        for part,ang in [('main',20),('terrace',15),('porch',20)]:
            A=g['roof_'+part+'_projected_m2']
            snow.append(dict(part=part,angle_deg=ang,projected_area_m2=A,Sg_kPa=Sg,ce=1.,ct=1.,mu=1.,
                             characteristic_kN=A*Sg,design_kN=1.4*A*Sg,mass_t=A*Sg/G,
                             local_sensitivity_mu2_kN=A*Sg*2))
    # z_e=h: h~8.8м от земли с подъёмом конька, h<наименьшей ширины.
    h=6.2+.6+10.7/2*math.tan(math.radians(20))
    wind=[]
    for terr,k5,k10,z5,z10 in [('A',.75,1.,.85,.76),('B',.5,.65,1.22,1.06),('C',.4,.4,1.78,1.78)]:
        f=(h-5)/5; k=k5+(k10-k5)*f; zeta=z5+(z10-z5)*f
        pmean=.38*k; p=pmean*(1+zeta) # nu=1, xi=1 conditional rigid building
        # Whole bounding rectangle gives envelope, not exact sloping facade.
        H=p*1.3*9.55*h; M=H*h/2
        wind.append(dict(terrain=terr,height_m=h,k=k,zeta=zeta,nu=1.,xi=1.,base_mean_kPa=pmean,
                         base_with_pulsation_kPa=p,Hk_kN=H,Hd_kN=1.4*H,Mk_kNm=M,Md_kNm=1.4*M,
                         roof_uplift_cp08_kN=.8*p*g['roof_main_projected_m2'],
                         roof_uplift_cp12_kN=1.2*p*g['roof_main_projected_m2']))
    temps=[-15.7,-13.5,-5.6,2.7,9.9,16.4,18.6,15.8,9.1,1.8,-7.1,-13.1]
    Mt=sum(-t for t in temps if t<0); dfn=.23*math.sqrt(Mt)
    return dict(snow=snow,wind=wind,freezing=dict(months_C=temps,Mt=Mt,d0_clay_m=.23,dfn_m=dfn,df_unheated_m=1.1*dfn,
                embedment_m=.5,source='СП131.13330.2025, АВОК1–2026; СП22 5.5.3–5.5.4'))

def beams(section_rows,lc,rx):
    # Реальные сценарные нагрузки дома, но не установленная модель грунта.
    q=max(r['q_kN_m'] for r in rx['rows']); gap=2.3
    P=q*gap/2 # реакция края проёма при однопролётной передаче погонной нагрузки
    out=[]
    for factor in (1.,.2):
        EI=30e6*.3*.6**3/12*factor
        for ks in (5000.,15000.,50000.):
            beta=(ks*.3/(4*EI))**.25
            M=P/(4*beta)
            out.append(dict(model='infinite Winkler beam + excess point load',EI_factor=factor,EI_kNm2=EI,
                            ks_kN_m3=ks,beta_per_m=beta,base_q_kN_m=q,opening_m=gap,P_kN=P,
                            M_positive_kNm=M,M_reverse_kNm=-math.exp(-math.pi/2)*M,
                            max_additional_reaction_kN_m=P*beta/2,deflection_point_mm=P*beta/(2*ks*.3)*1000,
                            shear_near_point_kN=P/2))
    simple=[]
    for L in (1.,2.,3.):
        M=q*L*L/8; V=q*L/2
        simple.append(dict(model='unsupported segment simply supported limit',length_m=L,q_kN_m=q,M_kNm=M,V_kN=V))
    # Равновесное перераспределение проёма: убрать q на2.3м и поставить
    # по P=qL/2 у краёв; суммарная добавленная сила и момент равны нулю.
    # Интеграл по снятой нагрузке — квадратура серединами400точек.
    balanced=[]
    for x in out:
        beta=x['beta_per_m']
        def kernel(z):
            a=beta*abs(z)
            return math.exp(-a)*(math.cos(a)-math.sin(a))/(4*beta)
        moments=[]
        for i in range(601):
            z=-10/beta+20/beta*i/600
            mm=P*(kernel(z-gap/2)+kernel(z+gap/2))-q*gap/400*sum(kernel(z-(-gap/2+(j+.5)*gap/400)) for j in range(400))
            moments.append(mm)
        balanced.append(dict(ks_kN_m3=x['ks_kN_m3'],EI_factor=x['EI_factor'],M_max_kNm=max(moments),M_min_kNm=min(moments),
                             net_force_kN=2*P-q*gap,warning='Отдельная локальная модель проёма, не общая модель дома'))
    return dict(winkler_isolated_extra_point=out,balanced_opening=balanced,support_loss=simple)

def calculate():
    g=geometry(); ls=[loads(g,l) for l in ('light','central','heavy')]
    sec=[section(d,rb,rs,a,b,s) for d in (12.,16.) for rb in (10.,13.) for rs in (350.,435.)
         for a,b in ((40.,60.),(60.,60.),(80.,80.)) for s in (1,-1)]
    rx=[reactions(g,ls[1],m,lim) for m in ('oneway','twoway45') for lim in ('SLS','ULS')]
    c=climate(g)
    soil=[dict(R_kPa=R,N_formal_kN=R*g['main_footprint_m2'],equiv_t=R*g['main_footprint_m2']/G,
               above_footing_only_kN=R*g['main_footprint_m2']-g['main_footprint_m2']*.6*25,
               q_central_kN_m=R*.3,q_e30_edge12_kN_m=R*1.2*.3/1.6)
          for R in (100.,150.,200.,250.,300.,400.)]
    ecase=[]
    # Глобальная группа полос, не сплошной прямоугольник и НЕ площадь пристроек.
    # Численное точное интегрирование I площади объединения прямоугольников по сетке границ.
    rs=[(0,0,9.2,.3),(0,9.05,9.2,9.35),(0,0,.3,9.35),(8.9,0,9.2,9.35),( .3,3.45,8.9,3.75),(.3,5.60,8.9,5.90)]
    xs=sorted({v for r in rs for v in (r[0],r[2])}); ys=sorted({v for r in rs for v in (r[1],r[3])})
    Iy=0.
    for x0,x1 in zip(xs,xs[1:]):
        for y0,y1 in zip(ys,ys[1:]):
            if any(a<=(x0+x1)/2<=cc and bb<=(y0+y1)/2<=dd for a,bb,cc,dd in rs):
                Iy+=(y1-y0)*((x1-4.6)**3-(x0-4.6)**3)/3
    N=ls[1]['combinations']['ULS_occupancy_leading']['kN']
    for w in c['wind']:
        M=w['Md_kNm']; upl=1.4*w['roof_uplift_cp12_kN']
        ecase.append(dict(terrain=w['terrain'],N_before_uplift_kN=N,N_after_uplift_kN=N-upl,
                          eccentricity_global_m=M/(N-upl),I_group_m4=Iy,p_avg_kPa=(N-upl)/g['main_footprint_m2'],
                          delta_pressure_group_kPa=M*4.6/Iy))
    addons=[]
    for part,ang in [('terrace',15),('porch',20)]:
        A=g[part+'_slab_m2']; F=g[part+'_footprint_m2']; roofA=g['roof_'+part+'_projected_m2']
        roofG=.45*roofA/math.cos(math.radians(ang)); S=1.35*roofA
        GK=5*A+15*F+1.25*A+roofG
        GD=1.1*(5*A+15*F)+1.3*1.25*A+1.2*roofG
        addons.append(dict(part=part,Gk_kN=GK,Gk_t=GK/G,Gd_kN=GD,Qk_floor_kN=1.5*A,Snow_kN=S,
                           attachment_roof_dead50_kN=.5*roofG,attachment_snow50_kN=.5*S,
                           outer_roof_reaction50_kN=.5*(roofG+S),
                           per_post_if3_kN=.5*(roofG+S)/3,
                           mean_all_load_on_extension_only_kPa=(GK+1.5*A+S)/F,
                           warning='Деление на площадь пристройки только масштаб; часть крыши может уходить на дом'))
    for e,w in zip(ecase,c['wind']):
        U=1.4*w['roof_uplift_cp12_kN']
        # Сочетание с ведущим ветром, две сопровождающие нагрузки.
        e['N_wind_leading_kN']=ls[1]['Gd_kN']+1.3*ls[1]['Qattic_kN']+.9*1.3*ls[1]['Qres_kN']+.7*1.4*ls[1]['snow_kN']-U
        e['N_stability_no_snow_no_people_kN']=.9*ls[1]['Gk_kN']-U
        e['eccentricity_stability_m']=w['Md_kNm']/e['N_stability_no_snow_no_people_kN']
        e['asymmetric_roof_uplift_extra_moment_kNm']=U*10.7/4
    slab_edge_sensitivity=dict(nominal_area_m2=g['slab0_m2'],alternative_outer_area_m2=9.4*9.55,
                               two_slabs_extra_kN=2*(9.4*9.55-g['slab0_m2'])*5,
                               note='Проверить100мм краевые зоны/бетон/утеплитель на исполнительной схеме')
    return dict(warning='СЦЕНАРИИ, не допустимый вес построенного дома',gravity_kN_per_t=G,geometry=g,loads=ls,
                slab_edge_sensitivity=slab_edge_sensitivity,
                extensions=addons,snow_asymmetric_example_moment_kNm=.25*ls[1]['snow_kN']*10.7/4,
                climate=c,sections=sec,sls_sections=[sls(d,M) for d in (12.,16.) for M in (10.,20.,40.,60.)],
                reactions=rx,soil_parametric=soil,global_wind_eccentricity=ecase,
                beam_sensitivity=beams(sec,ls[1],rx[1]),
                shear_screen=[dict(Rbt_eff_MPa=r,Qb_lower_kN=.5*r*300*540/1000,Qb_C2h0_kN=.75*r*300*540/1000,
                                   Qb_upper_kN=2.5*r*300*540/1000) for r in (.7,.9,1.05)],
                hollow_slab_example=dict(area_m2=g['slab1_m2'],monolith_kPa=5.,assumed_hollow_kPa=3.,
                                        saving_kN=(5.-3.)*g['slab1_m2'],saving_t=(5.-3.)*g['slab1_m2']/G),
                heave_sensitivity=[dict(tau_kPa=t,uplift_side_per_m_kN=2*.5*t,footing_selfweight_per_m_kN=.3*.6*25)
                                   for t in (20.,50.,100.)])

def verify(r):
    tests=[]
    def ck(name,condition):
        assert condition,name
        tests.append(name)
    g=r['geometry']
    ck('areas union main15.93',abs(g['main_footprint_m2']-15.93)<1e-8)
    ck('areas union total21.51',abs(g['total_footprint_m2']-21.51)<1e-8)
    ck('independent ring+cross strips',abs(g['main_footprint_m2']-(9.2*9.35-8.6*8.75+2*.3*8.6))<1e-8)
    ck('tonne conversion',abs(1000/G*G-1000)<1e-9)
    for i,x in enumerate(r['reactions']): ck('line equilibrium '+str(i),abs(x['residual_kN'])<1e-8)
    ck('all section equilibrium',max(abs(x['N_residual_N']) for x in r['sections'])<1e-6)
    ck('section strains',all(x['steel_strain_max']<=.02500001 and x['eps_compressed']<=.00350001 for x in r['sections']))
    for d in (12.,16.):
        p=section(d,atop=60,abot=60,sign=1); n=section(d,atop=60,abot=60,sign=-1)
        ck('sign symmetry '+str(d),abs(p['M_capacity_kNm']-n['M_capacity_kNm'])<1e-8)
    ck('diameter capacity ordering',section(16)['M_capacity_kNm']>section(12)['M_capacity_kNm'])
    # Независимая численная интеграция диаграммы бетона,100000полос, без функции concrete().
    x=section(12); c=x['neutral_axis_mm']; et=x['eps_compressed']; n=100000; dy=c/n
    forces=[300*dy*13*min(et*(1-(i+.5)*dy/c)/.0015,1) for i in range(n)]
    C=sum(forces); Q=sum(f*(i+.5)*dy for i,f in enumerate(forces))
    C0,Q0=concrete(c,et,13)
    ck('independent fibre concrete force',abs(C-C0)/C0<1e-8)
    ck('independent fibre concrete moment',abs(Q-Q0)/Q0<1e-8)
    # Проверка равновесия бесконечной балки интегрированием реакции по обе стороны точки.
    x=r['beam_sensitivity']['winkler_isolated_extra_point'][0]; beta=x['beta_per_m']; P=x['P_kN']; dx=30/beta/100000
    R=2*sum(P*beta/2*math.exp(-beta*(i+.5)*dx)*(math.cos(beta*(i+.5)*dx)+math.sin(beta*(i+.5)*dx))*dx for i in range(100000))
    ck('Winkler integral reactions=P',abs(R-P)/P<1e-7)
    ck('Winkler point shear jump=P',abs(2*x['shear_near_point_kN']-P)<1e-9)
    r['verification']=dict(passed=len(tests),tests=tests,independent_concrete_force_kN=C/1000,
                            Winkler_integrated_reaction_kN=R,warning='Тесты арифметики не равны экспертизе инженерной модели')

if __name__=='__main__':
    r=calculate(); verify(r)
    (B/'foundation-krasnoyarsk-results.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    with (B/'foundation-krasnoyarsk-loads.csv').open('w') as f:
        wr=csv.DictWriter(f,fieldnames=['scenario','name','characteristic_kN','design_kN','gamma_f','equivalent_mass_t']); wr.writeheader()
        for x in r['loads']:
            for row in x['components']: wr.writerow(dict(scenario=x['scenario'],**row))
    print(json.dumps(dict(geometry=r['geometry'],loads=[dict(scenario=x['scenario'],Gk_kN=x['Gk_kN'],Gk_t=x['Gk_t'],combinations=x['combinations']) for x in r['loads']],
                         sections_baseline=[x for x in r['sections'] if x['Rb_eff_MPa']==13 and x['Rs_MPa']==350 and x['axis_top_mm']==40],
                         climate=r['climate'],reactions=r['reactions'],beam_sensitivity=r['beam_sensitivity'],verification=r['verification']),ensure_ascii=False,indent=2))
