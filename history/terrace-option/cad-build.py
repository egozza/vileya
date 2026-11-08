"""ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА. Самостоятельный редактируемый эскиз, мм.
Запуск cad-venv/bin/python cad-build.py; исходники только читаются.
"""
from pathlib import Path
import json, math, hashlib, collections
import ezdxf
from ezdxf.addons.drawing import RenderContext, Frontend, layout, config
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
import pymupdf
P=Path('/Users/user/personal/house-vileya'); O=P/'terrace-option'
OX=-3911.62735669265; OY=5434.679927429498
S=json.loads((O/'cad-source-geometry.json').read_text())
D=ezdxf.new('R2010'); D.units=4; D.header['$MEASUREMENT']=1
D.styles.new('RU',dxfattribs={'font':'DejaVuSans.ttf'})
LAYERS={'EXIST_WALL':(8,'#525866'),'EXIST_COLUMNS':(7,'#303846'),'EXIST_FOUNDATION':(8,'#929292'),'PROPOSED_COLUMNS':(1,'#c83228'),'PROPOSED_FOUNDATION':(6,'#b953a6'),'PANELS_INSIDE':(4,'#1d7795'),'PANELS_OUTSIDE':(3,'#176648'),'SUPPORT_BEAMS':(1,'#bd3725'),'SUPPORT_BELT':(30,'#a37726'),'INFILL':(30,'#d5a55f'),'OPENINGS':(6,'#9b258b'),'PROPOSED_DOORS':(6,'#9b258b'),'DIMENSIONS':(7,'#273648'),'NOTES':(7,'#182c3c'),'SECTIONS':(7,'#234351'),'AXES':(8,'#959ba1'),'SOURCE_L2':(6,'#a95690')}
for name,(aci,col) in LAYERS.items():D.layers.new(name,dxfattribs={'color':aci,'true_color':int(col[1:],16)})
M=D.modelspace()
def pt(x,y):return (OX+x,OY-y)
def line(a,b,layer='NOTES',lw=18):return M.add_line(pt(*a),pt(*b),dxfattribs={'layer':layer,'lineweight':lw})
def poly(points,layer,closed=True):return M.add_lwpolyline([pt(*v) for v in points],close=closed,dxfattribs={'layer':layer})
def rect(r,layer):
 x,y,X,Y=r;return poly([(x,y),(X,y),(X,Y),(x,Y)],layer)
def text(s,x,y,h=150,layer='NOTES',width=0):
 return M.add_mtext(s.replace('\n','\\P'),dxfattribs={'insert':pt(x,y),'char_height':h,'style':'RU','width':width,'layer':layer})
def dim_h(x0,x1,y,label=None):
 e=M.add_linear_dim(base=pt(0,y),p1=pt(x0,y+150),p2=pt(x1,y+150),angle=0,dimstyle='EZDXF',override={'dimtxt':135,'dimasz':90,'dimexo':35,'dimexe':55,'dimtad':1,'dimclrd':7,'dimclre':7,'dimclrt':7},dxfattribs={'layer':'DIMENSIONS'},text=label or '<>');e.render()
def dim_v(y0,y1,x,label=None):
 e=M.add_linear_dim(base=pt(x,0),p1=pt(x-150,y1),p2=pt(x-150,y0),angle=90,dimstyle='EZDXF',override={'dimtxt':135,'dimasz':90,'dimexo':35,'dimexe':55,'dimtad':1},dxfattribs={'layer':'DIMENSIONS'},text=label or '<>');e.render()
def arrow(x,y,axis,L):
 if axis=='Y':a=(x,y-L/2);b=(x,y+L/2);vs=[((x-65,a[1]+110),a),((x+65,a[1]+110),a),((x-65,b[1]-110),b),((x+65,b[1]-110),b)]
 else:a=(x-L/2,y);b=(x+L/2,y);vs=[((a[0]+110,y-65),a),((a[0]+110,y+65),a),((b[0]-110,y-65),b),((b[0]-110,y+65),b)]
 line(a,b,'PANELS_OUTSIDE' if y<0 or y>9350 else 'PANELS_INSIDE')
 for q,r in vs:line(q,r,'PANELS_OUTSIDE' if y<0 or y>9350 else 'PANELS_INSIDE')
def area(r):return (r[2]-r[0])*(r[3]-r[1])
def overlap(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def inside(r,b):return b[0]<=r[0]<r[2]<=b[2] and b[1]<=r[1]<r[3]<=b[3]
checks=[]
def check(n,v):
 if not v:raise AssertionError(n)
 checks.append(n)
# Exact independent source witnesses, not foundation-derived walls.
def witness(sheet,layer,a,b):
 return next((r for r in S[sheet] if r['type']=='LINE' and r['layer']==layer and all(abs(r['points'][i][j]-v)<1 for i,p in enumerate([a,b]) for j,v in enumerate(p))),None)
for sheet,layer,a,b in [('21','A-WALL',(300,3750),(3050,3750)),('21','A-WALL',(8900,3500),(5500,3500)),('21','A-WALL',(5900,5850),(8900,5850)),('21','A-WALL',(3300,-2850),(3550,-2850)),('21','A-WALL',(2450,10700),(2700,10700))]:
 check('source '+sheet+str(a),witness(sheet,layer,a,b) is not None)
# Source plan wall edges preserve door/window gaps. Do not fill the source walls across openings.
for r in S['21']:
 if r['type']=='LINE' and r['layer']=='A-WALL':
  a,b=r['points']
  if all(-150<=x<=9350 and -3150<=y<=10750 for x,y in [a,b]):line(a,b,'EXIST_WALL',30)
# External foundations from sheet17: nominal concrete, not preparation outline.
foundations=[(0,0,9200,300),(0,9050,9200,9350),(0,300,300,9050),(8900,300,9200,9050),(300,3450,8900,3750),(300,5600,8900,5900),(1000,-3000,1300,0),(7900,-3000,8200,0),(1300,-3000,7900,-2700),(2550,9350,2850,10600),(6350,9350,6650,10600),(2850,10300,6350,10600)]
for r in foundations:rect(r,'EXIST_FOUNDATION')
# Original square250 supports: duplicates HATCH removed by bounds; material not inferred.
columns=[]; seen=set()
for r in S['21']:
 if r['type']=='HATCH' and r['layer']=='A-WALL':
  for p in r.get('paths',[]):
   if not p:continue
   rr=[min(v[0] for v in p),min(v[1] for v in p),max(v[0] for v in p),max(v[1] for v in p)]
   if abs(rr[2]-rr[0]-250)<1 and abs(rr[3]-rr[1]-250)<1 and (rr[3]<0 or rr[1]>9450) and tuple(rr) not in seen:
    seen.add(tuple(rr));columns.append({'id':('T' if rr[3]<0 else 'K')+'-O'+str(1+sum(1 for c in columns if c['zone']==('terrace' if rr[3]<0 else 'porch'))),'point':[(rr[0]+rr[2])/2,(rr[1]+rr[3])/2],'rect':rr,'status':'original','zone':'terrace' if rr[3]<0 else 'porch','source':'21-Вид-1.dxf HATCH '+r['handle'],'material':'unknown','capacity':'unknown','foundation_status':'project strip nearby; eccentricity and actual execution unknown'})
# Middle porch square is represented by four LINEs, not HATCH.
rr=[4475.0,10450.0,4725.0,10700.0]
for a,b in [((4725,10700),(4475,10700)),((4475,10450),(4725,10450)),((4725,10450),(4725,10700)),((4475,10450),(4475,10700))]:
 check('middle porch source edge '+str(a),witness('21','A-WALL',a,b) is not None)
columns.append({'id':'K-O2','point':[4600,10575],'rect':rr,'status':'original','zone':'porch','source':'21-Вид-1.dxf LINE 379/37A/37B/37C','material':'unknown','capacity':'unknown','foundation_status':'strip outer face10600 vs column10700: eccentric, not checked'})
columns.sort(key=lambda c:(c['zone'],c['point'][0]))
for z,prefix in [('terrace','T'),('porch','K')]:
 for i,c in enumerate([c for c in columns if c['zone']==z],1):c['id']=f'{prefix}-O{i}'
check('4 original terrace columns',sum(c['zone']=='terrace' for c in columns)==4)
check('3 original porch columns',sum(c['zone']=='porch' for c in columns)==3)
for c in columns:
 rect(c['rect'],'EXIST_COLUMNS');x,y=c['point'];text(c['id'],x-220,y+170,125)
 # Proposed replacement on SAME existing axis, not an extra existing column.
 M.add_circle(pt(x,y),195,dxfattribs={'layer':'PROPOSED_COLUMNS'})
 c['replacement_proposed']=True;c['replacement_note']='if original cannot qualify: new designed column at same axis, NOT approved strengthening'
# Independent cold-side supports; proposed foundations shown SYMBOLIC circles, no assigned footing dimensions.
newpts=[('T-N'+str(i+1),x,-225,'terrace') for i,x in enumerate([1025,3425,5775,8175])]+[('K-N1',2575,9575,'porch'),('K-N2',6625,9575,'porch')]
for name,x,y,z in newpts:
 columns.append({'id':name,'point':[x,y],'status':'proposed','zone':z,'rect':None,'section':'not assigned','foundation_status':'NEW FOUNDATION REQUIRED; location/interference with house strip unresolved'})
 M.add_circle(pt(x,y),155,dxfattribs={'layer':'PROPOSED_COLUMNS'});line((x-110,y-110),(x+110,y+110),'PROPOSED_COLUMNS');line((x-110,y+110),(x+110,y-110),'PROPOSED_COLUMNS')
 M.add_circle(pt(x,y),320,dxfattribs={'layer':'PROPOSED_FOUNDATION'});text(name,x-220,y-430,120,'PROPOSED_COLUMNS')
beams=[{'id':'T-BO','rect':[900,-3100,8300,-2850],'axis':'X','supports':['T-O1','T-O2','T-O3','T-O4'],'status':'proposed'}, {'id':'T-BI','rect':[900,-350,8300,-125],'axis':'X','supports':['T-N1','T-N2','T-N3','T-N4'],'status':'proposed'}, {'id':'K-BL','rect':[2450,9450,2700,10700],'axis':'Y','supports':['K-N1','K-O1'],'status':'proposed'}, {'id':'K-BR','rect':[6500,9450,6750,10700],'axis':'Y','supports':['K-N2','K-O3'],'status':'proposed'}]
# Internal discontinuous wall bands need designed beams. Limits are design ZONES, not fabrication lengths.
for name,r in [('B-01',[2750,3500,5800,3750]),('B-02',[2750,5600,4500,5850]),('B-03',[4400,5600,6200,5850])]:beams.append({'id':name,'rect':r,'axis':'X','supports':['masonry piers: end bearing length/capacity unresolved'],'status':'proposed-design-zone'})
for b in beams:
 rect(b['rect'],'SUPPORT_BEAMS')
 if b['id'].startswith('T'):text(b['id'],4500,b['rect'][1]+20,125,'SUPPORT_BEAMS')
 elif b['id'].startswith('B-'):
  x,y,X,Y=b['rect'];line((x,(y+Y)/2),(X,(y+Y)/2),'SUPPORT_BEAMS',60)
  text(b['id']+' РАСЧЁТ',x+50,y-240,125,'SUPPORT_BEAMS')
# Stair frame uses true stepped opening. Beam axes only, no invented support wall.
stair=[(6050,3750),(8900,3750),(8900,5600),(5775,5600),(5775,4700),(6050,4700)]
poly(stair,'OPENINGS');poly([(6050,3750),(6050,4700),(5775,4700),(5775,5600)],'SUPPORT_BEAMS',False)
text('ЛЕСТНИЦА\n2850×1850\n+275×900\nобрамление: расчёт',6400,4100,170)
holes=[{'id':f'H{i+1}','rect':list(r),'status':'source28 envelope'} for i,r in enumerate([(250,3520,460,3910),(250,5440,460,5830),(2890,5440,3100,5830),(1400,3480,2000,3770),(1400,5580,2000,5870)])]
for h in holes:rect(h['rect'],'OPENINGS')
text('H3: КОНФЛИКТ\nс зоной B-02',2300,6150,125,'OPENINGS')
stairrects=[[6050,3750,8900,5600],[5775,4700,6050,5600]]
panels=[]
def panel(id,r,axis,typ,supports,bear,zone):
 w=r[2]-r[0] if axis=='Y' else r[3]-r[1];L=r[3]-r[1] if axis=='Y' else r[2]-r[0]
 panels.append({'id':id,'rect':r,'length':L,'width':w,'height':220,'direction':axis,'supports':supports,'bearing_mm':bear,'bearing_status':'geometric assumption, manufacturer and structural approval REQUIRED','mark':typ,'mark_status':'catalogue dimensional family ONLY; load/end details not selected','zone':zone})
for i in range(5):
 x=2205+1200*i;panel(f'I-A{i+1}',[x,130,x+1190,3610],'Y','ПК35-12',[{'line':'external north belt','face':300},{'line':'upper inner wall/ B-01','face':3500}],[170,110],'inside')
 if i!=0:panel(f'I-C{i+1}',[x,5740,x+1190,9220],'Y','ПК35-12',[{'line':'lower inner wall / B-02/B-03','face':5850},{'line':'external south belt','face':9050}],[110,170],'inside')
panel('I-B1',[3400,3635,4590,5715],'Y','ПК21-12',[{'line':'upper wall / B-01','face':3750},{'line':'lower wall / B-02','face':5600}],[115,115],'inside')
for i in range(6):
 x=1005+1200*i;panel(f'T-P{i+1}',[x,-2990,x+1190,-210],'Y','ПК28-12',['T-BO','T-BI'],[140,140],'terrace')
panel('K-P1',[2560,9505,6640,10695],'X','ПК41-12',['K-BL','K-BR'],[140,140],'porch')
for p in panels:
 r=p['rect'];l='PANELS_INSIDE' if p['zone']=='inside' else 'PANELS_OUTSIDE';rect(r,l)
 x=(r[0]+r[2])/2;y=(r[1]+r[3])/2
 if p['direction']=='Y':text(p['id']+'\n'+str(p['length'])+'×1190',r[0]+100,r[1]+500,150,l);arrow(x,y+550,'Y',900)
 else:text('K-P1  4080×1190',3650,9660,160,l);arrow(x,y+260,'X',2300)
# Editable residual cells: whole area minus full panel rectangles, stairs and preserved service envelopes.
regions={'inside':[0,0,9200,9350],'terrace':[900,-3100,8300,-125],'porch':[2450,9450,6750,10700]}
infill=[]
for z,bound in regions.items():
 exclude=[p['rect'] for p in panels if p['zone']==z]+([h['rect'] for h in holes]+stairrects if z=='inside' else [])
 xs=sorted(set([bound[0],bound[2]]+[max(bound[0],min(bound[2],r[k])) for r in exclude for k in [0,2]]));ys=sorted(set([bound[1],bound[3]]+[max(bound[1],min(bound[3],r[k])) for r in exclude for k in [1,3]]))
 for x,X in zip(xs,xs[1:]):
  for y,Y in zip(ys,ys[1:]):
   rr=[x,y,X,Y]
   if area(rr)>0 and not any(overlap(rr,r)>0 for r in exclude):
    infill.append({'zone':z,'rect':rr,'status':'designed infill/belt/joint; thickness/reinforcement NOT assigned'});rect(rr,'INFILL')
D.layers.new('ROOF_DRAIN_GUARD',dxfattribs={'color':5,'true_color':int('317ca5',16)})
poly([(950,-175),(950,-3050),(8250,-3050),(8250,-175)],'ROOF_DRAIN_GUARD',False)
poly([(2500,9500),(2500,10650),(6700,10650),(6700,9500)],'ROOF_DRAIN_GUARD',False)
for x,y in [(1100,-3040),(8100,-3040),(2600,10640),(6600,10640)]:
 M.add_circle(pt(x,y),55,dxfattribs={'layer':'ROOF_DRAIN_GUARD'})
text('Ограждение / слив: расчёт; уклон2% от стены',1550,-3450,130,'ROOF_DRAIN_GUARD')
# Uniform example unit loads below do not include guard line loads or local outlet openings.
# Source L2 central partitions are loads, not foundation supports.
for y,Y in [(300,3500),(5850,9050)]:rect([4525,y,4675,Y],'SOURCE_L2')
text('150: нагрузка\nна плиту, расчёт',4400,1300,120,'SOURCE_L2')
text('Доборы\nи шахты',600,1600,160,'INFILL');text('Монолит\nи шахты',600,4250,160,'INFILL');text('Доборы\nбез резки ПК',600,7050,160,'INFILL');text('705',8350,2200,140,'INFILL')
# New doors, not existing exits. Two bedroom accesses rather than invented access from hall.
doors=[{'id':'D-T','rect':[1600,-100,2600,300],'status':'proposed: replace part of existing north window1300..2800; access via bedroom','width':1000}, {'id':'D-K','rect':[5500,9050,6500,9450],'status':'proposed: move/enlarge south window6100..7600 into solid wall; access via bedroom','width':1000}]
for d in doors:
 rect(d['rect'],'PROPOSED_DOORS');x=(d['rect'][0]+d['rect'][2])/2;y=(d['rect'][1]+d['rect'][3])/2
 line((x,y-500),(x,y+500),'PROPOSED_DOORS');text(d['id']+' НОВЫЙ',d['rect'][0],d['rect'][1]-500,140,'PROPOSED_DOORS')
# Local dimensions and reference lines: original coordinates/orientation kept in world modelspace.
for x,n in [(150,'1*'),(9050,'2*')]:line((x,-3400),(x,11100),'AXES',9);text(n,x-100,11100,160,'AXES')
for y,n in [(150,'А*'),(3625,'Б*'),(5725,'В*'),(9200,'Г*')]:line((-600,y),(9600,y),'AXES',9);text(n,9520,y-130,150,'AXES')
for x0,x1,y,label in [(0,9200,11500,None),(900,8300,-3750,'7400 кладка / площадка'),(1000,8200,-4100,'7200 фундамент'),(2450,6750,11100,'4300 площадка; лента 4100')]:dim_h(x0,x1,y,label)
dim_v(0,9350,-850);dim_v(-3100,-100,9400,'3000');dim_v(9450,10700,7600,'1250')
for y,Y,l in [(300,3500,'3200'),(3750,5600,'1850'),(5850,9050,'3200')]:dim_v(y,Y,10000,l)
dim_h(300,2205,400,'1905');dim_h(8195,8900,400,'705')
# Drawing header and compact notes, on same modelspace; details drawn true1:1 but schematic.
text('ВИЛЕЯ — ПК МЕЖДУ ЭТАЖАМИ + ОТКРЫТЫЕ ПЛОЩАДКИ',-600,-5250,265)
text('ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА',-600,-4800,260,'SUPPORT_BEAMS')
text('План 1:1 в модели, мм. Верх = терраса, низ = крыльцо (не стороны света).',-600,12000,150)
text('ПРЕДЛАГАЕМЫЙ КОНЦЕПТ / УСЛОВИЯ',11000,-4300,235)
notes=[
'10 ПК внутри: 9×3480×1190 + 1×2080×1190.',
'Терраса: 6×2780×1190; крыльцо: 1×4080×1190.',
'Внутри/снаружи — ОТДЕЛЬНЫЕ панели, без сквозной ПК.',
'T-BO / T-BI: новые балки, резерв ширины250 / 225 —',
'только геометрический резерв. Сечения и арматура НЕ назначены.',
'К-BL/BR: две боковые балки под ТОРЦЫ единственной ПК41.',
'Чёрные квадраты: 4+3 исходные опоры250, материал неизвестен.',
'Красные кольца: их возможная замена на тех же осях; НЕ готово.',
'Красный крест в круге: 6 НОВЫХ опор у стены, ПРЕДЛАГАЕТСЯ.',
'Пурпурные окружности: новые основания условным знаком,',
'НЕ габариты подошвы, НЕ существующий фундамент.',
'Наружные панели НЕ опираются на отдельные точки.',
'140/140 снаружи; 170/110 и115/115 внутри — геометрия,',
'НЕ согласованные заводом опирания; встречные торцы:25мм.',
'Оранжевое: рассчитываемые доборы/пояса/швы, не заливка по ПК.',
'Проходы2300/1000/900: B-01/02/03 — зоны новых балок.',
'Лестница5,52м² и шахты сохранены. Резка рёбер НЕ разрешена.',
'«Прихожая» — внутри. Снаружи принято существующее крыльцо.',
'D-T/D-K — НОВЫЕ выходы через спальни; дверей в оригинале нет.',
'Нижняя плита ОСТАЁТСЯ монолит200 / ЭППС100 / ПГС400.',
'R250 — условие владельца, не геология. Прочность не установлена.',
'Оси со * — наши вспомогательные, не выдуманная маркировка DWG.',
'Абсолютные X/Y совпадают с видовыми DWG21/28; подложка не нужна.',
'T-BI от стены отделён25мм: шов/колонны/фундаменты увязать.',
'B-02 конфликтует с H3: передача у шахты НЕ РЕШЕНА.'
]
for i,s in enumerate(notes):text(s,11000,-3900+i*205,145)
# SECTION A: cold independent panel and wall. x diagram at11000, y at2000; vertical units mm.
text('А-А. У СТЕНЫ — НЕТ СКВОЗНОЙ ПЛИТЫ',11000,1450,220)
text('ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА',11000,1770,160,'SUPPORT_BEAMS')
# Coordinates in detail use horizontal t, height z. z=3200 internal finished floor.
def sec_rect(t0,z0,t1,z1,baseX,baseY,layer='SECTIONS'):rect([baseX+t0,baseY-z1,baseX+t1,baseY-z0],layer)
bx=12000;by=5600
sec_rect(0,2500,400,4100,bx,by,'EXIST_WALL')
sec_rect(230,2880,2100,3100,bx,by,'PANELS_INSIDE');sec_rect(400,3100,2100,3200,bx,by,'INFILL')
sec_rect(-1800,2630,-110,2850,bx,by,'PANELS_OUTSIDE')
# Cold panel end -110; cold beam from-250..0; only140 bearing, independent column below.
sec_rect(-250,2230,-25,2630,bx,by,'SUPPORT_BEAMS');sec_rect(-200,2100,-50,2230,bx,by,'PROPOSED_COLUMNS')
line((bx-1800,by-2990),(bx,by-3050),'SECTIONS');line((bx-1800,by-2850),(bx-1800,by-2990),'SECTIONS');line((bx,by-2850),(bx,by-3050),'SECTIONS')
text('УЛИЦА',11000,2050,150);text('ДОМ',13900,2050,150)
text('+3.200 чистый пол (гипотеза)',14500,2220,145);text('+3.100 верх ПК / +2.880 низ',14500,2470,145)
text('Кровля у двери+3.050; наружу уклон2%',11000,3650,145);text('наружная ПК: верх+2.850 / низ+2.630',11000,3890,145)
text('Пирог200→140; шаг вниз150 — ДОПУЩЕНИЕ.',11000,4160,145)
text('Утеплённый порог/фартук/слив и деформационный шов — расчёт.',11000,4400,145)
text('При h балки400: просвет над террасой+0.250 =1980мм!',11000,4650,155,'SUPPORT_BEAMS')
text('h400 нарисовано только для КОЛЛИЗИИ, сечение НЕ назначено.',11000,4900,145)
text('Нужна увязка высоты балки, дверей, потолка и лестницы.',11000,5150,145)
# Section B: exterior outer beam/column/foundation, demand not reinforcement.
text('Б-Б. НАРУЖНАЯ БАЛКА → КОЛОННА → ОСНОВАНИЕ',11000,5400,210)
text('ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА',11000,5710,160,'SUPPORT_BEAMS')
bx=11700;by=10100
sec_rect(-125,2230,125,2630,bx,by,'SUPPORT_BEAMS');sec_rect(-125,250,125,2230,bx,by,'EXIST_COLUMNS');sec_rect(-15,2630,1800,2850,bx,by,'PANELS_OUTSIDE')
sec_rect(-150,-500,150,100,bx+125,by,'EXIST_FOUNDATION')
# Under original column, foundation strip axis offset125 horizontally in this schematic (terrace outer edge).
line((bx-600,by-250),(bx+1200,by-250),'AXES')
text('ПК28, опора140 (кандидат)',13700,7250,145);text('БАЛКА: требуется расчёт M/V/T',13700,7550,145)
text('Исходная опора250: материал/прочность?',13700,7900,145);text('Замена/усиление — ПРЕДЛАГАЕТСЯ, расчёт.',13700,8170,145)
text('Низ балки зависит от h, не рабочая отметка.',13700,8500,145)
text('Лента300×600 по17; смещение осей125мм.',13700,9350,145)
text('Колонна не центрирована на ленте: проверить узел.',13700,9630,145)
text('Новые пристенные опоры: НОВЫЕ основания,',13700,9960,145)
text('их размеры/стык со старой лентой НЕ назначены.',13700,10200,145)
text('Геометрия ≠ прочность. Балки/колонны без арматуры.',11000,11100,180,'SUPPORT_BEAMS')
# Geometry and source tests.
check('wall span chain',300+3200+250+1850+250+3200+300==9350)
check('main row width',1905+5*1190+4*10+705==8600)
check('terrace row width',105+6*1190+5*10+105==7400)
check('terrace span/bearings',140+2500+140==2780)
check('porch span/bearings',140+3800+140==4080)
check('opposed ends gap',250-110-115==25)
check('stair5.52',sum(area(r) for r in stairrects)==5520000)
for i,p in enumerate(panels):
 r=p['rect'];check('catalogue1190 '+p['id'],p['width']==1190);check('bounds '+p['id'],inside(r,regions[p['zone']]))
 check('panel collisions '+p['id'],all(not overlap(r,q['rect']) for q in panels[i+1:]))
 if p['zone']=='inside':check('all holes including bearings '+p['id'],all(not overlap(r,h) for h in stairrects+[h['rect'] for h in holes]))
 else:
  for bid in p['supports']:
   br=next(b['rect'] for b in beams if b['id']==bid);check('full width beam bearing '+p['id']+bid,abs(overlap(r,br)-1190*140)<.01)
areas={}
for z,b in regions.items():
 a=sum(area(p['rect']) for p in panels if p['zone']==z);inf=sum(area(r['rect']) for r in infill if r['zone']==z)
 # compute union of holes by same grid for exact accounting, service envelopes overlap wall bands but not each other.
 lost=sum(area(r) for r in stairrects+[h['rect'] for h in holes]) if z=='inside' else 0
 check('area sum '+z,abs(a+inf+lost-area(b))<.1)
 areas[z]={'panels':sum(p['zone']==z for p in panels),'area_total_m2':area(b)/1e6,'panels_m2':a/1e6,'residual_belts_beams_joints_infill_m2':inf/1e6,'openings_m2':lost/1e6}
# Unit uniform load reactions: articulated beam segments on the ACTUAL source axes; not stiffness/continuous-beam design.
# Terrace beam takes half3m depth. End125mm extends only to outer column face.
def strip_reactions(nodes,a,b,q):
 R=[0.0]*len(nodes);moment=[]
 for i,(l,r) in enumerate(zip(nodes,nodes[1:])):
  aa=a if i==0 else l;bb=b if i==len(nodes)-2 else r;Q=q*(bb-aa);xc=(aa+bb)/2;rb=Q*(xc-l)/(r-l);ra=Q-rb;R[i]+=ra;R[i+1]+=rb
  # max positive within span under uniform load, plus edge hogging from geometric overhang.
  al=l-aa;ar=bb-r;V=ra-q*al;xx=max(0,min(r-l,V/q));mm=-q*al**2/2+V*xx-q*xx**2/2
  moment.append({'span_m':r-l,'Ra_kN':ra,'Rb_kN':rb,'Mpositive_kNm':mm,'Medge_left_kNm':-q*al**2/2,'Medge_right_kNm':-q*ar**2/2})
 check('reaction equilibrium '+str(nodes),abs(sum(R)-q*(b-a))<1e-9)
 check('reaction moment equilibrium '+str(nodes),abs(sum(v*x for v,x in zip(R,nodes))-q*(b-a)*(a+b)/2)<1e-9)
 return {'nodes_m':nodes,'reactions_kN_per_kPa':R,'spans':moment,'sum_kN_per_kPa':sum(R)}
reactions={'warning':'UNIT SENSITIVITY, not code loads, no section capacity approval. Beam selfweight, guard loads, wind, drifting snow, differential settlement excluded.'}
ty0,ty1=-3.1,-.125
tcent=(ty0+ty1)/2
touter=(ty1-ty0)*(-.225-tcent)/2.75
tinner=(ty1-ty0)-touter
reactions['terrace_outer']=strip_reactions([1.025,3.425,5.775,8.175],.9,8.3,touter)
reactions['terrace_inner']=strip_reactions([1.025,3.425,5.775,8.175],.9,8.3,tinner)
check('terrace two beams total roof load',abs(reactions['terrace_outer']['sum_kN_per_kPa']+reactions['terrace_inner']['sum_kN_per_kPa']-7.4*2.975)<1e-9)
# Porch one panel spans across x. Left/right receive equal roof load; each short side beam loaded over1250mm.
reactions['porch_each_side_beam']=strip_reactions([9.575,10.575],9.45,10.7,4.3/2)
reactions['illustrative_q10']={k:[round(x*10,4) for x in v['reactions_kN_per_kPa']] for k,v in reactions.items() if isinstance(v,dict) and 'reactions_kN_per_kPa' in v}
D.set_modelspace_vport(height=19000,center=pt(11000,3500))
D.saveas(O/'cad-layout.dxf')
unresolved=[{'beam':b['id'],'hole':h['id'],'overlap_mm2':overlap(b['rect'],h['rect']),'status':'UNRESOLVED DESIGN ZONE, not an approved solid beam'} for b in beams for h in holes if overlap(b['rect'],h['rect'])>0]
check('known beam/H3 conflict explicitly found',any(c['beam']=='B-02' and c['hole']=='H3' for c in unresolved))
(O/'cad-unresolved-collisions.json').write_text(json.dumps({'warning':'ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА','beam_hole_conflicts':unresolved,'other_unresolved':['new foundations vs house strip and insulation','door changes and threshold waterproofing','beam depth/headroom','stair support and upper masonry line loads']},ensure_ascii=False,indent=2))
re=ezdxf.readfile(O/'cad-layout.dxf');aud=re.audit();check('DXF read R2010',re.dxfversion=='AC1024');check('DXF units mm',re.units==4);check('audit errors',not aud.errors);check('audit fixes',not aud.fixes)
# Render FROM freshly read DXF, not a separately drawn lookalike.
backend=PyMuPdfBackend();cfg=config.Configuration(background_policy=config.BackgroundPolicy.WHITE,color_policy=config.ColorPolicy.COLOR,lineweight_scaling=.8)
Frontend(RenderContext(re),backend,config=cfg).draw_layout(re.modelspace(),finalize=True)
pdf=backend.get_pdf_bytes(layout.Page(594,420,layout.Units.mm,margins=layout.Margins.all(10)))
(O/'cad-layout.pdf').write_bytes(pdf)
pd=pymupdf.open(stream=pdf,filetype='pdf');pd[0].get_pixmap(matrix=pymupdf.Matrix(1.4,1.4)).save(str(O/'cad-layout.png'))
# High-resolution left and right crops of the ACTUAL same PDF for inspection/readability.
page=pd[0];w=page.rect.width;h=page.rect.height
page.get_pixmap(matrix=pymupdf.Matrix(2,2),clip=pymupdf.Rect(0,0,w*.49,h)).save(str(O/'cad-plan-detail.png'))
page.get_pixmap(matrix=pymupdf.Matrix(2,2),clip=pymupdf.Rect(w*.47,0,w,h)).save(str(O/'cad-sections-detail.png'))
manifest={'warning':'ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА','units':'mm','coordinate_system':{'local':'x right,y down;0=upper left main concrete','world_transform':{'X':'local_x + OX','Y':'OY - local_y','OX':OX,'OY':OY},'orientation':'same as original plan; no rotation','axes':'auxiliary marked *, not original grid labels'},'lower_slab':'UNCHANGED monolith200 / XPS100 / sand-gravel400','panels':panels,'columns':columns,'beams':beams,'holes':holes,'stair_polygon':stair,'infill':infill,'doors':doors,'regions':regions,'existing_foundation_rects':foundations,'areas':areas,'reactions':reactions,'levels':{'status':'ALL NEW LEVELS ASSUMPTIONS, not approved','inside_finished':3200,'inside_panel_top':3100,'inside_panel_bottom':2880,'outside_panel_top':2850,'outside_panel_bottom':2630,'roof_surface_wall':3050,'roof_surface_edge':2990,'roof_slope':.02,'threshold_step':150,'terrace_floor_source_scenario':250,'beam_height_demo_only':400,'clearance_if400':1980}}
(O/'cad-geometry.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
hashes=json.loads((O/'cad-original-hashes.json').read_text());changed=[s for s,h in hashes.items() if not Path(s).exists() or hashlib.sha256(Path(s).read_bytes()).hexdigest()!=h]
check('original files preserved',not changed)
result={'warning':'ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА','passed':len(checks),'checks':checks,'audit_errors':[str(e) for e in aud.errors],'audit_fixes':[str(e) for e in aud.fixes],'dxf_version':re.dxfversion,'units':re.units,'modelspace_entities':len(re.modelspace()),'entities':dict(collections.Counter(e.dxftype() for e in re.modelspace())),'layers':dict(collections.Counter(e.dxf.layer for e in re.modelspace())),'panels':len(panels),'original_columns':sum(c['status']=='original' for c in columns),'proposed_extra_columns':sum(c['status']=='proposed' for c in columns),'areas':areas,'reactions':reactions,'unchanged_original_files':len(hashes),'changed_original_files':changed,'rendered_from':'ezdxf.readfile(cad-layout.dxf) -> Frontend -> PyMuPdfBackend -> PDF -> PNG'}
(O/'cad-tests.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in result.items() if k not in ['checks','layers','reactions']},ensure_ascii=False,indent=2))
