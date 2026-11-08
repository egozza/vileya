from pathlib import Path, PureWindowsPath
import json,re,hashlib,shutil,collections,math
import ezdxf
from ezdxf import xref,bbox
from ezdxf.math import Vec2
from ezdxf.tools.text import plain_mtext
W=Path(__file__).parent; ROOT=W.parent; D=W/'converted'; SRC=Path('/Users/user/Downloads/вилея.dwg')
IDS=['0t']+[str(i) for i in range(1,38)]
def save(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2))
def clean(s):
 return re.sub(r'\\U\+([0-9a-fA-F]{4})',lambda m:chr(int(m[1],16)),s.replace('\\\\','\\'))
def fix(d,prefix):
 jp=ROOT.parent/'extracted'/(prefix+'.json')
 if jp.exists():
  for obj in json.loads(jp.read_text()).get('OBJECTS',[]):
   if obj.get('object')=='IMAGEDEF' and obj.get('file_path'):
    handle=format(obj['handle'][-1],'X')
    if handle in d.entitydb:
     d.entitydb[handle].dxf.filename='2d-work/assets/'+PureWindowsPath(obj['file_path']).name
 for e in list(d.entitydb.values()):
  if e.is_alive and e.dxftype() in ('TEXT','MTEXT','ATTRIB','ATTDEF'):
   if e.dxftype()=='MTEXT': e.text=clean(e.text)
   else: e.dxf.text=clean(e.dxf.text)
 for l in list(d.layers):
  if l.dxf.name.lower() not in ('0','defpoints'): l.rename(prefix+'__'+l.dxf.name)
 return d
def texts(l):
 return [{'text':plain_mtext(e.text if e.dxftype()=='MTEXT' else e.dxf.text),'insert':list(e.dxf.insert)} for e in l.query('TEXT MTEXT')]
def bounds(l):
 b=bbox.extents([e for e in l if e.dxftype()!='VIEWPORT'],fast=True)
 return [list(b.extmin),list(b.extmax)] if b.has_data else None
assets=W/'assets'; assets.mkdir(exist_ok=True)
for p in SRC.iterdir():
 if p.is_file() and p.suffix.lower()!='.dwg': shutil.copy2(p,assets/p.name)
registry=[]
for p in sorted(D.glob('*.dxf')):
 d=fix(ezdxf.readfile(p),p.stem)
 refs=[{'block':b.name,'original_path':b.block.dxf.xref_path,'target':PureWindowsPath(b.block.dxf.xref_path).name,'resolved':(SRC/PureWindowsPath(b.block.dxf.xref_path).name).exists()} for b in d.blocks if b.block.is_xref]
 entry={'id':p.stem,'role':'sheet' if p.stem in IDS else 'view','source':str(SRC/(p.stem+'.dwg')),'sha256':hashlib.sha256((SRC/(p.stem+'.dwg')).read_bytes()).hexdigest(),'xrefs':refs,'layouts':[{'name':l.name,'count':len(l),'types':dict(collections.Counter(e.dxftype() for e in l)),'texts':texts(l)} for l in d.layouts], 'dxf_entity_types':dict(collections.Counter(e.dxftype() for e in d.entitydb.values() if e.is_alive))}
 jp=ROOT.parent/'extracted'/(p.stem+'.json')
 if jp.exists():
  objs=json.loads(jp.read_text()).get('OBJECTS',[]); entry['dwg_entity_types']=dict(collections.Counter(o['entity'] for o in objs if 'entity' in o))
 registry.append(entry)
index=fix(ezdxf.readfile(D/'1.dxf'),'INDEX').layouts.get('Layout1')
its=texts(index); titles={}
for t in its:
 if t['text'] in IDS and t['insert'][1]>100:
  choices=[x for x in its if abs(x['insert'][1]-t['insert'][1])<0.01 and 0<x['insert'][0]-t['insert'][0]<20]
  if choices: titles[t['text']]=min(choices,key=lambda x:x['insert'][0])['text']
assert set(titles)==set(IDS),titles
save(W/'dwg-registry.json',{'dwgs':registry,'sheet_ids':IDS,'titles_from_sheet_1':titles,'all_source_files':json.loads((W/'source-files.json').read_text())})
log=[]
def resolved(stem,stack=()):
 if stem in stack: raise RuntimeError('XREF cycle: '+repr(stack+(stem,)))
 d=fix(ezdxf.readfile(D/(stem+'.dxf')),stem)
 for b in list(d.blocks):
  if not b.block.is_xref: continue
  target=PureWindowsPath(b.block.dxf.xref_path).stem
  sub=resolved(target,stack+(stem,))
  loader=xref.Loader(sub,d,conflict_policy=xref.ConflictPolicy.XREF_PREFIX)
  loader.load_modelspace(b); loader.execute(xref_prefix=stem+'__'+target)
  b.block.set_flag_state(4|8|16|32|64,state=False); b.block.dxf.xref_path=''
  b.block.dxf.base_point=sub.header.get('$INSBASE',(0,0,0))
  log.append({'host':stem,'block':b.name,'target':target,'source_count':len(sub.modelspace()),'embedded_count':len(b)})
 return d
out=ezdxf.new('R2013'); out.units=4; out.header['$MEASUREMENT']=1
sheets=[]
for i,sid in enumerate(IDS):
 d=resolved(sid); prefix='S'+sid
 # All sheet paper content is real paperspace, not the empty source model header extents.
 psp=max((l for l in d.layouts if l.name!='Model'),key=len)
 shift=(i*1000000.0,0.0)
 block=out.blocks.new(prefix+'__MODEL')
 name='SHEET_'+sid
 target=out.layouts.new(name); target.page_setup(size=(420,297),units='mm',margins=(0,0,0,0))
 keep=lambda e:e.dxftype()!='VIEWPORT'
 loader=xref.Loader(d,out,conflict_policy=xref.ConflictPolicy.XREF_PREFIX)
 loader.load_modelspace(block)
 loader.load_paperspace_layout_into(psp,target,filter_fn=keep)
 loader.execute(xref_prefix=prefix)
 layer=prefix+'__MODEL'; out.layers.new(layer)
 out.modelspace().add_blockref(block.name,shift,dxfattribs={'layer':layer})
 # Source VIEWPORT id=1 is an actual view; the 12x9 viewport is a dummy.
 vps=[]
 for vp in psp.query('VIEWPORT'):
  a=vp.dxf
  if abs(a.width-12)<1e-6 and abs(a.height-9)<1e-6: continue
  v=target.add_viewport(center=a.center,size=(a.width,a.height),view_center_point=(a.view_center_point.x+shift[0],a.view_center_point.y+shift[1]),view_height=a.view_height,status=2+len(vps))
  v.dxf.id=2+len(vps); v.dxf.view_target_point=a.view_target_point; v.dxf.view_direction_vector=a.view_direction_vector; v.dxf.view_twist_angle=a.view_twist_angle
  v.dxf.flags=32768; v.dxf.layer='0'
  # Preserve explicit frozen layers after sheet-specific renaming.
  v.frozen_layers=list(vp.frozen_layers)
  vps.append({'source_handle':a.handle,'source_id':a.id,'target_handle':v.dxf.handle,'paper_center':list(a.center),'paper_size':[a.width,a.height],'source_view_center':list(a.view_center_point),'view_height':a.view_height,'twist':a.view_twist_angle})
 b=bounds(block)
 sheets.append({'id':sid,'title':titles[sid],'layout':name,'status':'original','source':str(SRC/(sid+'.dwg')),'source_sha256':hashlib.sha256((SRC/(sid+'.dwg')).read_bytes()).hexdigest(),'preview':'previews-2d/'+sid+'.png','model_block':block.name,'model_offset_mm':list(shift),'source_model_bounds_mm':b,'paper_bounds_mm':bounds(target),'source_paper_entities':len(psp),'source_model_entities':len(d.modelspace()),'viewports':vps,'xref_sources':[r['target'] for r in log if r['host']==sid]})
 print(sid,titles[sid],'msp',len(block),'psp',len(target),'views',len(vps),flush=True)
prop=ROOT.parent/'terrace-option/cad-layout.dxf'
if prop.exists():
 d=fix(ezdxf.readfile(prop),'PROPOSED'); t=out.layouts.new('PROPOSED'); t.page_setup(size=(420,297),units='mm')
 loader=xref.Loader(d,out,conflict_policy=xref.ConflictPolicy.XREF_PREFIX); loader.load_modelspace(t); loader.execute(xref_prefix='PROPOSED')
 b=bounds(t); t.add_mtext('ПРЕДЛОЖЕНИЕ — НЕ ДЛЯ МОНТАЖА. Не утвержденная замена исходного проекта. Разные расчетные отчеты относятся к разным схемам.',dxfattribs={'insert':(b[0][0],b[1][1]+1500),'char_height':250,'width':max(10000,b[1][0]-b[0][0])})
 proposed={'id':'PROPOSED','title':'Предложение террасы/крыльца — не для монтажа','layout':'PROPOSED','status':'proposed_not_approved','preview':'previews-2d/PROPOSED.png','source':str(prop),'source_sha256':hashlib.sha256(prop.read_bytes()).hexdigest(),'warning':'Геометрический эскиз. Весовые расчеты других вариантов не проверяют эту CAD-схему.'}
else: proposed=None
# Default generated blank layout is not part of the deliverable sheet set.
# Retain it as a useful instruction page, rather than deleting anything.
l=out.layouts.get('Layout1'); l.add_mtext('ВИЛЕЯ. Исходные листы: SHEET_0t, SHEET_1 … SHEET_37. PROPOSED — отдельное неутвержденное предложение. Геометрия исходных листов находится в блоках S…__MODEL; двойной щелчок / редактор блоков. Слои имеют префиксы исходных DWG.',dxfattribs={'insert':(15,180),'char_height':4,'width':260})
resource_repairs=[]
def repair_resources(d):
 # Loader prefixes resource definitions, but some layer and dimension-block
 # references stay unprefixed. Reconnect exact suffix matches, never replace
 # a missing custom resource with an invented continuous/default resource.
 import os
 def mapped(old,table,hint):
  candidates=[x.dxf.name for x in table if x.dxf.name.endswith('$0$'+old)]
  if not candidates: raise RuntimeError('Missing resource '+old+' hint '+hint)
  return max(candidates,key=lambda n:len(os.path.commonprefix([n,hint])))
 for l in d.layers:
  if l.dxf.linetype not in d.linetypes:
   old=l.dxf.linetype; l.dxf.linetype=mapped(old,d.linetypes,l.dxf.name)
   resource_repairs.append({'kind':'layer_linetype','old':old,'new':l.dxf.linetype,'layer':l.dxf.name})
 for e in list(d.entitydb.values()):
  if not e.is_alive: continue
  if e.dxf.hasattr('style') and e.dxf.style not in d.styles:
   old=e.dxf.style; e.dxf.style=mapped(old,d.styles,e.dxf.get('layer',''))
   resource_repairs.append({'kind':'text_style','handle':e.dxf.handle,'old':old,'new':e.dxf.style})
 from ezdxf.render.arrows import ARROWS
 for e in list(d.entitydb.values()):
  if e.is_alive and e.dxftype()=='INSERT' and e.dxf.name not in d.blocks:
   if e.dxf.name=='_CLOSEDFILLED':
    ARROWS.create_block(d.blocks,'')
    resource_repairs.append({'kind':'standard_arrow','name':e.dxf.name})
   else: raise RuntimeError('Missing block '+e.dxf.name)
repair_resources(out)
save(W/'resource-repairs.json',resource_repairs)
a=out.audit()
save(W/'build-audit.json',{'errors':[{'code':x.code,'message':x.message} for x in a.errors],'fixes':[{'code':x.code,'message':x.message} for x in a.fixes]})
assert not a.errors and not a.fixes, 'Unresolved audit issues; see build-audit.json'
out.saveas(ROOT/'house-2d.dxf')
manifest={'schema_version':1,'units':'mm','dxf_version':out.dxfversion,'dxf':'house-2d.dxf','sheet_count':len(sheets),'sheets':sheets,'proposals':[proposed] if proposed else [],'registry':'2d-work/dwg-registry.json','source_inventory':'2d-work/source-files.json','assets':'2d-work/assets','limitations':['LibreDWG conversion, not a native Autodesk round-trip guarantee.','Source dummy 12x9 viewports replaced; meaningful source viewport id=1 renumbered to >=2.','Original geometry retained, no as-built structural edits applied.','Raster images remain referenced local files; decoration may not render in previews.'],'user_reported_as_built':{'status':'user report, not survey','lower_slab_mm':200,'fill_PGS_mm':400,'EPS_mm':100,'strip':'project except longitudinal Ø12 instead of Ø16'},'structural_status':'Исходные монолит и перекрытия/крыша сохранены. ПК и открытые площадки — предложение, не утвержденная замена. На21 четыре опоры террасы и три крыльца, факт возведения неизвестен.'}
save(ROOT/'manifest-2d.json',manifest); save(W/'embedding-log.json',log)
print('SAVED',ROOT/'house-2d.dxf',flush=True)
