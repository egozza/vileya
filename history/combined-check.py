#!/usr/bin/env python3
"""Conditional Vileya audit. Requires numpy (existing cad-venv). No old writes.
Units m,kN,kPa; section checks delegated to read-only imported old functions.
Grillage: w, dw/dx,dw/dy; EB bending + St Venant torsion; compression-only
quadrature springs over EXACT union of strip rectangles. Not site-calibrated FEM.
"""
from pathlib import Path
import json, math, hashlib, importlib.util, os
import numpy as np
B=Path(__file__).resolve().parent

def loadmod(name,file):
 s=importlib.util.spec_from_file_location(name,B/file); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
old=loadmod('foundation','foundation-krasnoyarsk-check.py')
sl=loadmod('slab','slab-ground-check.py')
OLD=json.loads((B/'foundation-krasnoyarsk-results.json').read_text())
LC=next(x for x in OLD['loads'] if x['scenario']=='central')
G=old.G
# These are scenario values, not inferred from M300 / R250.
EB=30e6; NU=.2; I=.3*.6**3/12
# St Venant approximation rectangle (a>=b).
a,b=.6,.3; J=a*b**3*(1/3-.21*b/a*(1-b**4/(12*a**4)))
NAMES=['Etop','I1','I2','Ebottom','Eleft','Eright']
LLED=np.array([9.2,8.6,8.6,9.2,8.75,8.75])
FRAC=np.array([1.875,2.8,2.8,1.875,0,0])/9.35
EXT=np.array([9.2,0,0,9.2,8.75,8.75]); EXT/=sum(EXT)
IW=np.array([0,.5,.5,0,0,0])
LEN=LLED/sum(LLED)
ECS=np.array([-.05,.025,-.025,.05,-.05,.05])
# Perp offset is global y for horizontal lines and global x for vertical ones.


def ledger(limit='SLS',leading='people',roof='external',direct=0.):
 c={v['name']:(v['characteristic_kN'] if limit=='SLS' else v['design_kN']) for v in LC['components']}
 # N, transverse first moment, part transferred across first-storey doorways.
 n=np.zeros(6); m=np.zeros(6); move=np.zeros(6); move_m=np.zeros(6); own=np.zeros(6); own_m=np.zeros(6); entries=[]
 def add(label,value,weights,ecc=False,transfer=0.):
  nonlocal n,m,move,move_m,own,own_m
  force=value*np.array(weights); n+=force
  if ecc: m+=force*ECS*float(ecc)
  move+=transfer*force
  move_m+=transfer*force*ECS*float(ecc)
  if label=='Внутренняя несущая кладка250':
   own+=(1-transfer)*force; own_m+=(1-transfer)*force*ECS
  entries.append({'name':label,'kN':float(value),'line_kN':force.tolist(),'eccentric_on_wall_axis':ecc,'transfer_fraction':transfer})
 for name,value in c.items():
  if name=='Лента основная': add(name,value,LEN)
  elif name=='Плита над лентой200': add(name,value-direct,FRAC)
  elif name=='Наружная кладка с проёмами': add(name,value,EXT,True,2.55/5.55)
  elif name=='Внутренняя несущая кладка250': add(name,value,IW,True,2.55/5.55)
  elif name=='Верхний пояс h200 сценарий': add(name,value,LEN,True,1.)
  elif name.startswith('Чердак') or name.startswith('Крыша'):
   add(name,value,EXT if roof=='external' else FRAC,True,1.)
  else:
   tr=1. if name.startswith('Межэтажная') else .5
   add(name,value,FRAC,1. if name.startswith('Межэтажная') else .5,tr)
 q=LC['Qres_kN']; snow=LC['snow_kN']; att=LC['Qattic_kN']
 fq=1 if leading=='people' else .9; fs=1 if leading=='snow' else .9
 if leading in ['long05','long10']: fq=.35; fs=.95*(.5 if leading=='long05' else 1.)
 if limit=='ULS': fq*=1.3; fs*=1.4; att*=1.3
 add('Occupancy combination',q*fq,FRAC,.5,.5)
 add('Snow combination',snow*fs,EXT if roof=='external' else FRAC,True,1)
 add('Attic live',att,EXT if roof=='external' else FRAC,True,1)
 rows=[]
 for i in range(6):
  ql=n[i]/LLED[i]; ml=m[i]/LLED[i]; p=ql/.3; edge=6*abs(ml)/.3**2
  rows.append(dict(line=NAMES[i],N_kN=float(n[i]),q_kN_m=float(ql),m_kNm_m=float(ml),e_result_mm=float(m[i]/n[i]*1000),p_mean_kPa=float(p),p_min_kPa=float(p-edge),p_max_kPa=float(p+edge),mean_pass=bool(p<=250),edge12_pass=bool(p+edge<=300)))
 return dict(limit=limit,leading=leading,roof=roof,direct_to_fill_kN=direct,N_kN=float(sum(n)),N_general_ground_kN=float(sum(n)+direct),n=n.tolist(),m=m.tolist(),move=move.tolist(),move_m=move_m.tolist(),own=own.tolist(),own_m=own_m.tolist(),rows=rows,entries=entries)


def mesh(h=.5,factor=1.,torsion_factor=1.):
 nodes=[]; lookup={}; els=[]; lines=[]
 def node(x,y):
  key=(round(x,9),round(y,9))
  if key not in lookup: lookup[key]=len(nodes); nodes.append((x,y))
  return lookup[key]
 # Include all first-storey opening end coordinates as mesh points.
 for line in range(6):
  axis=0 if line<4 else 1; fixed=([.15,3.6,5.75,9.2][line] if axis==0 else [.15,9.05][line-4])
  start,end=.15,(9.05 if axis==0 else 9.2)
  special=([3.2,5.5] if line==1 else [3.05,4.05,4.7,5.6] if line==2 else [])
  if axis==1: special=[3.6,5.75]
  bounds=sorted(set([start,end]+special)); ts=[]
  for x,y in zip(bounds,bounds[1:]):
   ne=math.ceil((y-x)/h); ts.extend(x+(y-x)*j/ne for j in range(ne))
  ts.append(end); ids=[node(t,fixed) if axis==0 else node(fixed,t) for t in ts]
  le=[]
  for j in range(len(ids)-1):
   ll=ts[j+1]-ts[j]; dofs=[3*ids[j],3*ids[j]+1+axis,3*ids[j+1],3*ids[j+1]+1+axis]
   kb=EB*I*factor/ll**3*np.array([[12,6*ll,-12,6*ll],[6*ll,4*ll*ll,-6*ll,2*ll*ll],[-12,-6*ll,12,-6*ll],[6*ll,2*ll*ll,-6*ll,4*ll*ll]])
   tors=[3*ids[j]+2-axis,3*ids[j+1]+2-axis]
   e=dict(line=line,axis=axis,fixed=fixed,t0=ts[j],t1=ts[j+1],length=ll,ids=ids[j:j+2],dofs=dofs,tors=tors,kb=kb)
   els.append(e); le.append(len(els)-1)
  lines.append(le)
 nd=len(nodes)*3; K=np.zeros((nd,nd));
 for e in els:
  ix=np.ix_(e['dofs'],e['dofs']); K[ix]+=e['kb']
  K[np.ix_(e['tors'],e['tors'])]+=EB/(2*(1+NU))*J*factor*torsion_factor/e['length']*np.array([[1,-1],[-1,1]])
 # Exact non-overlapping area union. H top/bottom include four corner patches;
 # side strips include four T junction patches; internal H omit those patches.
 rect=[(0,0,9.2,.3,0),(.3,3.45,8.9,3.75,1),(.3,5.6,8.9,5.9,2),(0,9.05,9.2,9.35,3),(0,.3,.3,9.05,4),(8.9,.3,9.2,9.05,5)]
 gp,gw=np.polynomial.legendre.leggauss(3); springs=[]; areas=[]
 def basis(e,t,perp=0):
  ll=e['length']; s=(t-e['t0'])/ll
  H=np.array([1-3*s*s+2*s**3,ll*(s-2*s*s+s**3),3*s*s-2*s**3,ll*(-s*s+s**3)])
  v=np.zeros(nd); v[e['dofs']]=H; v[e['tors']]+=perp*np.array([1-s,s]); return v
 for x0,y0,x1,y1,line in rect:
  axis=0 if line<4 else 1; lo,hi=(x0,x1) if axis==0 else (y0,y1); plo,phi=(y0,y1) if axis==0 else (x0,x1)
  cuts=sorted(set([lo,hi]+[els[j]['t0'] for j in lines[line] if lo<els[j]['t0']<hi]+[els[lines[line][-1]]['t1']])); cuts=[t for t in cuts if lo<=t<=hi]
  for aa,bb in zip(cuts,cuts[1:]):
   mid=(aa+bb)/2; ei=min(lines[line],key=lambda j:abs(min(max(mid,els[j]['t0']),els[j]['t1'])-mid)); e=els[ei]
   for g,w in zip(gp,gw):
    t=mid+(bb-aa)/2*g
    for g2,w2 in zip(gp,gw):
     p=(plo+phi)/2+(phi-plo)/2*g2; area=(bb-aa)*(phi-plo)/4*w*w2
     springs.append(basis(e,t,p-e['fixed'])); areas.append(area)
 boundary=[]
 for x0,y0,x1,y1,line in rect:
  axis=0 if line<4 else 1; lo,hi=(x0,x1) if axis==0 else (y0,y1); plo,phi=(y0,y1) if axis==0 else (x0,x1)
  ts=sorted(set([lo,hi]+[els[j]['t0'] for j in lines[line] if lo<els[j]['t0']<hi]))
  for t in ts:
   ei=min(lines[line],key=lambda j:abs(min(max(t,els[j]['t0']),els[j]['t1'])-t)); e=els[ei]
   for p in [plo,phi]: boundary.append(basis(e,t,p-e['fixed']))
 return dict(nodes=np.array(nodes),els=els,lines=lines,K=K,S=np.array(springs),areas=np.array(areas),boundary=np.array(boundary),basis=basis,h=h,factor=factor,torsion_factor=torsion_factor)


def load_vector(model,lc,openings=True,ecc=True):
 F=np.zeros(len(model['K'])); gp,gw=np.polynomial.legendre.leggauss(3)
 # Only INTERNAL ground-floor openings reconstructed; no fictional loss of ground.
 gaps={1:[(3.2,5.5)],2:[(3.05,4.05),(4.7,5.6)]} if openings else {}
 for i,elist in enumerate(model['lines']):
  length=sum(model['els'][j]['length'] for j in elist); q=lc['n'][i]/length; mm=(lc['m'][i]/length if ecc else 0); trans=lc['move'][i]/length
  trans_m=lc['move_m'][i]/length if ecc else 0
  own=lc['own'][i]/length if i in gaps else 0; own_m=lc['own_m'][i]/length if ecc and i in gaps else 0
  solid=length-sum(b-a for a,b in gaps.get(i,[]))
  for j in elist:
   e=model['els'][j]; mid=(e['t0']+e['t1'])/2; removed=any(a<mid<b for a,b in gaps.get(i,[]))
   for g,w in zip(gp,gw):
    t=mid+e['length']/2*g; adjusted_q=q-trans*removed-own+(0 if removed else own*length/solid)
    adjusted_m=mm-trans_m*removed-own_m+(0 if removed else own_m*length/solid)
    F+=model['basis'](e,t)*adjusted_q*e['length']/2*w
    v=np.zeros(len(F)); s=(t-e['t0'])/e['length']; v[e['tors']]=[1-s,s]; F+=v*adjusted_m*e['length']/2*w
  for a,b in gaps.get(i,[]):
   for t in (a,b):
    e=model['els'][min(elist,key=lambda j:abs(min(max(t,model['els'][j]['t0']),model['els'][j]['t1'])-t))]
    F+=model['basis'](e,t)*trans*(b-a)/2
    s=(t-e['t0'])/e['length']; v=np.zeros(len(F)); v[e['tors']]=[1-s,s]; F+=v*trans_m*(b-a)/2
 return F


def contact(model,F,k=15000):
 S=model['S']; areas=model['areas']; K=model['K']; active=np.ones(len(areas),dtype=bool); seen=set()
 for it in range(80):
  key=active.tobytes()
  if key in seen: raise RuntimeError('contact cycling')
  seen.add(key); SA=S[active]; ka=k*areas[active]
  U=np.linalg.solve(K+SA.T@(ka[:,None]*SA),F); compression=S@U
  nxt=compression>1e-12
  if np.array_equal(active,nxt): break
  active=nxt
 else: raise RuntimeError('contact iterations')
 pressure=k*np.maximum(compression,0); reaction=S.T@(areas*pressure); residual=K@U+reaction-F
 moments=[]; shears=[]; torques=[]; moment_locations=[]
 for e in model['els']:
  ll=e['length']; v=U[e['dofs']]
  for s in [0,.5,1]:
   dd=np.array([(-6+12*s)/ll**2,(-4+6*s)/ll,(6-12*s)/ll**2,(-2+6*s)/ll]); moments.append(-EB*I*model['factor']*(dd@v)); moment_locations.append(dict(line=NAMES[e['line']],coordinate_along_line_m=e['t0']+s*ll))
  third=np.array([12/ll**3,6/ll**2,-12/ll**3,6/ll**2]); shears.append(-EB*I*model['factor']*(third@v))
  torques.append(EB/(2*(1+NU))*J*model['factor']*model['torsion_factor']*(U[e['tors'][1]]-U[e['tors'][0]])/ll)
 # Global force and two first moments including eccentric load couples.
 nodes=model['nodes']; rigid=[np.tile([1,0,0],len(nodes)),np.ravel(np.column_stack((nodes[:,0],np.ones(len(nodes)),np.zeros(len(nodes))))),np.ravel(np.column_stack((nodes[:,1],np.zeros(len(nodes)),np.ones(len(nodes)))))]
 balance=[float(v@(reaction-F)) for v in rigid]
 return dict(k_kN_m3=k,h_m=model['h'],EI_factor=model['factor'],GJ_extra_factor=model['torsion_factor'],nodes=len(nodes),iterations=it+1,N_kN=float(sum(F[::3])),area_m2=float(sum(areas)),p_avg_kPa=float(sum(areas*pressure)/sum(areas)),p_max_quadrature_kPa=float(max(pressure)),p_max_boundary_kPa=float(max(k*np.maximum(model['boundary']@U,0))),contact_area_fraction=float(sum(areas[active])/sum(areas)),w_max_mm=float(max(U[::3])*1000),w_min_mm=float(min(U[::3])*1000),M_max_kNm=float(max(moments)),M_min_kNm=float(min(moments)),M_positive_location=moment_locations[int(np.argmax(moments))],M_negative_location=moment_locations[int(np.argmin(moments))],V_abs_kN=float(max(abs(x) for x in shears)),T_abs_kNm=float(max(abs(x) for x in torques)),balance_force_Mx_My=balance,residual_max=float(max(abs(residual))))


def run():
 out={'scope':'Conditional parametric grillage; not real soil FEM or complete house design','R_condition_kPa':250,'old_beam_audit':{'balanced_opening_abs_max_kNm':max(max(abs(x['M_max_kNm']),abs(x['M_min_kNm'])) for x in OLD['beam_sensitivity']['balanced_opening']),'meaning':'opening perturbation only; no 3m support-loss used'},'pressure_cases':[],'grillage':[],'verification':[]}
 for roof in ['external','distributed']:
  for limit in ['SLS','ULS']:
   for lead in ['people','snow']:
    out['pressure_cases'].append(ledger(limit,lead,roof))
 out['support_route']=dict(no_support_kN=sl.BASE,only_concrete_over_clear_fill_direct_kN=5*70.09,strips_after_conditional_transfer_kN=sl.BASE-5*70.09,ground_unchanged_kN=sl.BASE)
 out['section']=[old.section(12,rb,rs,40,60,sign) for rb in [10,11.5,13,14.5] for rs in [340,350,435] for sign in [1,-1]]
 out['slab_capacity']=sl.capacity(152,340,11.5)
 out['slab_capacity_lower']=sl.capacity(152,340,10)
 out['slab_cases']=[]
 for L in [1.85,2.1,2.15,3.15,3.45,3.525]:
  q=9.075; cap=sl.capacity(152,340,10)['M_Rd_kNm_m']; wallk=.15*3*.55*G; walld=1.1*wallk
  out['slab_cases'].append(dict(L_m=L,q_ULS=q,M_kNm_m=q*L*L/8,V_kN_m=q*L/2,MRd=cap,transverse_wall_150_kN_m=walld,M_with_transverse_center_wall=q*L*L/8+walld*L/4,parallel_wall_required_distribution_width_m=walld*L*L/8/(cap-q*L*L/8),cracked_SLS=sl.cracked(L,7.75)))
 out['slab_support_cases']=[sl.beam(3.15,7.75,k,.2,gap,n=60,initial_pressure=p0) for k in [1000,5000,20000] for gap in [0,3] for p0 in [0,5]]
 out['anchorage']=[dict(Rs=rs,Rbt=rbt,l0_mm=rs*12/(4*2.5*rbt),minimum_mm=max(15*12,200,.3*rs*12/(4*2.5*rbt))) for rs in [340,350,435] for rbt in [.7,.9,1.05]]
 # Bounded size and independent benchmarks.
 model=mesh(.5)
 assert abs(sum(model['areas'])-15.93)<1e-10
 out['verification'].append('Exact ground spring union area=15.93m2')
 for r in [np.tile([1,0,0],len(model['nodes'])),np.ravel(np.column_stack((model['nodes'][:,0],np.ones(len(model['nodes'])),np.zeros(len(model['nodes']))))),np.ravel(np.column_stack((model['nodes'][:,1],np.zeros(len(model['nodes'])),np.ones(len(model['nodes'])))))]:
  assert max(abs(model['K']@r))<1e-6
 out['verification'].append('Grillage stiffness annihilates all three rigid vertical modes')
 # Uniform pressure patch: exact uniform displacement, zero bending/torsion.
 F=model['S'].T@(model['areas']*100); z=contact(model,F,15000)
 assert abs(z['w_max_mm']-100/15000*1000)<1e-6 and max(abs(z['M_min_kNm']),abs(z['M_max_kNm']))<1e-6
 out['uniform_patch_test']=z; out['verification'].append('Independent uniform pressure patch: w=p/k, M=T=0')
 # Compression-only recovery under prescribed rigid tilt, with an actually open half.
 U=np.ravel(np.column_stack((.001*(model['nodes'][:,0]-4.6),np.full(len(model['nodes']),.001),np.zeros(len(model['nodes'])))))
 pressure=15000*np.maximum(model['S']@U,0); F=model['K']@U+model['S'].T@(model['areas']*pressure); z=contact(model,F)
 assert .45<z['contact_area_fraction']<.55 and abs(z['w_max_mm']-max(U[::3])*1000)<1e-5
 out['open_contact_test']=z; out['verification'].append('Manufactured half-contact tilted patch recovered, no tensile springs')
 for h in [.5,.25]:
  for factor in [1.,.2]:
   mo=mesh(h,factor)
   for k in [5000,15000,50000]:
    for limit in ['SLS','ULS']:
     lc=ledger(limit,'people','external'); F=load_vector(mo,lc); r=contact(mo,F,k); r.update(limit=limit,roof='external',openings='internal 2300/1000/900 only'); out['grillage'].append(r)
     assert max(abs(x) for x in r['balance_force_Mx_My'])<1e-5 and r['residual_max']<1e-5
 out['verification'].append('Every house scenario: global force and two moments + full DOF residual')
 out['additional_cases']=[]
 for factor in [1.,.2]:
  mo=mesh(.25,factor)
  for roof,limit,lead in [('distributed','ULS','people'),('external','ULS','snow'),('external','SLS','long05'),('external','SLS','long10')]:
   for k in [5000,15000,50000]:
    z=contact(mo,load_vector(mo,ledger(limit,lead,roof)),k); z.update(limit=limit,leading=lead,roof=roof); out['additional_cases'].append(z)
 # Third mesh at a representative stiff-support case; GJ independent sensitivity.
 for factor in [1.,.2]:
  mo=mesh(.125,factor); z=contact(mo,load_vector(mo,ledger('ULS','people','external')),50000); z.update(limit='ULS',leading='people',roof='external'); out['additional_cases'].append(z)
  mo=mesh(.25,factor,.1)
  for k in [5000,50000]:
   z=contact(mo,load_vector(mo,ledger('ULS','people','external')),k); z.update(limit='ULS',leading='people',roof='external'); out['additional_cases'].append(z)
 out['convergence']=[]
 for fac in [1,.2]:
  for k in [5000,15000,50000]:
   a,b=[next(x for x in out['grillage'] if x['h_m']==h and x['EI_factor']==fac and x['k_kN_m3']==k and x['limit']=='ULS') for h in [.5,.25]]
   out['convergence'].append(dict(factor=fac,k=k,M_abs_change_kNm=abs(max(abs(a['M_min_kNm']),abs(a['M_max_kNm']))-max(abs(b['M_min_kNm']),abs(b['M_max_kNm']))),pmax_change_kPa=abs(a['p_max_quadrature_kPa']-b['p_max_quadrature_kPa']),w_change_mm=abs(a['w_max_mm']-b['w_max_mm'])))
 # Independent simply supported analytical beam benchmark on old 1D implementation.
 z=sl.beam(3.15,7.75,0,n=80)
 assert abs(z['M_max_kNm_m']-7.75*3.15**2/8)<.01
 assert abs(z['w_max_mm']-5*7.75*3.15**4/(384*20000)*1000)<1e-6
 out['verification'].append('Independent free simply supported beam analytical M and w')
 # Matched long/full SLS envelopes: intentionally conservative psi_s=1, ls=400mm.
 # These are screens, not a completed crack check if assumptions/elasticity fail.
 out['crack_screen']=[]
 for factor in [1.,.2]:
  for k in [5000,15000,50000]:
   full=next(z for z in out['grillage'] if z['h_m']==.25 and z['limit']=='SLS' and z['k_kN_m3']==k and z['EI_factor']==factor)
   lng=next(z for z in out['additional_cases'] if z['leading']=='long10' and z['k_kN_m3']==k and z['EI_factor']==factor)
   mf=max(abs(full['M_max_kNm']),abs(full['M_min_kNm'])); ml=max(abs(lng['M_max_kNm']),abs(lng['M_min_kNm']))
   # Max both signs for different row cover distances, rather than adding both rows.
   sf=max(max(old.sls(12,mf,aa,bb)['steel_stress_MPa']) for aa,bb in [(40,60),(60,40)])
   ss=max(max(old.sls(12,ml,aa,bb)['steel_stress_MPa']) for aa,bb in [(40,60),(60,40)])
   out['crack_screen'].append(dict(EI_factor=factor,k=k,M_full=mf,M_long=ml,sigma_full=sf,sigma_long=ss,elastic_admissible=sf<=340,a_long_mm=1.4*.5*ss/200000*400,a_short_combined_mm=.5*(sf+.4*ss)/200000*400,warning='psi=1 and max ls; if limit exceeded this sufficient screen is inconclusive, not proof of crack failure'))
 out['slab_crack_screen']=[]
 for L in [1.85,3.15,3.45,3.525]:
  As=math.pi*12**2/4*4; z=.8*152
  sf=7.75*L*L/8*1e6/(As*z); ss=6.775*L*L/8*1e6/(As*z)
  out['slab_crack_screen'].append(dict(L=L,sigma_full=sf,sigma_long=ss,a_long_mm=1.4*.5*ss/200000*400,a_short_combined_mm=.5*(sf+.4*ss)/200000*400,warning='no walls; z=.8h0, psi=1, ls=400; flexural cracks only'))
 out['thermobreak_geometry']=dict(insert_volume_m3=.19*.44*.16,concrete_weight_removed_per_insert_kN=.19*.44*.16*25,remaining_combined_skins_mm=200-160,repeat_scenario_pitch_mm=750,net_concrete_section_per_m_m2=(.31*.2+.44*.04)/.75,warning='geometric section only; no solid200 capacity credited across inserts')
 assert all(max(abs(v) for v in z['balance_force_Mx_My'])<1e-5 and z['residual_max']<1e-5 for z in out['additional_cases'])
 assert all(abs(z['N_kN']-ledger(z['limit'],z.get('leading','people'),z['roof'])['N_kN'])<1e-7 for z in out['additional_cases'])
 out['verification'].append('Every additional roof/long-term/GJ/third-mesh case: force ledger and full equilibrium')
 # Read-only audit of all pre-existing project files.
 original=json.loads((B/'combined-original-hashes.json').read_text())
 assert all(hashlib.sha256((B/p).read_bytes()).hexdigest()==v for p,v in original.items())
 out['verification'].append('All snapshotted original files SHA256 unchanged')
 (B/'combined-check-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:out[k] for k in ['old_beam_audit','support_route','grillage','convergence','verification']},ensure_ascii=False,indent=2))
if __name__=='__main__': run()
