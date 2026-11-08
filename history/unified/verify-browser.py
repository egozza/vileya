from pathlib import Path
import json,hashlib
from playwright.sync_api import sync_playwright
R=Path(__file__).parent; out=R/'integration-screenshots';out.mkdir(exist_ok=True)
result={};errors=[];network=[]
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True)
 context=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True)
 page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
 page.goto((R/'vileya-project.html').as_uri(),wait_until='load');page.wait_for_function('window.APP && APP.rendered>0')
 def snap(name):page.screenshot(path=str(out/(name+'.png')),full_page=True)
 def canvas_hash():return page.locator('#canvas').evaluate('(c)=>c.toDataURL()')
 result['file_protocol']=page.url.startswith('file:');result['initial_visible']=page.evaluate('APP.rendered');snap('01-overview')
 before=canvas_hash(); yaw=page.evaluate('APP.state.yaw');box=page.locator('#canvas').bounding_box();x=box['x']+box['width']/2;y=box['y']+box['height']/2
 page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+115,y+35,steps=8);page.mouse.up()
 result['rotate']=page.evaluate('APP.state.yaw')!=yaw and before!=canvas_hash();snap('02-rotated')
 n=page.evaluate('APP.rendered');page.locator('#floors input[data-key="roof"]').uncheck();result['floor_toggle']=page.evaluate('APP.rendered')<n;snap('03-no-roof')
 n=page.evaluate('APP.rendered');first=page.locator('#cats input').first;first.uncheck();result['category_toggle']=page.evaluate('APP.rendered')<n;first.check()
 page.locator('#explode').fill('1500');page.locator('#explode').dispatch_event('input');result['explode']=page.evaluate('APP.state.explode')==1500;snap('04-exploded');page.locator('#explode').fill('0');page.locator('#explode').dispatch_event('input')
 result['view_buttons']={}
 for name in ['top','front','side','iso']:
  page.locator('[data-view="'+name+'"]').click();result['view_buttons'][name]=page.evaluate('[APP.state.yaw,APP.state.pitch]')
 before=page.evaluate('APP.state.zoom');page.mouse.move(x,y);page.mouse.wheel(0,-100);result['zoom']=page.evaluate('APP.state.zoom')>before
 pan=page.evaluate('APP.state.pan.slice()');page.keyboard.down('Shift');page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+30,y+20);page.mouse.up();page.keyboard.up('Shift');result['pan']=page.evaluate('APP.state.pan')!=pan
 # Actual pixel picking: scan hit-test id buffer indirectly by clicking a grid.
 picked=False
 for yy in range(int(y-180),int(y+181),60):
  for xx in range(int(x-180),int(x+181),60):
   page.mouse.click(xx,yy)
   if page.evaluate('APP.state.selected!==null'):picked=True;break
  if picked:break
 result['element_pick']=picked;assert picked
 result['inspect_source']='Источник:' in page.locator('#inspect').inner_text()
 page.locator('#noteText').fill('Интеграционная проверка: уточнить выбранный элемент.');page.locator('#saveNote').click();result['element_annotation']=page.evaluate('APP.state.notes[0].target.type')=='element'
 page.locator('#tab2d').click();page.locator('#sheetSelect').select_option('4');page.wait_for_function('document.querySelector("#canvas").width>0');page.wait_for_timeout(300);a=canvas_hash();snap('05-sheet-4')
 page.locator('#sheetSelect').select_option('37');page.wait_for_timeout(300);result['sheet_switch']=a!=canvas_hash();snap('06-sheet-37')
 # Exercise every included original sheet and the proposed option.
 result['sheet_loads']={}
 for s in page.evaluate('APP.DATA.sheets.map(s=>({id:s.id,status:s.status}))'):
  if s['status'].startswith('proposed'):continue
  page.locator('#sheetSelect').select_option(s['id']);page.wait_for_function('(id)=>images.has(id)&&images.get(id).complete&&images.get(id).naturalWidth>0',arg=s['id'])
  result['sheet_loads'][s['id']]=page.evaluate('(id)=>images.get(id).naturalWidth>300',s['id'])
 before=canvas_hash();page.mouse.move(x,y);page.mouse.wheel(0,-200);result['sheet_zoom']=page.evaluate('APP.state.sheetZoom')>1 and before!=canvas_hash()
 before=page.evaluate('APP.state.sheetPan.slice()');page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+35,y+25);page.mouse.up();result['sheet_pan']=page.evaluate('APP.state.sheetPan')!=before
 page.locator('#sheetSelect').select_option('21');page.wait_for_timeout(200);page.locator('#noteText').fill('Интеграционная проверка листа 21: три опоры крыльца.');page.locator('#saveNote').click();result['sheet_annotation']=page.evaluate('APP.state.notes[1].target.type')=='sheet'
 result['proposed_default_hidden']=page.locator('#sheetSelect option[value="PROPOSED"]').count()==0
 page.locator('#statuses input[data-key="proposed"]').check();page.locator('#sheetSelect').select_option('PROPOSED');page.wait_for_timeout(250);snap('07-proposed-explicit');result['proposed_explicit']=page.evaluate('APP.state.sheet')=='PROPOSED'
 with page.expect_download() as di:page.locator('#exportNotes').click()
 exported=out/'browser-exported-annotations.json';di.value.save_as(exported);obj=json.loads(exported.read_text());result['export_json']=obj['schema']=='vileya-annotations-v1' and len(obj['notes'])==2
 # A clean browser context demonstrates JSON portability independent of localStorage.
 ctx2=browser.new_context(viewport={'width':1440,'height':1000});page2=ctx2.new_page();page2.on('pageerror',lambda e:errors.append(str(e)));page2.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None);page2.goto((R/'vileya-project.html').as_uri());page2.wait_for_function('window.APP && APP.rendered>0');assert page2.evaluate('APP.state.notes.length')==0
 page2.locator('#importFile').set_input_files(exported);page2.wait_for_function('APP.state.notes.length===2');result['import_json_clean_context']=page2.evaluate('APP.state.notes')==obj['notes'];page2.locator('#tabNotes').click();page2.screenshot(path=str(out/'08-imported-notes.png'),full_page=True)
 page2.locator('#importFile').set_input_files(exported);page2.wait_for_timeout(100);result['import_deduplication']=page2.evaluate('APP.state.notes.length')==2
 result['javascript_errors']=errors;result['network_requests']=network;result['screenshots']=[str(p.relative_to(R)) for p in out.glob('*.png')];browser.close()
checks=['sheet_zoom','sheet_pan','file_protocol','rotate','floor_toggle','category_toggle','explode','zoom','pan','element_pick','inspect_source','element_annotation','sheet_switch','sheet_annotation','proposed_default_hidden','proposed_explicit','export_json','import_json_clean_context','import_deduplication']
result['passed']=all(result[k] is True for k in checks) and not errors and not network and all(result['sheet_loads'].values())
t=json.loads((R/'integration-tests.json').read_text());t['browser']=result;(R/'integration-tests.json').write_text(json.dumps(t,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2));assert result['passed']
