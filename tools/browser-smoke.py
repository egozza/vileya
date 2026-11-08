"""Optional real-browser smoke check; requires playwright + Chromium."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[1]
results={}
with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    for name,rejected in [('vileya.html',False),('vileya-rejected-pk.html',True)]:
        ctx=b.new_context(viewport={'width':1440,'height':1000})
        page=ctx.new_page();errors=[];network=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
        page.goto((R/'build'/name).as_uri());page.wait_for_function('window.APP&&APP.rendered>0')
        assert page.evaluate("APP.DATA.sheets.filter(s=>s.status==='original').length")==38
        assert page.evaluate("ELS.filter(e=>visible(e)&&e.category==='hollow_core').length")== (17 if rejected else 0)
        if rejected:
            assert 'ОТКЛОНЁН' in page.locator('header').inner_text()
            assert not page.evaluate("ELS.some(e=>visible(e)&&e.id==='vileya-3d-0003')")
        else:
            assert page.evaluate("ELS.some(e=>visible(e)&&e.id==='vileya-3d-0003')")
        page.locator('#tab2d').click();page.locator('#sheetSelect').select_option('4')
        page.wait_for_function("images.has('4')&&images.get('4').complete&&images.get('4').naturalWidth>0")
        assert not errors and not network
        results[name]={'passed':True,'errors':errors,'network':network,'original_sheets':38,'rejected_banner':rejected}
        page.screenshot(path=str(R/'build'/('rejected-smoke.png' if rejected else 'baseline-smoke.png')))
        ctx.close()
    b.close()
(R/'build/browser-smoke.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print(json.dumps(results,ensure_ascii=False,indent=2))
