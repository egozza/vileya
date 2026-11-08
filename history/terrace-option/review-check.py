"""ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА. Геометрия/статический спрос, не проверка прочности."""
from pathlib import Path
import json, hashlib, itertools, math
import numpy as np
import ezdxf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
P=Path('/Users/user/personal/house-vileya'); O=P/'terrace-option'
OX=-3911.62735669265; OY=5434.6799274295
W='ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА'
checks=[]
def check(s,v):
    assert v,s
    checks.append(s)
def hsh(p):return hashlib.sha256(p.read_bytes()).hexdigest()
src=[p for p in P.rglob('*') if p.is_file() and O not in p.parents and '__pycache__' not in str(p)]
before={str(p):hsh(p) for p in src}
d=ezdxf.readfile(P/'extracted/21-Вид-1.dxf')
lines=[[round(e.dxf.start.x-OX,3),round(OY-e.dxf.start.y,3),round(e.dxf.end.x-OX,3),round(OY-e.dxf.end.y,3)] for e in d.modelspace().query('LINE') if e.dxf.layer=='A-WALL']
def edge(a,b):return any((np.linalg.norm(np.array(z[:2])-a)<.02 and np.linalg.norm(np.array(z[2:])-b)<.02) or (np.linalg.norm(np.array(z[:2])-b)<.02 and np.linalg.norm(np.array(z[2:])-a)<.02) for z in lines)
cols=[]
for region,xs,y in [('terrace',[1025,3425,5775,8175],-2975),('porch',[2575,4600,6625],10575)]:
    for i,x in enumerate(xs):
        pts=[(x-125,y-125),(x+125,y-125),(x+125,y+125),(x-125,y+125)]
        check('four original edges '+region+str(i),all(edge(a,b) for a,b in zip(pts,pts[1:]+pts[:1])))
        cols.append(dict(id=f'{region}-original-{i+1}',region=region,center_mm=[x,y],size_mm=[250,250],status='СТОЛБ ПО ПРОЕКТУ 21; материал/армирование/пригодность к новой нагрузке НЕ установлены',layer='REVIEW_ORIGINAL_COLUMNS'))
newcols=[dict(id=f'new-{reg}-{i+1}',region=reg,center_mm=[x,y],size_mm=[250,250],status='ПРЕДЛАГАЕТСЯ; габарит-маркер, не назначение сечения; новое основание НЕ существует по умолчанию',layer='ПРЕДЛАГАЕТСЯ') for reg,xs,y in [('terrace',[1025,8175],-275),('porch',[2575,6625],9625)] for i,x in enumerate(xs)]
old=json.loads((P/'hollow-layout-results.json').read_text())
panels=[]
for name,x0,y0,x1,y1,typ in old['upper_plates']:
    panels.append(dict(id=name,region='interfloor',rect_mm=[x0,y0,x1,y1],span_axis='y',catalogue_family='ПК35' if typ=='ПК35' else 'ПК21',thickness_mm=220,source='previous candidate rechecked for intersections; not approved'))
for i in range(6):
    x=1005+1200*i
    panels.append(dict(id=f'T-{i+1}',region='terrace',rect_mm=[x,-3030,x+1190,-150],span_axis='y',catalogue_family='ПК29',thickness_mm=220,source='Галактика: 2880×1190×220; нагрузочная марка НЕ выбрана'))
panels.append(dict(id='K-1',region='porch',rect_mm=[2520,9500,6700,10690],span_axis='x',catalogue_family='ПК42',thickness_mm=220,source='Галактика: 4180×1190×220; нагрузочная марка НЕ выбрана'))
beams=[dict(id='T-outer',rect_mm=[900,-3100,8300,-2850],support_centers_mm=[[x,-2975] for x in [1025,3425,5775,8175]],status='НОВАЯ БАЛКА; три разрезных пролёта 2400/2350/2400 в модели спроса'),dict(id='T-inner',rect_mm=[900,-400,8300,-150],support_centers_mm=[[1025,-275],[8175,-275]],status='НОВАЯ БАЛКА; пролёт7150; две НОВЫЕ колонны/основания'),dict(id='K-left',rect_mm=[2450,9500,2700,10700],support_centers_mm=[[2575,9625],[2575,10575]],status='НОВАЯ боковая балка; внутренняя колонна ПРЕДЛАГАЕТСЯ'),dict(id='K-right',rect_mm=[6500,9500,6750,10700],support_centers_mm=[[6625,9625],[6625,10575]],status='НОВАЯ боковая балка; внутренняя колонна ПРЕДЛАГАЕТСЯ')]
def overlap(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
for a,b in itertools.combinations(panels,2):check('panel disjoint '+a['id']+'/'+b['id'],overlap(a['rect_mm'],b['rect_mm'])==0)
holes=[(250,3520,460,3910),(250,5440,460,5830),(2890,5440,3100,5830),(1400,3480,2000,3770),(1400,5580,2000,5870),(6050,3750,8900,5600),(5775,4700,6050,5600)]
for p in panels:
    if p['region']=='interfloor':check('interfloor holes '+p['id'],all(overlap(p['rect_mm'],h)==0 for h in holes))
check('terrace width',6*1190+5*10==7190)
check('porch long slab bearings',4180==3800+180+200)
check('terrace slab bearings',2880==2450+180+250)
check('thermal facade gap terrace',-100-(-150)==50)
check('thermal facade gap porch',9500-9450==50)
# Exact reactions for piecewise-uniform line loading on a two-support beam.
# Overhangs are included. M extrema sampled finely after exact reaction integrals.
def beam(a,b,segments):
    total=sum(q*(r-l) for l,r,q in segments)
    rb=sum(q*(r-l)*((l+r)/2-a)/(b-a) for l,r,q in segments);ra=total-rb
    x=np.unique(np.r_[np.linspace(min([a]+[s[0] for s in segments]),max([b]+[s[1] for s in segments]),20001),a,b])
    moment=ra*np.maximum(x-a,0)+rb*np.maximum(x-b,0)
    for l,r,q in segments:moment-=q/2*(np.maximum(x-l,0)**2-np.maximum(x-r,0)**2)
    check('beam equilibrium '+str(len(checks)),abs(ra+rb-total)<1e-8 and abs(moment[-1])<1e-7)
    return dict(R_left_kN=ra,R_right_kN=rb,M_positive_kNm=float(max(moment)),M_negative_kNm=float(min(moment)),load_kN=total)
G=9.80665
mass_t={'ПК29':1.05,'ПК42':1.49,'ПК35':1.24,'ПК21':.785}
# These are NOT weights of local Galaktika products. Siana catalogue cross-reference only.
gslabT=mass_t['ПК29']*G/(2.88*1.19);gslabK=mass_t['ПК42']*G/(4.18*1.19)
# Real roof system reference 275.9kg/m2 EXCLUDING slope layer; take illustrative extra 0.5kPa.
groof=275.9*G/1000+.5
scenarios={}
for s,live,fac in [('rest',1.5,1.3),('snow_city',1.35,1.4),('snow_suburb',1.50,1.4),('drift_mu4_sensitivity_NOT_bound',6.0,1.4)]:
    scenarios[s]={}
    for state in ['SLS','ULS']:
        qt=gslabT+groof+live if state=='SLS' else 1.1*gslabT+1.3*groof+fac*live
        qk=gslabK+groof+live if state=='SLS' else 1.1*gslabK+1.3*groof+fac*live
        # support resultants at centroids of actual proposed bearing patches
        outer_y=-2940; inner_y=-275; center_y=-1590
        f_inner=(center_y-outer_y)/(inner_y-outer_y); f_outer=1-f_inner
        inner_segments=[(p['rect_mm'][0]/1000,p['rect_mm'][2]/1000,qt*2.88*f_inner) for p in panels if p['region']=='terrace']
        outer_segments=[(l,r,qt*2.88*f_outer) for l,r,_ in inner_segments]
        inner=beam(1.025,8.175,inner_segments)
        # model exterior beam as three independent spans. Loads beyond end supports retained on end span.
        rcols=np.zeros(4);outer=[]
        stations=[1.025,3.425,5.775,8.175]
        for i,(a,b) in enumerate(zip(stations,stations[1:])):
            seg=[]
            lo=-math.inf if i==0 else a;hi=math.inf if i==2 else b
            for l,r,q in outer_segments:
                ll=max(l,lo);rr=min(r,hi)
                if rr>ll:seg.append((ll,rr,q))
            v=beam(a,b,seg);outer.append(v);rcols[i]+=v['R_left_kN'];rcols[i+1]+=v['R_right_kN']
        # porch panel reaction between bearing patch centroids x2610 and6600.
        frac_right=(4.610-2.610)/(6.600-2.610)
        totalK=qk*4.18*1.19
        side=[]
        for frac in [1-frac_right,frac_right]:side.append(beam(9.625,10.575,[(9.5,10.69,totalK*frac/1.19)]))
        totalT=qt*6*2.88*1.19
        check('terrace reactions global '+s+state,abs(inner['R_left_kN']+inner['R_right_kN']+sum(rcols)-totalT)<1e-7)
        check('porch reactions global '+s+state,abs(sum(z['R_left_kN']+z['R_right_kN'] for z in side)-totalK)<1e-7)
        scenarios[s][state]=dict(q_terrace_kPa=qt,q_porch_kPa=qk,terrace_inner_beam=inner,terrace_outer_spans=outer,terrace_original_column_reactions_kN=list(rcols),porch_side_beams=side,porch_original_center_column_added_reaction_kN=0,notes='Panel+roof-layer+one variable source ONLY; excludes beam/column/self-weight of parapets, edge infill, wind, point loads and foundations. Not final sizing.')
areas={r:sum((p['rect_mm'][2]-p['rect_mm'][0])*(p['rect_mm'][3]-p['rect_mm'][1])/1e6 for p in panels if p['region']==r) for r in ['interfloor','terrace','porch']}
counts={r:sum(p['region']==r for p in panels) for r in areas}
result=dict(warning=W,units='mm geometry; kN forces; kPa loads; kNm moments',coordinate_system=dict(origin='верхний левый угол основного бетонного контура',x='вправо',y='вниз',DXF_origin=[OX,OY],to_original_DXF='X=OX+x, Y=OY-y'),unchanged_lower_slab='Монолит200 над ПГС400+ЭППС100; не заменяется',porch_assumption='Наружное существующее крыльцо, НЕ отапливаемая прихожая; новых выходов второго этажа в оригинале нет',panels=panels,original_project_columns=cols,proposed_columns=newcols,external_beams=beams,bearings_mm={'interfloor_outer_inner':[170,110],'interfloor_short':[115,115],'terrace_outer_inner':[180,250],'porch_left_right':[180,200]},bearing_status='ГЕОМЕТРИЯ, НЕ разрешённые заводом длины. Максимум250 также требует согласования/проверки защемления; изменить узел если не разрешён.',counts=counts,areas_m2=areas,catalogue_reference_mass_t=mass_t,mass_status='Сиана, НЕ паспорта местного производителя; массы Галактики НЕ подтверждены',load_inputs=dict(panel_T_kPa=gslabT,panel_K_kPa=gslabK,roof_system_reference_kg_m2=275.9,extra_slope_kPa=.5,roof_total_scenario_kPa=groof,reference='https://nav.tn.ru/systems/ploskaya-krysha/tn-krovlya-standart-trotuar/',variable_source_rule='rest and snow NOT simultaneous: СП20 таб8.3 прим2 поз9; mu4 is sensitivity not normative drift calculation'),reaction_scenarios=scenarios,restrictions=['Ни одна плита не пересекает наружную стену','Плиты опираются торцами по ширине на балки, не отдельными точками','Терраса: новая внутренняя балка7150мм — существенный новый элемент; не доказана её прочность/прогиб','250×250 на чертеже — столбы, не доказанные железобетонные колонны','Новые основания четырёх предлагаемых опор отсутствуют в исходнике; не опирать их просто на плиту пола','Не использовать середину крыльца как третью/боковую опору одной ПК42 без отдельного типа/расчёта','Кромки, швы, парапеты, анкеры, шахты и балки внутри дома требуют расчёта','Не заказывать по этим координатам'],geometry_checks=checks)
(O/'review-alternative.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
# Interior support beam zones are mandatory, not existing solid masonry.
internal_beam_zones=[[3050,3500,5500,3750],[3050,5600,4200,5850],[4700,5600,5900,5850]]
result['interior_required_beam_zones_mm']=internal_beam_zones
result['interior_required_beam_zones_status']='ПРЕДЛАГАЕТСЯ: балки над проходами и обрамление лестницы; изготовительные длины и сечения не назначены'
(O/'review-alternative.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
# Editable DXF, separate review-only layers; no native-DWG claim.
cad=ezdxf.new('R2013');cad.units=4
for name,col in [('REVIEW_PANELS',4),('REVIEW_ORIGINAL_COLUMNS',7),('ПРЕДЛАГАЕТСЯ',6),('REVIEW_BEAMS_PROPOSED',1),('REVIEW_SOURCE_WALLS',8),('REVIEW_NOTES',2)]:cad.layers.new(name,dxfattribs={'color':col})
m=cad.modelspace()
def rect(r,layer):
    x0,y0,x1,y1=r;m.add_lwpolyline([(x0,-y0),(x1,-y0),(x1,-y1),(x0,-y1)],close=True,dxfattribs={'layer':layer})
for e in d.modelspace().query('LINE'):
    if e.dxf.layer=='A-WALL':m.add_line((e.dxf.start.x-OX,e.dxf.start.y-OY),(e.dxf.end.x-OX,e.dxf.end.y-OY),dxfattribs={'layer':'REVIEW_SOURCE_WALLS'})
for p in panels:
    rect(p['rect_mm'],'REVIEW_PANELS');x0,y0,x1,y1=p['rect_mm'];m.add_text(p['id']+' '+p['catalogue_family'],dxfattribs={'height':100,'insert':(x0+30,-(y0+y1)/2),'layer':'REVIEW_NOTES'})
for c in cols+newcols:
    x,y=c['center_mm'];rect([x-125,y-125,x+125,y+125],c['layer'])
for b in beams:rect(b['rect_mm'],'REVIEW_BEAMS_PROPOSED')
for r in internal_beam_zones:rect(r,'REVIEW_BEAMS_PROPOSED')
for p in panels:
    x0,y0,x1,y1=p['rect_mm'];cx=(x0+x1)/2;cy=(y0+y1)/2
    a,b=((cx,-y0-250),(cx,-y1+250)) if p['span_axis']=='y' else ((x0+300,-cy),(x1-300,-cy))
    m.add_line(a,b,dxfattribs={'layer':'REVIEW_PANELS'})
    m.add_circle(a,35,dxfattribs={'layer':'REVIEW_PANELS'});m.add_circle(b,35,dxfattribs={'layer':'REVIEW_PANELS'})
for y,s in [(4100,W),(4500,'РАСКЛАДКА-АЛЬТЕРНАТИВА. Размеры мм; прочность не проверена'),(4900,'Колонны: 4 терраса + 3 крыльцо ПО ПРОЕКТУ. Фактическая пригодность не установлена'),(5300,'ПРЕДЛАГАЕТСЯ: 4 новых опоры и их основания; не существующие'),(5700,'Нижняя плита МОНОЛИТ200 + ПГС400 + ЭППС100 без замены'),(6100,'Крыльцо: 1 ПК42 поперёк на двух боковых балках. Не опирать бок на средний столб')]:m.add_text(s,dxfattribs={'height':180,'insert':(0,y),'layer':'REVIEW_NOTES'})
cad.saveas(O/'review-alternative.dxf')
reread=ezdxf.readfile(O/'review-alternative.dxf');audit=reread.audit();check('DXF audit no errors',not audit.errors)
# Printable overview.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8})
fig,ax=plt.subplots(figsize=(11.7,16.5));fig.suptitle(W,fontsize=17,color='firebrick',y=.975)
ax.add_patch(Rectangle((0,0),9200,9350,facecolor='#fff0d4',edgecolor='none'))
for e in d.modelspace().query('LINE'):
    if e.dxf.layer=='A-WALL':ax.plot([e.dxf.start.x-OX,e.dxf.end.x-OX],[OY-e.dxf.start.y,OY-e.dxf.end.y],color='#888',lw=.6)
for p in panels:
    x0,y0,x1,y1=p['rect_mm'];ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,facecolor='#c6e9f1',edgecolor='#267489',lw=1));ax.text((x0+x1)/2,(y0+y1)/2,p['id']+'\n'+p['catalogue_family'],ha='center',va='center',fontsize=7)
for b in beams:
    x0,y0,x1,y1=b['rect_mm'];ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='#c43e30',lw=2))
for r in internal_beam_zones:
    x0,y0,x1,y1=r;ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='firebrick',lw=2))
for c in cols+newcols:
    x,y=c['center_mm'];new=c in newcols;ax.add_patch(Rectangle((x-125,y-125),250,250,facecolor='#de79d0' if new else '#343434',edgecolor='black'));ax.annotate('НОВАЯ' if new else c['id'].split('-')[-1],(x,y),xytext=(0,-18 if y<0 else 18),textcoords='offset points',ha='center',fontsize=7,color='#9b1181' if new else 'black')
ax.add_patch(Polygon([(6050,3750),(8900,3750),(8900,5600),(5775,5600),(5775,4700),(6050,4700)],facecolor='white',edgecolor='firebrick'))
ax.text(4600,-3450,'ТЕРРАСА: 6 ПК29; отдельная холодная конструкция; внутренняя балка L=7150',ha='center',fontsize=9)
ax.text(4600,11150,'КРЫЛЬЦО: 1 ПК42 вдоль фасада; 2 боковые балки; середина не опора плиты',ha='center',fontsize=8)
ax.set_xlim(-600,9800);ax.set_ylim(11600,-3800);ax.set_aspect('equal');ax.axis('off')
fig.text(.08,.065,'Чёрные квадраты — 4+3 столба по исходному21, НЕ подтверждённые железобетонные колонны.\nПурпур — ПРЕДЛАГАЕТСЯ: четыре новых опоры с новыми основаниями. Красный — новые балки.\nСиний — целые панели. Междуэтажные10 панелей — сохранённый смешанный кандидат прежнего эскиза.\n50мм до фасада — условный геометрический шов, не рассчитанная теплоизоляция.\nОпоры/сечения/парапеты/гидроизоляция/выходы не спроектированы. Не для заказа и монтажа.',fontsize=9,linespacing=1.6)
fig.savefig(O/'review-alternative.pdf');fig.savefig(O/'review-alternative.png',dpi=130)
check('old inputs unchanged',all(hsh(Path(p))==h for p,h in before.items()))
(O/'review-verification.json').write_text(json.dumps(dict(warning=W,checks=checks,passed=len(checks),old_files_unchanged=len(before),dxf_version=reread.dxfversion,counts=counts,areas_m2=areas),ensure_ascii=False,indent=2))
print(json.dumps(dict(checks=len(checks),counts=counts,areas=areas,rest_ULS=scenarios['rest']['ULS'],drift_ULS=scenarios['drift_mu4_sensitivity_NOT_bound']['ULS']),ensure_ascii=False,indent=2))
