"""Staged real local editor routes and phone UI on disposable synthetic saves.
Usage: python ios_port/tests/mazen_smart_http.py <staged-upstream-root> [--browser]
"""
import hashlib,json,os,secrets,sys,tempfile,threading,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
STAGE=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(STAGE/p) for p in ('engine','engine/workers','vendor')]+[str(ROOT/'engine'),str(ROOT/'tests')]

def run():
    with tempfile.TemporaryDirectory() as tmp:
        token=secrets.token_urlsafe(32)
        os.environ.update(SAVEGARAGE_DATA=tmp,SAVEGARAGE_HOST='127.0.0.1',SAVEGARAGE_PORT='0',SAVEGARAGE_TOKEN=token,SAVEGARAGE_NO_BROWSER='1',SAVEGARAGE_DESKTOP='1',SAVEGARAGE_SHELL='ios/1.0')
        import app,money,garage,synth
        from test_platforms import money_jsav,jsav_like
        from test_garage_moves import _with_parts
        from test_garage_upgrades import _make_garage_save
        assert Path(app.__file__).resolve().is_relative_to(STAGE),app.__file__
        app.DATA.mkdir(parents=True,exist_ok=True);app.load_signin();app.keep_limits()
        raw=money_jsav()
        app.open_decrypted('SARC0007',raw)
        srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.H);app.SRV['s']=srv
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{srv.server_address[1]}'
        def api(path,body=None,raw=False):
            req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'X-SaveGarage-Token':token,'Content-Type':'application/json'})
            try:
                with urllib.request.urlopen(req,timeout=90) as r:
                    b=r.read();return b if raw else json.loads(b)
            except urllib.error.HTTPError as e:return json.loads(e.read())
        def done():
            for _ in range(400):
                s=api('/api/state')
                if s['job']['status']!='running':break
                time.sleep(.1)
            assert s['job']['status']=='done',s['job']
        try:
            s=api('/api/state');sel=s['selectionId'];file=s['slots'][0]['file'];original=app.slot_bytes(app.STATE['slots'][0])
            request={'file':file,'selectionId':sel,'mode':'max','request':{'choices':['money']}}
            assert api('/api/mazen-smart/preview',{**request,'selectionId':'wrong'}).get('error')=='selection_changed'
            prior=app.JOB['id']
            p=api('/api/mazen-smart/preview',request)
            assert p.get('ticket') and p['changed'],p
            assert app.JOB['id']==prior and app.local_result(app.STATE['slots'][0]).read_bytes()==original
            result=api('/api/mazen-smart/apply',{'file':file,'selectionId':sel,'ticket':p['ticket']})
            assert result.get('job'),result
            done()
            out=api('/api/local-file?selectionId='+sel,raw=True)
            assert app.slot_bytes(app.STATE['slots'][0])==original
            assert next(x['value'] for x in money.scan(out)['items'] if x['kind']=='cash')==money.CASH_MAX
            assert api('/api/mazen-smart/apply',{'file':file,'selectionId':sel,'ticket':p['ticket']}).get('refused')=='selection_changed'
            assert api('/api/mazen-smart/preview',request).get('refused')=='smart_existing_edits'
            print('PASS local HTTP money preview/write/readback/never overwrite/replay/stale guards',flush=True)
            f=api('/api/mazen-smart/favorites',{'file':file,'selectionId':sel,'action':'save','name':'Sport','request':{'models':['440851d8'],'category':'sports'}})
            assert f['favorites'][0]['name']=='Sport',f
            app.close_decrypted(sel)
            b=_with_parts(_make_garage_save([{'model':'chavosxs','spot':0,'key':0x1001}]))
            secs=synth.sections(b);mb=synth.sections(money_jsav())
            stats=json.loads(secs[money.SEC_STAT]);other=json.loads(mb[money.SEC_STAT]);stats['$0x7a47cb05']['$0x0635cbd9']['$0x97232209']={k:{'$content':v['$content'],'$data':[]} for k,v in other['$0x7a47cb05']['$0x0635cbd9']['$0x97232209'].items()}
            secs[money.SEC_STAT]=json.dumps(stats,separators=(',',':')).encode()
            raw2=jsav_like(list(secs.items()),[(money.SEC_LEDGER,mb[money.SEC_LEDGER])])
            app.open_decrypted('SARC0001',raw2)
            s=api('/api/state');sel=s['selectionId'];file=s['slots'][0]['file']
            assert api('/api/mazen-smart/favorites',{'file':file,'selectionId':sel,'action':'list'})==f
            request={'file':file,'selectionId':sel,'mode':'garage','request':{'query':'سيارات رياضية','count':5}}
            p=api('/api/mazen-smart/preview',request)
            assert p.get('ticket') and len(p['vehicles'])==2,p
            assert garage.read(app.local_result(app.STATE['slots'][0]).read_bytes())['freeSpots']==2
            if '--browser' in sys.argv:
                from playwright.sync_api import sync_playwright,expect
                with sync_playwright() as pw:
                    kw={'executable_path':os.environ['CHROMIUM_EXE']} if os.environ.get('CHROMIUM_EXE') else {}
                    browser=pw.chromium.launch(headless=True,**kw)
                    page=browser.new_page(viewport={'width':393,'height':760},is_mobile=True,has_touch=True)
                    page.goto(base+'/?sg_token='+token,wait_until='domcontentloaded')
                    page.locator('#lang').select_option('ar')
                    page.locator('[data-mazen-tools="garage"]').click(timeout=30000)
                    expect(page.locator('#mt-room')).to_contain_text('2',timeout=30000)
                    page.locator('#mt-query').fill('سيارات رياضية')
                    page.locator('#mt-count').fill('5')
                    page.locator('#mt-preview').click()
                    expect(page.locator('#mt-apply')).to_be_enabled(timeout=60000)
                    assert page.locator('.mt-card').count()==2
                    assert page.locator('dialog.mazen-tools').evaluate('(d)=>d.scrollWidth<=innerWidth+1')
                    page.locator('#mt-apply').click()
                    expect(page.locator('dialog.mazen-tools')).to_have_count(0,timeout=30000)
                    # Wait for the actual successful server-side checkpoint;
                    # a saved structural edit must become the baseline.
                    page.wait_for_function("async()=>{const r=await fetch('/api/state',{headers:{'X-SaveGarage-Token':"+json.dumps(token)+"}});const st=await r.json();return st.slots?.[0]?.mazenCheckpoint===true && !document.querySelector('dialog[open]');}",timeout=30000)
                    saved=page.locator('#pending .pending-fold')
                    expect(saved).to_be_visible(timeout=30000)
                    expect(page.locator('#pending [data-act="local-export"]')).to_be_visible()
                    expect(page.locator('#pending [data-act="local-return"]')).to_have_count(0)
                    saved.click()
                    expect(saved).to_have_attribute('aria-expanded','false')
                    expect(page.locator('#pending [data-act="local-export"]')).to_have_count(0)
                    saved.click()
                    expect(saved).to_have_attribute('aria-expanded','true')
                    expect(page.locator('#pending [data-act="local-export"]')).to_be_visible()
                    print('PASS local saved-result collapse/expand and export retained')
                    browser.close()
                    print('PASS real staged browser Arabic mobile Smart Garage preview and explicit apply',flush=True)
            else:
                result=api('/api/mazen-smart/apply',{'file':file,'selectionId':sel,'ticket':p['ticket']})
                assert result.get('job'),result
            done()
            out=api('/api/local-file?selectionId='+sel,raw=True)
            assert garage.read(out)['freeSpots']==0 and len(garage.read(out)['vehicles'])==3
            assert garage.read(raw2)['freeSpots']==2
            if '--browser' in sys.argv:
                assert app.STATE['slots'][0].get('mazenCheckpoint') and garage.read(app.slot_bytes(app.STATE['slots'][0]))['freeSpots']==0
            else:
                assert garage.read(app.slot_bytes(app.STATE['slots'][0]))['freeSpots']==2
            print('PASS Smart Garage HTTP capacity/readback/remaining car/original unchanged/favorite across selection',flush=True)
        finally:srv.shutdown();thread.join()
if __name__=='__main__':run()
