"""Regression using the actual bundled editor with a synthetic save, no live PS5."""
import os,sys,secrets,tempfile,threading,json,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
STAGE=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(STAGE/p) for p in ('engine','engine/workers','vendor')]
def run():
    with tempfile.TemporaryDirectory() as tmp:
        token=secrets.token_urlsafe(32)
        os.environ.update(SAVEGARAGE_DATA=tmp,SAVEGARAGE_HOST='127.0.0.1',SAVEGARAGE_PORT='0',SAVEGARAGE_TOKEN=token,SAVEGARAGE_NO_BROWSER='1',SAVEGARAGE_DESKTOP='1',SAVEGARAGE_SHELL='ios/1.0')
        import app,garage,money,synth
        from test_garage_moves import _with_parts
        from test_garage_upgrades import _make_garage_save
        from test_platforms import money_jsav,jsav_like
        b=_with_parts(_make_garage_save([{'model':'chavosxs','spot':0,'key':0x1001}]))
        secs=synth.sections(b);mb=synth.sections(money_jsav())
        stats=json.loads(secs[money.SEC_STAT]);other=json.loads(mb[money.SEC_STAT])
        stats['$0x7a47cb05']['$0x0635cbd9']['$0x97232209']={k:{'$content':v['$content'],'$data':[]} for k,v in other['$0x7a47cb05']['$0x0635cbd9']['$0x97232209'].items()}
        secs[money.SEC_STAT]=json.dumps(stats,separators=(',',':')).encode()
        raw=jsav_like(list(secs.items()),[(money.SEC_LEDGER,mb[money.SEC_LEDGER])])
        app.DATA.mkdir(parents=True,exist_ok=True);app.load_signin();app.keep_limits()
        app.open_decrypted('SARC0007',raw)
        srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.H);app.SRV['s']=srv
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as pw:
                kw={'executable_path':os.environ['CHROMIUM_EXE']} if os.environ.get('CHROMIUM_EXE') else {}
                browser=pw.chromium.launch(headless=True,**kw)
                for w,h in [(393,660),(320,540),(430,760),(844,320)]:
                    page=browser.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)
                    page.goto(f'http://127.0.0.1:{srv.server_address[1]}/?sg_token={token}',wait_until='domcontentloaded')
                    page.locator('#lang').select_option('ar')
                    # Reach the actual Garage and Studio through shipped controls.
                    page.locator('[data-act="tab"][data-tab="garage"], [data-act="section"][data-section="garage"]').first.click(timeout=12000)
                    page.locator('[data-act="ga-sub"][data-sub="merge"]').first.click(timeout=12000)
                    if page.locator('.st').count()==0:
                        page.locator('[data-act="st-enter"]').first.click(timeout=20000)
                    expect(page.locator('.st')).to_be_visible(timeout=20000)
                    expect(page.locator('.st-tips')).to_have_count(0)
                    page.locator('.st [data-act="st-tips"]').click()
                    expect(page.locator('.st-tips')).to_be_visible()
                    page.locator('.st [data-act="st-tips-ok"]').click()
                    expect(page.locator('.st-tips')).to_have_count(0)
                    page.locator('.st [data-act="st-cat"][data-cat="body"]').click()
                    expect(page.locator('.st .st-list')).to_be_visible(timeout=20000)
                    sizes=page.locator('.st').evaluate("""s => {
                        const panel=s.querySelector('.st-panel'), view=s.querySelector('.st-view'), list=s.querySelector('.st-list');
                        const top=s.querySelector('.st-top'), strip=s.querySelector('.st-strip'), stage=s.querySelector('.st-stage'), cams=s.querySelector('.st-cams');
                        const b=e=>e.getBoundingClientRect();
                        return {w:innerWidth,h:innerHeight,viewW:b(view).width,viewH:b(view).height,panelW:b(panel).width,panelH:b(panel).height,
                          panelScroll:panel.scrollHeight, panelClient:panel.clientHeight,listH:b(list).height,railH:b(s.querySelector('.st-rail')).height,
                          stageH:b(stage).height,stageBottom:b(stage).bottom,camsTop:b(cams).top,
                          rootWidth:s.scrollWidth,topWidth:top.scrollWidth,topClient:top.clientWidth,stripW:b(strip).width,
                          allButtons:[...top.querySelectorAll('button')].filter(e=>e.getBoundingClientRect().width>0).every(e=>b(e).left>=b(top).left-1&&b(e).right<=b(top).right+1)};
                    }""")
                    print(f'{w}x{h}',sizes,flush=True)
                    assert sizes['rootWidth']<=w+1 and sizes['topWidth']<=sizes['topClient']+1 and sizes['allButtons'],sizes
                    assert sizes['stageH']>65 and sizes['listH']>0 and sizes['panelH']>100 and sizes['stageBottom']<=sizes['camsTop']+2,sizes
                    if w>h: assert .43<=sizes['viewW']/(sizes['viewW']+sizes['panelW'])<=.49,sizes
                    else: assert .40<=sizes['viewH']/(sizes['viewH']+sizes['panelH'])<=.48,sizes
                    # Every part row must be reachable including the last one, not clipped by the categories/search.
                    last=page.locator('.st .st-list').locator('button, h4, p').last
                    last.scroll_into_view_if_needed()
                    assert last.evaluate("(e)=>{const p=e.closest('.st-panel').getBoundingClientRect(),r=e.getBoundingClientRect();return r.bottom<=p.bottom+1&&r.top>=p.top-1;}"),sizes
                    if os.environ.get('STUDIO_SCREENSHOTS'):
                        page.locator('.st-panel').evaluate('(e)=>e.scrollTop=0')
                        page.screenshot(path=str(Path(os.environ['STUDIO_SCREENSHOTS'])/f'studio-{w}x{h}.png'))
                    option_nav=page.locator('.st .st-list button[data-act="st-open"], .st .st-list button[data-act="st-chopen"]').first
                    option_nav.scroll_into_view_if_needed()
                    option_nav.click()
                    choice=page.locator('.st .st-list .st-opt').last
                    expect(choice).to_be_visible(timeout=20000)
                    choice.scroll_into_view_if_needed()
                    assert choice.evaluate("(e)=>{const p=e.closest('.st-panel').getBoundingClientRect(),r=e.getBoundingClientRect();return r.bottom<=p.bottom+1&&r.top>=p.top-1;}"),sizes
                    # New clean preview and read-only option comparison.
                    page.locator('[data-act="st-mazen-clean"]').click()
                    expect(page.locator('.st')).to_have_attribute('data-mazen-clean','true')
                    expect(page.locator('.st-panel')).to_be_hidden()
                    page.locator('[data-act="st-mazen-clean"]').click()
                    expect(page.locator('.st-panel')).to_be_visible()
                    page.locator('[data-act="st-mazen-compare"]').click()
                    expect(page.locator('.mazen-compare-dialog')).to_be_visible()
                    page.locator('.mazen-compare-dialog button').click()
                    expect(page.locator('.mazen-compare-dialog')).to_have_count(0)
                    page.close()
                browser.close()
            assert app.slot_bytes(app.STATE['slots'][0])==raw
            print('PASS actual staged Car Editor Studio mobile layout, all 4 sizes and original unchanged',flush=True)
        finally: srv.shutdown();thread.join()
if __name__=='__main__':run()

