from pathlib import Path
import json,ezdxf
W=Path(__file__).parent; E=W.parent.parent/'extracted'; records=[]
for stem in ['15-Вид-1','30-Вид-1','36-Вид-1']:
 j=json.loads((E/(stem+'.json')).read_text()); objs=j['OBJECTS']; by={o['handle'][-1]:o for o in objs if 'handle' in o}; p=W/'converted'/(stem+'.dxf'); d=ezdxf.readfile(p)
 for o in objs:
  if o.get('entity')!='LINE' or format(o['handle'][-1],'X') in d.entitydb: continue
  # Only exact block ownership and geometry from the source JSON, no inferred lines.
  owner=d.entitydb[format(o['ownerhandle'][-1],'X')]; assert owner.dxftype()=='BLOCK_RECORD'
  block=d.blocks[owner.dxf.name]; layer=by[o['layer'][-1]]['name']; assert layer in d.layers
  assert o['linewt']==29 and o['ltype_flags']==0
  attrs={'layer':layer,'color':o['color']['index'],'linetype':'BYLAYER','lineweight':-1,'ltscale':o['ltype_scale'],'invisible':o['invisible'],'thickness':o['thickness'],'extrusion':o['extrusion']}
  e=block.add_line(o['start'],o['end'],dxfattribs=attrs)
  records.append({'source':stem+'.dwg','original_handle':format(o['handle'][-1],'X'),'derived_handle':e.dxf.handle,'block':block.name,'layer':layer,'start':o['start'],'end':o['end'],'source_json':str(E/(stem+'.json')),'limitation':'Geometry and graphic attributes recovered; original application EED not re-created.'})
 a=d.audit(); assert not a.errors and not a.fixes
 d.saveas(p)
(W/'recovered-lines.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
print('Recovered exact source LINE geometry',len(records))
