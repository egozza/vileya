#!/usr/bin/env python3
"""ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА. Сценарий нагрузок, не проект.
Run with cad-venv Python. Does not import or execute prior project scripts.
Units: m, kN, kPa. All invented sizes explicitly scenario-only.
"""
from pathlib import Path
import json, csv, hashlib, math
import numpy as np
import ezdxf
from ezdxf import bbox
OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
WARNING='ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА'
g=9.80665
checks=[]
def check(name,ok):
    assert ok,name
    checks.append(name)
def beam(nodes,supports,qfun,EI=1.):
    """Euler beam, piecewise UDL, free rotations; qfun evaluated at midpoint.
    Nodes include ALL changes of q. Returns signed section moments and reactions.
    """
    # Refine also for SLS deflection: support-only nodes miss midspan sag.
    nodes=sorted(set(round(float(x),12) for a,b in zip(nodes[:-1],nodes[1:]) for x in np.linspace(a,b,17)))
    n=len(nodes); K=np.zeros((2*n,2*n)); F=np.zeros(2*n); els=[]
    for i,(x0,x1) in enumerate(zip(nodes[:-1],nodes[1:])):
        L=x1-x0; q=qfun((x0+x1)/2)
        k=EI/L**3*np.array([[12,6*L,-12,6*L],[6*L,4*L*L,-6*L,2*L*L],[-12,-6*L,12,-6*L],[6*L,2*L*L,-6*L,4*L*L]])
        f=q*np.array([L/2,L*L/12,L/2,-L*L/12]); ix=np.arange(2*i,2*i+4)
        K[np.ix_(ix,ix)]+=k; F[ix]+=f; els.append((ix,k,f,q,L))
    fixed=[2*min(range(n),key=lambda i:abs(nodes[i]-s)) for s in supports]
    free=[i for i in range(2*n) if i not in fixed]; u=np.zeros(2*n)
    u[free]=np.linalg.solve(K[np.ix_(free,free)],F[free]); r=K@u-F
    rr=[-float(r[i]) for i in fixed]; moments=[]; shears=[]
    for ix,k,f,q,L in els:
        e=k@u[ix]-f
        for t in np.linspace(0,L,101):
            moments.append(float(-e[1]+e[0]*t+q*t*t/2)); shears.append(float(e[0]+q*t))
    total=sum(q*L for _,_,_,q,L in els)
    check('beam force equilibrium',abs(sum(rr)-total)<1e-6)
    check('beam moment equilibrium',abs(sum(R*s for R,s in zip(rr,supports))-sum(q*L*(nodes[i]+L/2) for i,(_,_,_,q,L) in enumerate(els)))<1e-5)
    return dict(reactions_kN=rr,Mabs_kNm=max(map(abs,moments)),Vabs_kN=max(map(abs,shears)),total_kN=total,deflection_per_unit_EI=max(map(abs,u[::2])))

def source_geometry():
    d=ezdxf.readfile(ROOT/'extracted/21-Вид-1.dxf'); cols=[]
    X=-3911.62735669265; Y=5434.67992742950
    for e in d.modelspace().query('HATCH'):
        if e.dxf.layer!='A-WALL': continue
        b=bbox.extents([e]); w=b.extmax.x-b.extmin.x; h=b.extmax.y-b.extmin.y
        if abs(w-250)<.01 and abs(h-250)<.01:
            p=[round(((b.extmin.x+b.extmax.x)/2-X)/1000,6),round((Y-(b.extmin.y+b.extmax.y)/2)/1000,6)]
            if p not in cols: cols.append(p)
    cols.sort(key=lambda p:(p[1],p[0])); check('six structural-plan columns',len(cols)==6)
    check('four terrace columns',sum(p[1]<0 for p in cols)==4)
    lines=[]
    for e in ezdxf.readfile(ROOT/'extracted/4-Вид-1.dxf').modelspace().query('LINE'):
        if e.dxf.layer=='A-COLS': lines.append([list(e.dxf.start),list(e.dxf.end)])
    return dict(warning=WARNING,origin_DXF=[X,Y],axes='x right, y down; m; origin NW main concrete',columns_sheet21_m=cols,architecture_sheet4_A_COLS_lines=lines,architecture_terrace_centres_m=[[1.025,-1.475],[8.175,-1.475],[2.225,-2.975],[6.975,-2.975]],note='21 shows 250 square masonry outlines; 4 shows 200 square A-COLS, different positions. Neither is an as-built survey. No isolated pads evidenced.')

# Independent elementary-beam benchmark.
b=beam([0.,3.],[0.,3.],lambda x:10.)
check('analytic simply-supported moment',abs(b['Mabs_kNm']-11.25)<1e-8)
check('analytic reactions',max(abs(r-15) for r in b['reactions_kN'])<1e-8)
check('analytic simply-supported deflection',abs(b['deflection_per_unit_EI']-5*10*3**4/384)<1e-7)
b2=beam([0.,2.,4.],[0.,2.,4.],lambda x:10.)
check('two equal continuous spans reactions',max(abs(a-b) for a,b in zip(b2['reactions_kN'],[7.5,25.,7.5]))<1e-6)
check('two equal continuous spans hogging',abs(b2['Mabs_kNm']-5.)<1e-6)
check('tonne conversion',abs(1*g/g-1)<1e-12)
geom=source_geometry(); (OUT/'structure-support-evidence.json').write_text(json.dumps(geom,ensure_ascii=False,indent=2))
# Catalog dimensions/masses verified via gksiana cards, not load approval.
catalog={'PK35':dict(length=3.48,width=1.19,mass_t=1.24),'PK21':dict(length=2.08,width=1.19,mass_t=.785),'PK33':dict(length=3.28,width=1.19,mass_t=1.175),'PK18':dict(length=1.78,width=1.19,mass_t=.68)}
# Existing conservative interior layout, NOT an optimized all-precast floor.
Ai=80.5; Ap=9*3.48*1.19+2.08*1.19
Gi_pan=(9*1.24+.785)*g; Gi_fill=(Ai-Ap)*.22*25
# additional downstand beam reserve BELOW slab volume, avoids double concrete count
Gi_beam=(2.45+1.15+1.2+4.0)*.25*.20*25
interior=dict(area_m2=Ai,panels_area_m2=Ap,remaining_area_m2=Ai-Ap,panels_Gk_kN=Gi_pan,fill_and_joint_envelope_Gk_kN=Gi_fill,additional_downstand_reserve_Gk_kN=Gi_beam,old_monolith_Gk_kN=Ai*5,new_Gk_kN=Gi_pan+Gi_fill+Gi_beam)
interior['delta_Gk_kN']=interior['new_Gk_kN']-interior['old_monolith_Gk_kN']
# Roof finishes decomposed: all assumptions, no mass hidden in universal 3 kPa.
roof_layers=[('уклонообразующий лёгкий слой 80мм,12кН/м3',.08*12,1.3),('стяжка 50мм,20кН/м3',.05*20,1.3),('мембрана/защита/дренаж',.15,1.3),('настил плитка на опорах',.65,1.2)]
roof_g=sum(x[1] for x in roof_layers); roof_d=sum(x[1]*x[2] for x in roof_layers)
parts=[dict(id='T',name='терраса',W=7.4,D=3.28,L=3.075,x0=.9,supports=[1.025,3.425,5.775,8.175],n=6,mark='PK33',beam_b=.25,beam_h=.40,old_area=31.75,old_angle=15,wall_axis=.1,outer_axis=-2.975),dict(id='P',name='крыльцо',W=4.3,D=1.78,L=1.425,x0=2.45,supports=[2.575,6.625],n=3,mark='PK18',beam_b=.25,beam_h=.45,old_area=9.28,old_angle=20,wall_axis=9.15,outer_axis=10.575)]
results=[]; ledger=[]; rows=[]
for p in parts:
    W,D,L=p['W'],p['D'],p['L']; c=catalog[p['mark']]; area=W*D
    panel_area=p['n']*c['length']*c['width']; rest=area-panel_area
    Gpanel=p['n']*c['mass_t']*g; Gfill=rest*.22*25
    # front and inner beams full depth below slab, no overlapping concrete counted.
    beam_q=p['beam_b']*p['beam_h']*25
    Gbeams=2*W*beam_q
    # side-edge guard weight goes half to house and half outer beam, front guard all outer.
    guard_q=.5; Gguard=guard_q*(W+2*D)
    Gk=Gpanel+Gfill+area*roof_g+Gbeams+Gguard
    Gd=1.1*(Gpanel+Gfill+Gbeams)+area*roof_d+1.1*Gguard
    oldG=.45*p['old_area']/math.cos(math.radians(p['old_angle']))
    record=dict(**p,area_m2=area,panel_area_m2=panel_area,infill_area_m2=rest,Gpanel_kN=Gpanel,Gfill_kN=Gfill,Gbeams_kN=Gbeams,Gguard_kN=Gguard,Gk_kN=Gk,Gd_kN=Gd,old_roof_Gk_kN=oldG,delta_Gk_kN=Gk-oldG)
    ledger.extend([dict(part=p['id'],item=k,Gk_kN=v,gamma_f=f,Gd_kN=v*f,warning=WARNING) for k,v,f in [('panels',Gpanel,1.1),('infill220_envelope',Gfill,1.1),('two_new_beams_scenario',Gbeams,1.1),('guard_dead_load_scenario',Gguard,1.1)]]+[dict(part=p['id'],item=k,Gk_kN=q*area,gamma_f=f,Gd_kN=q*area*f,warning=WARNING) for k,q,f in roof_layers])
    # full extent includes small symmetrical geometric ends outside reaction lines.
    a=(D-L)/2; yy=(np.arange(20000)+.5)*D/20000
    def react_load(q):
        q=np.broadcast_to(q,yy.shape); total=float(np.sum(q)*D/len(yy)); outer=float(np.sum(q*(yy-a)/L)*D/len(yy)); return total-outer,outer
    # floor dead load homogenized across width; catalog panels and full 220 infill included.
    deckg=(Gpanel+Gfill)/area+roof_g; deckd=1.1*(Gpanel+Gfill)/area+roof_d
    def case(name,load_k,load_d,scenario,mask_ranges=None):
        ik,ok=react_load(load_k); id_,od=react_load(load_d)
        qik=deckg*D/2+ik+beam_q+guard_q*D/W
        qok=deckg*D/2+ok+beam_q+guard_q*(1+D/W)
        qid=deckd*D/2+id_+1.1*beam_q+1.1*guard_q*D/W
        qod=deckd*D/2+od+1.1*beam_q+1.1*guard_q*(1+D/W)
        nodes=sorted(set([p['x0'],p['x0']+W]+p['supports']))
        qfk=lambda x:qok
        qfd=lambda x:qod
        fraction=1.
        if mask_ranges:
            nodes=sorted(set(nodes+[z for ab in mask_ranges for z in ab]))
            fraction=sum(b-a for a,b in mask_ranges)/W
            mask=lambda x:any(a<=x<=b for a,b in mask_ranges)
            qfk=lambda x:(qok-ok)+ok*mask(x)
            qfd=lambda x:(qod-od)+od*mask(x)
        bk=beam(nodes,p['supports'],qfk); bd=beam(nodes,p['supports'],qfd)
        qik-=ik*(1-fraction); qok-=ok*(1-fraction)
        qid-=id_*(1-fraction); qod-=od*(1-fraction)
        check('roof force balance '+name,abs((qik+qok)*W-(Gk+(ik+ok)*W*fraction))<1e-7)
        # demand-only section properties: assumed Ry=230MPa, E=200GPa, L/250 target NOT code verdict.
        Lmax=max(np.diff(p['supports'])); Wreq=bd['Mabs_kNm']/(230000)*1e6
        Ireq=bk['deflection_per_unit_EI']/(Lmax/250)/200000000*1e8
        # Demand of a one-metre strip; NO claim about catalogue resistance.
        qstrip=deckd+np.broadcast_to(load_d,yy.shape)
        Ri,Ro=react_load(qstrip)
        dy=D/len(yy); Qcum=np.cumsum(qstrip)*dy
        Mcum=yy*Qcum-np.cumsum(qstrip*yy)*dy
        Mstrip=Mcum-Ri*np.maximum(0,yy-a)-Ro*np.maximum(0,yy-a-L)
        if np.ndim(load_d)==0:
            analytic=(deckd+float(load_d))*(L*L/8-a*a/2)
            check('slab analytic uniform moment '+name,abs(float(np.max(np.abs(Mstrip)))-analytic)<2e-4)
        r=dict(part=p['id'],case=name,scenario=scenario,slab_Md_kNm_per_m=float(np.max(np.abs(Mstrip))),mask_ranges=mask_ranges,inner_line_SLS_kN=qik*W,outer_line_SLS_kN=qok*W,inner_line_ULS_kN=qid*W,outer_line_ULS_kN=qod*W,q_inner_SLS_kNm=qik,q_outer_SLS_kNm=qok,q_inner_ULS_kNm=qid,q_outer_ULS_kNm=qod,beam_SLS=bk,beam_ULS=bd,Wreq_elastic_steel_cm3=Wreq,Ireq_L250_steel_cm4=Ireq)
        cols=[]
        for j,(x,Nk,Nd) in enumerate(zip(p['supports'],bk['reactions_kN'],bd['reactions_kN'])):
            # self-weight of nominal column envelope250x250 h3m, existing but material not established.
            Nkbase=Nk+.25*.25*3*25; Ndbase=Nd+1.1*.25*.25*3*25
            cols.append(dict(id=p['id']+str(j+1),x_m=x,y_m=p['outer_axis'],roof_SLS_kN=Nk,roof_ULS_kN=Nd,base_SLS_including_column_scenario_kN=Nkbase,base_ULS_including_column_scenario_kN=Ndbase,Areq_R250_m2=Nkbase/250,strip_length_req_centred_b300_m=Nkbase/(250*.3),p_strip_local_250mm_length_no_spreading_kPa=Nkbase/(.3*.25),pmax_e125_no_spreading_kPa=2*Nkbase/(3*(.15-.125)*.25),column_gross_ULS_MPa=Ndbase/(.25*.25)/1000,foundation_status='300 strip geometry only; load spread, flexure, eccentricity and capacity NOT checked'))
        r['columns']=cols; results.append(r)
        rows.append(dict(part=p['id'],case=name,inner_SLS_kN=qik*W,outer_SLS_kN=qok*W,inner_ULS_kN=qid*W,outer_ULS_kN=qod*W,Mbeam_ULS_kNm=bd['Mabs_kNm'],Vbeam_ULS_kN=bd['Vabs_kN'],warning=WARNING))
    case('rest_roof_1.5',1.5,1.3*1.5,'SP20 table8.3 position9b; no simultaneous snow')
    case('crowd_4.0',4.,1.2*4.,'alternative brief: table8.3 position9a; no simultaneous snow')
    case('balcony_full2',2.,1.2*2.,'alternative balcony classification; separate from roof9')
    # strip load at outer edge, not smeared over entire slab.
    case('balcony_outer_strip4',np.where(yy>D-.8,4.,0.),np.where(yy>D-.8,4.8,0.),'4kPa over outer0.8m; side-strip/local corner still needs separate 2D check')
    for S in [1.35,1.5]:
        case('snow_uniform_'+str(S),S,1.4*S,'ce=ct=mu=1')
        hp=1.2; mup=min(2*hp/S,3.)
        parapet=np.maximum(1.,mup+(1-mup)*(D-yy)/(2*hp))
        case('snow_B13_outer_parapet_'+str(S),S*parapet,1.4*S*parapet,'B13 solid guard h=1.2m alternative, not open railing; side/corner accumulation unresolved')
        # B8 profile c canopy: m2=.4; profile b narrow alternative computed too.
        # h and collection length scenarios: roof/door elevations NOT finalized.
        for h in [3.,4.5]:
            lp=10.85; m1=.4; m2=.4
            raw=1+(m1*lp+m2*D)/h; mu=min(raw,2*h/S,6.); zone=2*h
            if raw>2*h/S: zone=min((raw-1+2*m2)/(2*h/S-1+2*m2)*2*h,5*h,16.)
            mu1=1-2*m2 # no parapet, b>l2 or untruncated case; see B8e.
            profile=np.maximum(1.,mu+(mu1-mu)*yy/zone)
            case('snow_B8_S'+str(S)+'_h'+str(h),S*profile,1.4*S*profile,'B8 canopy profile c; h scenario, l1=10.85 full collection conservative; mu='+str(round(mu,5))+' b='+str(round(zone,5))+' m2=.4; envelope with uniform')
        # peak sensitivity NOT substitute normative geometry; concentrated near wall affects inner more.
        profile=1+3*np.maximum(0,1-yy/2.)
        case('snow_peak4_width2_S'+str(S),S*profile,1.4*S*profile,'sensitivity only; NOT normative upper bound')
    # All partial span patterns for new continuous terrace beam (no favourably
    # assuming all spans always loaded). End overhang belongs to adjoining span.
    if p['id']=='T':
        edges=[p['x0'],p['supports'][1],p['supports'][2],p['x0']+W]
        for bits in range(1,7):
            ranges=[(edges[j],edges[j+1]) for j in range(3) if bits & (1<<j)]
            for title,q,gamma in [('rest',1.5,1.3),('crowd',4.,1.2),('snowuniform',1.5,1.4)]:
                case('partial_'+title+'_'+str(bits),q,gamma*q,'partial span pattern '+str(ranges)+'; not combined with people/snow',ranges)
            mu=1+(.4*10.85+.4*D)/3.; mu1=.2
            q=1.5*np.maximum(1.,mu+(mu1-mu)*yy/6.)
            case('partial_B8_'+str(bits),q,1.4*q,'B8 S1.5 h3.0 partial span pattern '+str(ranges),ranges)
    # explicit extra-conservative combined test not required combination for position9.
    case('sensitivity_snow1.5_plus_people',1.5+.9*1.5,1.4*1.5+.9*1.3*1.5,'not mandated roof9 combination; classification sensitivity only')
    # Standing water is separate sensitivity, not a normative rain design.
    case('ponding100mm_sensitivity',.1*g,.1*g,'100mm water; gamma=1 scenario, unknown overflow level; not an upper bound')
    record['guard_horizontal_kN']=.5*(W+2*D); record['guard_moment_per_m_at_h1.2_kNm']=.5*1.2
    record['wind_scenario']=dict(w0_kPa=.38,k=.75,zeta=.85,nu=1,cp_net=1.2,roof_uplift_ULS_kN=1.4*.38*.75*(1+.85)*1.2*area,guard_solid_H_ULS_kN=1.4*.38*.75*(1+.85)*1.3*1.2*W,warning='scenario, not mapped aerodynamic/peak zones; no certification of anchors')
    record['B8_narrow_profile_b_m2_flat']=max(.1,.5*math.sqrt(D/21))
    parts[parts.index(p)]=record
# Interior reactions for floor dead+identical finishes+people; clear spans use reaction-axis scenarios.
qki=interior['new_Gk_kN']/Ai+1.25+1.5
qdi=1.1*interior['new_Gk_kN']/Ai+1.3*1.25+1.3*1.5
interior['field_line_reactions_SLS_kNm']=[qki*3.34/2,qki*(3.34+1.965)/2,qki*(3.34+1.965)/2,qki*3.34/2]
interior['field_line_reactions_ULS_kNm']=[qdi*3.34/2,qdi*(3.34+1.965)/2,qdi*(3.34+1.965)/2,qdi*3.34/2]
interior['note']='Homogenized field only; openings, stair beams and upper masonry NOT solved as global building model.'
ledger += [dict(part='M',item=k,Gk_kN=v,gamma_f=1.1,Gd_kN=v*1.1,warning=WARNING) for k,v in [('new_panels',Gi_pan),('new_fill220_envelope',Gi_fill),('new_downstand_beam_reserve',Gi_beam),('old_monolith_removed',-Ai*5)]]
ledger += [dict(part='BASE_UNCHANGED',item='lower_monolith200_retained_not_in_delta',Gk_kN=86.02*5,gamma_f=1.1,Gd_kN=86.02*5*1.1,warning=WARNING)]
for p in parts:
    ledger.append(dict(part=p['id'],item='old_light_roof_removed',Gk_kN=-p['old_roof_Gk_kN'],gamma_f=1.2,Gd_kN=-1.2*p['old_roof_Gk_kN'],warning=WARNING))
net=interior['delta_Gk_kN']+sum(p['delta_Gk_kN'] for p in parts)
check('dead delta ledger',abs(sum(x['Gk_kN'] for x in ledger if x['part']!='BASE_UNCHANGED')-net)<1e-7)
# ensure no writes to old files, INCLUDING original DWG.
hashes=json.loads((OUT/'structure-original-hashes.json').read_text()); bad=[s for s,h in hashes.items() if hashlib.sha256(Path(s).read_bytes()).hexdigest()!=h]
check('all original file hashes unchanged',not bad)
data=dict(warning=WARNING,catalog=catalog,roof_layers=roof_layers,interior=interior,parts=parts,cases=results,net_dead_change_kN=net,net_dead_change_t=net/g,checks=checks,unchanged_original_count=len(hashes),limitations=['Geometry does not prove strength','R250 assumed, not geology, no E derived','No finished reinforcement','No CAD files in this structural stream'])
(OUT/'structure-loads.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
with (OUT/'structure-loads.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=ledger[0].keys()); w.writeheader(); w.writerows(ledger)
with (OUT/'structure-reactions.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
with (OUT/'structure-columns.csv').open('w') as f:
    flattened=[dict(case=r['case'],**c,warning=WARNING) for r in results for c in r['columns']]
    w=csv.DictWriter(f,fieldnames=flattened[0].keys()); w.writeheader(); w.writerows(flattened)
print(json.dumps(dict(warning=WARNING,checks=len(checks),originals_unchanged=len(hashes),interior=interior,parts=[{k:p[k] for k in ['id','area_m2','Gk_kN','old_roof_Gk_kN','delta_Gk_kN']} for p in parts],net_change_t=net/g,case_count=len(results),max_columns={p['id']:max(c['roof_ULS_kN'] for r in results if r['part']==p['id'] for c in r['columns']) for p in parts}),ensure_ascii=False,indent=2))
