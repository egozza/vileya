from pathlib import Path
import json
from playwright.sync_api import sync_playwright
R=Path(__file__).parent/'pk-option'
result={};errors=[];network=[]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    context=browser.new_context(viewport={'width':1540,'height':1020},accept_downloads=True)
    page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
    page.goto((R/'vileya-project-pk.html').as_uri(),wait_until='load')
    page.wait_for_function('window.APP && APP.rendered>0')
    vis=lambda:page.evaluate('ELS.filter(visible).map(e=>e.id)')
    initial=vis()
    result['default_pk']=page.locator('#variant').input_value()=='pk'
    result['visible_panels']=page.evaluate("ELS.filter(e=>visible(e)&&e.category==='hollow_core').length")
    assert result['visible_panels']==17
    result['source_monolith_hidden']='vileya-3d-0003' not in initial
    result['lower_monolith_preserved']='vileya-3d-0002' in initial
    result['small_roofs_hidden']=page.evaluate("!ELS.some(e=>visible(e)&&e.name.startsWith('Лёгкая крыша'))")
    page.screenshot(path=str(R/'pk-overview.png'),full_page=True)
    yaw=page.evaluate('APP.state.yaw');b=page.locator('#canvas').bounding_box();x=b['x']+b['width']/2;y=b['y']+b['height']/2
    page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+60,y+25,steps=5);page.mouse.up()
    result['orbit']=page.evaluate('APP.state.yaw')!=yaw
    page.locator('[data-view="top"]').click();page.screenshot(path=str(R/'pk-top.png'),full_page=True)
    page.locator('#search').fill('I-A1');page.locator('#matches button').first.click()
    result['panel_inspector']='3480 × 1190 × 220' in page.locator('#inspect').inner_text()
    page.locator('#noteText').fill('TEST: замечание к плите I-A1');page.locator('#saveNote').click()
    with page.expect_download() as download:page.locator('#exportNotes').click()
    saved=R/'test-annotations.json';download.value.save_as(saved)
    notes=json.loads(saved.read_text());result['annotation_panel_id']=notes['notes'][0]['target']['id']=='pk-I-A1'
    page.locator('#variant').select_option('original')
    result['original_toggle_restores_monolith']='vileya-3d-0003' in vis()
    result['original_toggle_hides_pk']=page.evaluate("!ELS.some(e=>visible(e)&&e.status==='proposed')")
    page.locator('#wholeHouse').click()
    result['original_small_roofs_restored']=page.evaluate("ELS.filter(e=>visible(e)&&e.name.startsWith('Лёгкая крыша')).length")==6
    page.locator('#layoutFocus').click()
    result['focus_restores_17_panels']=page.evaluate("ELS.filter(e=>visible(e)&&e.category==='hollow_core').length")==17
    page.locator('#statuses input[data-key="proposed"]').uncheck()
    result['checkbox_syncs_original']=page.locator('#variant').input_value()=='original' and 'vileya-3d-0003' in vis()
    page.locator('#layoutFocus').click()
    page.locator('#tab2d').click();page.locator('#sheetSelect').select_option('PROPOSED')
    page.wait_for_function("images.has('PROPOSED')&&images.get('PROPOSED').complete&&images.get('PROPOSED').naturalWidth>0")
    result['matching_2d_layout']=True
    page.screenshot(path=str(R/'pk-2d.png'),full_page=True)
    result['source_sheets']=len(page.evaluate("APP.DATA.sheets.filter(s=>s.status==='original')"))
    ctx2=browser.new_context();p2=ctx2.new_page();p2.goto((R/'vileya-project-pk.html').as_uri());p2.wait_for_function('window.APP&&APP.rendered>0');p2.locator('#importFile').set_input_files(saved);p2.wait_for_function('APP.state.notes.length===1')
    result['annotation_portable']=p2.evaluate("APP.state.notes[0].target.id")=='pk-I-A1'
    browser.close()
result['errors']=errors;result['http_requests']=network
assert not errors and not network
assert all(v is True for k,v in result.items() if isinstance(v,bool))
assert result['source_sheets']==38
(R/'browser-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False,indent=2))
