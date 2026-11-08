#!/usr/bin/env python3
"""Независимая предварительная проверка; stdlib, без изменения DWG/JSON.
Запуск: python3 foundation-independent-check.py
Все сценарии условны; это НЕ расчёт фактически построенного дома.
Единицы: сечения мм, МПа; нагрузки кН, м, кПа; моменты кН*м.
"""
import json
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent

def area(d, n=1):
    return n * math.pi * d*d / 4

def flexure(d, n=2, b=300., h=600., axis=60., rs=350., rb=13.):
    """Только крайний растянутый ряд, остальные стержни не учтены.
    СП63 8.1.9, при x<=xi_R*h0; N=0, анкеровка обеспечена.
    axis — расстояние от грани до ОСИ арматуры, не защитный слой.
    rb — УЖЕ эффективное сопротивление, заданное условно, не класс бетона.
    """
    if min(d,n,b,h,rs,rb)>0 and 0<axis<h:
        a=area(d,n); h0=h-axis; x=rs*a/(rb*b)
        return dict(d=d,n=n,b=b,h=h,axis=axis,Rs=rs,Rb_eff=rb,As=a,
                    h0=h0,x=x,xi=x/h0,M=rs*a*(h0-x/2)/1e6,
                    As_min=0.001*b*h0,mu_percent=100*a/(b*h0))
    raise ValueError('Invalid section')

def rectangles_union(rectangles):
    """Точная площадь объединения прямоугольников, без двойного счёта узлов."""
    xs=sorted({x for r in rectangles for x in (r[0],r[2])})
    ys=sorted({y for r in rectangles for y in (r[1],r[3])})
    return sum((x1-x0)*(y1-y0) for x0,x1 in zip(xs,xs[1:])
               for y0,y1 in zip(ys,ys[1:])
               if any(a <= (x0+x1)/2 <= c and b <= (y0+y1)/2 <= d
                      for a,b,c,d in rectangles))

def plan():
    # Лист17: основная бетонная рамка 9.20 x 9.35, b=0.30;
    # чистые отсеки 3.15 / 1.85 / 3.15, два внутренних ригеля-ленты.
    w,l,b=9.2,9.35,.3
    main=[(0,0,w,b),(0,l-b,w,l),(0,0,b,l),(w-b,0,w,l),
          (b,b+3.15,w-b,b+3.15+b),
          (b,b+3.15+b+1.85,w-b,b+3.15+b+1.85+b)]
    # Терраса: наружный выступ 7.2 x 3.0 от верхней грани основной рамки.
    terrace=[(1,l,1+b,l+3),(w-1-b,l,w-1,l+3),(1,l+3-b,w-1,l+3)]
    # Крыльцо: наружный выступ 4.1 x 1.25, общий задний край уже в main.
    porch=[(2.55,-1.25,2.55+b,0),(2.55+4.1-b,-1.25,2.55+4.1,0),
           (2.55,-1.25,2.55+4.1,-1.25+b)]
    return dict(main=rectangles_union(main),
                terrace_added=rectangles_union(main+terrace)-rectangles_union(main),
                porch_added=rectangles_union(main+porch)-rectangles_union(main),
                total=rectangles_union(main+terrace+porch))

def bearing(q,b,e=0.):
    # q — полная вертикальная погонная сила, e — поперечный эксцентриситет.
    if abs(e)>b/6 + 1e-12: raise ValueError('Требуется модель неполного контакта')
    return dict(q=q,b=b,e=e,p_avg=q/b,p_max=q/b*(1+6*abs(e)/b),
                p_min=q/b*(1-6*abs(e)/b))

def load_example():
    # Все величины НИЖЕ — не нормативные коэффициенты и не фактические нагрузки.
    # Сценарий полных двух плит по площади основного контура стен без вычетов.
    A=9.55*9.4; perimeter=2*(9.55+9.4); g=9.80665
    parts={
        'two_slabs_200mm':2*.2*A*25,
        'external_aac_gross':perimeter*.4*5.75*.5*g,
        'finishes_and_partitions_two_levels':2*A*1.5,
        'residential_variable_two_levels':2*A*1.5,
        'attic_and_roof_dead_projected':A*1.,
        'snow_projected_conditional':A*1.8,
        'strip_selfweight_main':plan()['main']*.6*25,
    }
    return dict(assumed_area=A,assumed_wall_height=5.75,
                components_kN=parts,total_kN=sum(parts.values()),
                pressure_over_main_kPa=sum(parts.values())/plan()['main'],
                warning='Не учтены отдельным обмером лестница, пояса, терраса, свесы; стены без вычета проёмов. НЕ верхняя/нижняя граница.')

def source_audit():
    names=['2','10','10-Вид-1','11','11-Вид-1','17','17-Вид-1','18','18-Вид-1','19']
    names += ['19-Вид-'+str(i) for i in range(1,6)]
    names += ['20']+['20-Вид-'+str(i) for i in range(1,5)]
    names += ['21','21-Вид-1','22','22-Вид-1','28','28-Вид-1','28-Вид-2','28-Вид-3','29','29-Вид-1','31','31-Вид-1','35','35-Вид-1']
    rows=[]
    for name in names:
        p=BASE/'extracted'/(name+'.texts.json')
        d=json.loads(p.read_text())
        rows.append(dict(sheet=name,text_entities=len(d['texts']),xref_count=len(d['refs'])))
    return rows

def calculate():
    sections=[flexure(d,axis=a,rb=rb,rs=rs) for rs in (350.,435.)
              for rb in (10.,13.) for a in (40.,60.,80.) for d in (12.,16.)]
    base12=flexure(12);base16=flexure(16)
    return dict(
        caveat='Параметрические сценарии, не заключение о безопасности',
        steel=dict(A12=area(12),A16=area(16),ratio=area(12)/area(16),
                   reduction_percent=100*(1-area(12)/area(16)),
                   six12=area(12,6),six16=area(16,6),
                   tension_row12=area(12,2),tension_row16=area(16,2),
                   required_count_ratio=area(16)/area(12),
                   six12_vs_six16_A400_to_A500=area(12)*435/(area(16)*350)),
        support_area_m2=plan(),
        baseline_2bar_only=[base12,base16],
        baseline_capacity_ratio=base12['M']/base16['M'],
        conditional_sections=sections,
        pressure_cases=[bearing(q,b,e) for b in (.3,.4,.5)
                        for q in (30.,50.,70.) for e in (0.,.03)],
        required_b_for_q50=[dict(R=R,b=50/R) for R in (100.,150.,200.,250.,300.)],
        equivalent_simple_span=[dict(q=q,d=d,L=math.sqrt(8*flexure(d)['M']/q))
                                for q in (20.,40.,60.) for d in (12.,16.)],
        same_M_stress_example=[dict(d=d,M=20.,z=.5,
                                   sigma_MPa=20e6/(area(d,2)*500)) for d in (12.,16.)],
        settlement_scale=[dict(p_kPa=150.,B_m=.3,E_MPa=E,
                               s_mm_times_unknown_influence=150*.3/(E*1000)*1000)
                          for E in (5.,10.,20.)],
        load_example=load_example(),
        local_line_load_example=dict(
            tributary_width_m=(3.15+1.85)/2+.3,
            assumed_summed_surface_load_kPa=2*5+2*1.5+2*1.5+1+1.8,
            q_kN_m=((3.15+1.85)/2+.3)*(2*5+2*1.5+2*1.5+1+1.8)
                    +.25*5.75*.5*9.80665+.3*.6*25,
            p_kPa=(((3.15+1.85)/2+.3)*(2*5+2*1.5+2*1.5+1+1.8)
                    +.25*5.75*.5*9.80665+.3*.6*25)/.3),
        slab_weight_per_m2=.2*25,
        wall_weight_two_levels_per_m=[dict(rho=rho,q=.4*5.75*rho*9.80665)
                                      for rho in (.4,.5)],
        differential_heave_examples=[dict(delta_mm=delta,L_m=3.,relative=delta/3000.)
                                     for delta in (5.,10.,20.)],
        drawings_audit=source_audit())

def self_test():
    assert math.isclose(area(12)/area(16),.5625)
    assert math.isclose(rectangles_union([(0,0,2,2),(1,1,3,3)]),7)
    assert math.isclose(bearing(30,.3)['p_avg'],100)
    assert math.isclose(bearing(30,.3,.05)['p_min'],0,abs_tol=1e-10)
    assert flexure(16)['M']>flexure(12)['M']>0
    assert flexure(12)['As']>flexure(12)['As_min']
    assert len(source_audit())==34

if __name__=='__main__':
    self_test()
    result=calculate()
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print('SELF_TEST: PASS (7 assertions)',file=__import__('sys').stderr)
