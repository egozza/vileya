"""Предварительная геометрия; НЕ рабочий расчет конструкций. Исходники только читаются."""
from pathlib import Path
import json, math, collections
import ezdxf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
P=Path('/Users/user/personal/house-vileya'); E=P/'hollow-evidence'; E.mkdir(exist_ok=True)
OX=-3911.62735669265; OY=5434.6799274295
# x вправо, y вниз от внешнего верхнего левого угла бетона.
checks=[]
def check(name, v):
 assert v,name
 checks.append(name)
def rect_overlap(a,b):
 return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
# Координаты стен и проемов извлечены из LINE, а не назначены по размерам лент.
wall_lines={}
for n in ['17-Вид-1','21-Вид-1','22-Вид-1','28-Вид-1']:
 d=ezdxf.readfile(P/'extracted'/(n+'.dxf'))
 wall_lines[n]=[[round(e.dxf.start.x-OX,3),round(OY-e.dxf.start.y,3),round(e.dxf.end.x-OX,3),round(OY-e.dxf.end.y,3)] for e in d.modelspace().query('LINE')]
(E/'source-lines.json').write_text(json.dumps(wall_lines,ensure_ascii=False,indent=2))
def hasline(n,x1,x2,y):
 # DXF имеет субмиллиметровый дрейф (грань ленты y=3449.826); номиналы сверяем с точностью 1 мм.
 return any(abs(a[1]-y)<1 and abs(a[3]-y)<1 and abs(min(a[0],a[2])-x1)<1 and abs(max(a[0],a[2])-x2)<1 for a in wall_lines[n])
check('DXF foundation first inner face',hasline('17-Вид-1',300,8900,3450))
check('DXF first-floor upper wall face',hasline('21-Вид-1',300,3200,3500))
check('DXF first-floor lower wall face',hasline('21-Вид-1',5900,8900,5850))
check('fundamental length chain',300+3150+300+1850+300+3150+300==9350)
check('wall length chain',300+3200+250+1850+250+3200+300==9350)
check('lower width chain',1305+6*1190+5*10+105==8600)
check('upper width chain',1905+5*1190+4*10+705==8600)
check('lower central width',6200+1190+10+1190+10==8600)
check('upper central width',3100+1190+4310==8600)
# name, x0,y0,x1,y1,region ; реальные габариты каталожных изделий, не расчетные марки заказа.
lower=[];upper=[]
for i in range(6):
 x=1605+1200*i
 lower.append([f'Н-А{i+1}',x,185,x+1190,3565,'ПК34'])
 if i not in (1,2):lower.append([f'Н-В{i+1}',x,5785,x+1190,9165,'ПК34'])
for i,x in enumerate([6500,7700]):lower.append([f'Н-Б{i+1}',x,3635,x+1190,5715,'ПК21'])
for i in range(5):
 x=2205+1200*i
 upper.append([f'М-А{i+1}',x,130,x+1190,3610,'ПК35'])
  # Проходка x=2890..3100 до y=5830 заходит в опорный торец нижнего ряда.
 if i!=0: upper.append([f'М-В{i+1}',x,5740,x+1190,9220,'ПК35'])
upper.append(['М-Б1',3400,3635,4590,5715,'ПК21'])
holes0=[(250,1895,460,2105),(250,3520,460,3910),(250,5440,460,5830),(2890,5440,3100,5830),(250,8890,680,9100),(4040,8890,4250,9100)]
holes1=[(250,3520,460,3910),(250,5440,460,5830),(2890,5440,3100,5830),(1400,3480,2000,3770),(1400,5580,2000,5870)]
stair=[(6050,3750),(8900,3750),(8900,5600),(5775,5600),(5775,4700),(6050,4700)]
# stair as two rectangles, preserving its step.
stairrect=[(6050,3750,8900,5600),(5775,4700,6050,5600)]
check('stair area',sum((r[2]-r[0])*(r[3]-r[1]) for r in stairrect)==5520000)
for title,plates,holes in [('lower',lower,holes0),('upper',upper,holes1)]:
 for i,a in enumerate(plates):
  r=a[1:5]
  check(title+' bounds '+a[0],0<=r[0]<r[2]<=9200 and 0<=r[1]<r[3]<=9350)
  check(title+' holes '+a[0],all(rect_overlap(r,h)==0 for h in holes))
  check(title+' no overlap '+a[0],all(rect_overlap(r,b[1:5])==0 for b in plates[i+1:]))
  if title=='upper':check('no stair collision '+a[0],all(rect_overlap(r,h)==0 for h in stairrect))
check('lower outer bearing',3380-3150==2*115)
check('upper outer asymmetric bearing',3480-3200==170+110)
check('short bearing',2080-1850==2*115)
check('lower opposing ends gap',300-115-115==70)
check('upper opposing ends gap',250-110-115==25)
check('reject PB22 symmetric on 250',250-165-110<0)
# Scale-only load sensitivity, not acceptance of any slab.
g=9.80665;rho=550;h1=3;h2=2.55
floor_k=3.2+1.25+1.5;floor_d=1.1*3.2+1.3*1.25+1.3*1.5
wall_inner=.25*(h1+h2)*rho*g/1000
wall_outer=.4*(h1+h2)*rho*g/1000
wall_partition=.15*2.75*rho*g/1000
# each floor reactions on interior support: half adjacent effective spans; conservative full central floor also for hybrid
tribut=(3.34+1.965)/2
roof_inner=2.8*(.45+.7+.48+1.35)
roof_outer=1.875*(.45+.7+.48+1.35)
qd_int=1.1*wall_inner+2*floor_d*tribut+1.1*1.25+2.8*(1.2*.45+1.3*.7+1.2*.48+1.4*1.35)
qd_ext=1.1*wall_outer+2*floor_d*(3.34/2)+1.1*1.5+1.875*(1.2*.45+1.3*.7+1.2*.48+1.4*1.35)
loads=dict(density_scenario_kg_m3=rho,wall_two_storeys_inner_kN_m=wall_inner,wall_two_storeys_outer_kN_m=wall_outer,partition_kN_m=wall_partition,floor_total_kPa=floor_k,floor_ULS_kPa=floor_d,inner_tributary_m=tribut,inner_foundation_line_kN_m=wall_inner+2*floor_k*tribut+1.25+roof_inner,outer_foundation_line_kN_m=wall_outer+2*floor_k*3.34/2+1.5+roof_outer,inner_ULS_kN_m=qd_int,outer_ULS_kN_m=qd_ext,inner_gross_contact_250_MPa=qd_int/.25/1000,inner_end_strip_115_MPa=qd_int/.115/1000,outer_gross_contact_300_MPa=qd_ext/.3/1000,outer_end_strip_115_MPa=qd_ext/.115/1000,partition_longitudinal_extra_moment_kNm=wall_partition*3.34**2/8,transverse_wall_two_storeys_point_on_1190_kN=wall_inner*1.19,transverse_wall_midspan_extra_moment_kNm=wall_inner*1.19*3.34/4)
res={'checks':checks,'lower_plates':lower,'upper_plates':upper,'loads':loads,'areas_m2':{}}
for title,plates,area in [('lower',lower,86.02),('upper',upper,80.5)]:
 pa=sum((a[3]-a[1])*(a[4]-a[2])/1e6 for a in plates)
 res['areas_m2'][title]={'panel_area':pa,'remainder_including_beams_rings_joints_before_small_holes':area-pa,'count':len(plates)}
(P/'hollow-layout-results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
# The orange field is NOT an assigned reinforced slab thickness. It requires design.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9})
fig,axs=plt.subplots(1,2,figsize=(19,12))
for ax,plates,level in [(axs[0],lower,0),(axs[1],upper,1)]:
 ax.add_patch(Rectangle((0,0),9200,9350,facecolor='#fde3ba',edgecolor='black',lw=1.5))
 if level==0:
  for x,y,w,h in [(0,0,9200,300),(0,9050,9200,300),(0,300,300,8750),(8900,300,300,8750),(300,3450,8600,300),(300,5600,8600,300)]:ax.add_patch(Rectangle((x,y),w,h,facecolor='#858585',alpha=.6))
 for a in plates:
  name,x0,y0,x1,y1,typ=a
  ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,facecolor='#b5e4ed',edgecolor='#24718a',lw=1))
  ax.text((x0+x1)/2,(y0+y1)/2-200,name+'\n'+typ+'\n'+str(y1-y0)+'×1190',ha='center',va='center',fontsize=7)
  ax.annotate('',((x0+x1)/2,y1-400),((x0+x1)/2,y0+400),arrowprops=dict(arrowstyle='<->',color='#24718a',lw=1))
 # Existing wall edges, read from DXF. Exclude stairs/furniture using axis-aligned wall bands.
 for x1,y1,x2,y2 in wall_lines['21-Вид-1']:
  horizontal=abs(y1-y2)<.1 and any(abs(y1-y)<.1 for y in [300,3500,3750,5600,5850,9050])
  vertical=abs(x1-x2)<.1 and (any(abs(x1-x)<.1 for x in [-100,300,8900,9300]) or (5600<=min(y1,y2) and max(y1,y2)<=9050))
  if horizontal or vertical:
   if -100<=min(x1,x2) and max(x1,x2)<=9300 and -100<=min(y1,y2) and max(y1,y2)<=9450:ax.plot([x1,x2],[y1,y2],color='#26334a',lw=1.4)
 if level:
  # Second-floor central 150-mm partitions, accurately read on 22, non-bearing.
  for y0,y1 in [(300,3500),(5850,9050)]:
   ax.add_patch(Rectangle((4525,y0),150,y1-y0,fill=False,edgecolor='#ab1c94',linestyle='--',lw=1.5))
  ax.add_patch(Polygon(stair,closed=True,facecolor='white',edgecolor='#c92f26',lw=2))
  ax.text(7450,4550,'ЛЕСТНИЧНЫЙ\nПРОЁМ\n2850×1850\n+275×900',ha='center',color='#aa201c',fontsize=9)
  # New beams along existing wall lines, not fictitious solid masonry.
  for y,segs in [(3625,[(3050,5500)]),(5725,[(3050,4200),(4700,5900)])]:
   for x0,x1 in segs:ax.plot([x0,x1],[y,y],color='#d43f24',lw=5,zorder=8)
  ax.plot([5775,5775],[4700,5600],color='#d43f24',lw=3)
  ax.plot([6050,6050],[3750,4700],color='#d43f24',lw=3)
  ax.text(4300,3330,'Б1: над проходом 2300',ha='center',color='#b02018',fontsize=8)
  ax.text(3500,6150,'Б2/Б3: над проходами\n1000 / 900; узел шахты уточнить',color='#b02018',fontsize=8)
  ax.text(1050,2300,'М-А: сервисная\nполоса 1905\n(шахты)',ha='center',fontsize=8)
  ax.text(8550,2300,'М-Д\n705',ha='center',fontsize=8)
  ax.text(1200,4600,'М-Б: монолит\nвокруг шахт',ha='center',fontsize=8)
  ax.text(1100,7350,'М-В: монолит\n1905',ha='center',fontsize=8)
  ax.text(8550,7350,'М-Д\n705',ha='center',fontsize=8)
 else:
  ax.text(950,2400,'Н-Д1\n1305\nсервисы',ha='center',fontsize=8)
  ax.text(950,7350,'Н-Д1\n1305',ha='center',fontsize=8)
  ax.text(4600,7500,'Н-Д2\nвместо Н-В2/3\nпроходки\n2890 и 4040',ha='center',fontsize=8)
  ax.text(4000,4700,'Н-Б: монолитная зона\nшахт и опоры лестницы',ha='center',fontsize=9)
  ax.text(7200,6000,'Н-Б1/2 — короткие ПК21',ha='center',fontsize=8)
 for h in (holes0 if level==0 else holes1):ax.add_patch(Rectangle((h[0],h[1]),h[2]-h[0],h[3]-h[1],facecolor='white',edgecolor='#ae18a2',lw=1.5,zorder=10))
 ax.text(4600,-400,'9200 мм — бетонный контур',ha='center',fontsize=10)
 ax.text(-450,4700,'9350 мм',rotation=90,va='center',fontsize=10)
 for y,t in ([(1800,'3150'),(4650,'1850'),(7500,'3150')] if level==0 else [(1800,'3200'),(4650,'1850'),(7500,'3200')]):ax.text(9750,y,t,rotation=90,va='center',fontsize=9)
 ax.text(4600,9800,'x вправо; y вниз. Начало — верхний левый угол бетона. Размеры в мм.',ha='center',fontsize=8)
 ax.set_xlim(-800,10100);ax.set_ylim(10100,-700);ax.set_aspect('equal');ax.axis('off')
 ax.set_title('Н — над фундаментом: 10 ПК34 + 2 ПК21' if not level else 'М — между этажами: 9 ПК35 + 1 ПК21',fontsize=13,pad=20)
fig.suptitle('ПРЕДВАРИТЕЛЬНО — НЕ ДЛЯ МОНТАЖА',fontsize=22,color='#be241e',weight='bold',y=.975)
fig.text(.5,.075,'Голубой: целые каталожные габариты ПК; стрелки: направление пролёта. Оранжевый: проектируемые монолитные участки/обвязка/доборы.\nТёмный: существующие стены первого этажа (проходы не закрыты). Серый слева: ленты. Красный: новые расчётные балки, не готовые перемычки.\nПурпур: проходки/шахты и перегородки второго этажа. Толщина/армирование монолита и балок НЕ назначены.\nОпирания — геометрические кандидаты: Н 115/115; М 170/110; короткие 115/115. Допуски и допустимость проверяет завод/конструктор.\nТерраса и крыльцо вне схемы. ПК34/35/21 — сокращения по длинам, не утверждённые марки несущей способности.',ha='center',va='center',fontsize=10,linespacing=1.5)
fig.subplots_adjust(left=.03,right=.97,top=.88,bottom=.19,wspace=.14)
fig.savefig(P/'hollow-layout-sketch.png',dpi=170)
fig.savefig(P/'hollow-layout-sketch.pdf')
print(json.dumps({'checks_passed':len(checks),'areas':res['areas_m2'],'loads':loads},ensure_ascii=False,indent=2))
