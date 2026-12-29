"""Actual HTTP service; synthetic garage save. Usage: python test_checkpoint.py STAGE [SOURCE_WITH_TESTS]"""
import os,sys,json,secrets,tempfile,threading,time,urllib.request,urllib.error
from pathlib import Path
stage=Path(sys.argv[1]).resolve(); source=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else stage
sys.path[:0]=[str(stage/'engine')]+[str(source/p) for p in ('engine','engine/workers','vendor','tests','ios_port/src')]
with tempfile.TemporaryDirectory() as td:
    token=secrets.token_urlsafe(32)
    os.environ.update(SAVEGARAGE_DATA=td,SAVEGARAGE_HOST='127.0.0.1',SAVEGARAGE_PORT='0',SAVEGARAGE_TOKEN=token,SAVEGARAGE_NO_BROWSER='1',SAVEGARAGE_DESKTOP='1',SAVEGARAGE_SHELL='ios/1.0')
    import app,garage,money,synth
    from test_platforms import money_jsav,jsav_like
    from test_garage_moves import _with_parts
    from test_garage_upgrades import _make_garage_save
    b=_with_parts(_make_garage_save([{'model':'chavosxs','spot':0,'key':0x1001}]))
    secs=synth.sections(b);mb=synth.sections(money_jsav())
    stats=json.loads(secs[money.SEC_STAT]);other=json.loads(mb[money.SEC_STAT]);stats['$0x7a47cb05']['$0x0635cbd9']['$0x97232209']={k:{'$content':v['$content'],'$data':[]} for k,v in other['$0x7a47cb05']['$0x0635cbd9']['$0x97232209'].items()}
    secs[money.SEC_STAT]=json.dumps(stats,separators=(',',':')).encode()
    raw=jsav_like(list(secs.items()),[(money.SEC_LEDGER,mb[money.SEC_LEDGER])])
    app.DATA.mkdir(parents=True,exist_ok=True);app.load_signin();app.keep_limits();app.open_decrypted('SARC0007',raw)
    initial=app.slot_bytes(app.STATE['slots'][0]);original=app.local_result(app.STATE['slots'][0]);session=app.STATE['session']
    srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.H);app.SRV['s']=srv
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    base=f'http://127.0.0.1:{srv.server_address[1]}'
    def api(path,body=None,raw=False):
        req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'X-SaveGarage-Token':token,'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=60) as r:
                data=r.read();return data if raw else json.loads(data)
        except urllib.error.HTTPError as e:return json.loads(e.read())
    def state():return api('/api/state')
    sel=state()['selectionId'];file=state()['slots'][0]['file']
    def patch(gar):
        r=api('/api/patch',{'file':file,'slot':file,'selectionId':sel,'garage':gar})
        assert r.get('job'),r
        for _ in range(300):
            s=state()
            if s['job']['status']!='running':break
            time.sleep(.05)
        assert s['job']['status']=='done',s['job']
        return s
    def get(): return api('/api/garage?file='+file)
    def exported():return api('/api/local-file?selectionId='+sel,raw=True)
    def reopen(s):
        req={'file':file,'selectionId':sel,'job':s['job']['id']}
        assert api('/api/mazen-garage-checkpoint',{**req,'selectionId':'wrong'})['error']=='selection_changed'
        assert api('/api/mazen-garage-checkpoint',{**req,'job':-1})['error']=='selection_changed'
        out=exported()
        new=api('/api/mazen-garage-checkpoint',req)
        assert new.get('selectionId')==sel,new
        assert new['slots'][0]['applied'] is None and new['slots'][0]['modified']
        assert exported()==out and app.slot_bytes(app.STATE['slots'][0])==out
        assert app.STATE['session']==session and original.read_bytes()==initial
        assert api('/api/mazen-garage-checkpoint',req)['error']=='no_change'
        return new
    try:
        first=get();sp=next(x['id'] for x in first['spots'] if x['free'] and not x.get('ambient'))
        granger='%08x'%(money.joaat('granger')&0xffffffff)
        s=patch({'experimental':True,'add':[{'model':granger,'police':True,'variant':'6af3c579','record':'donor','spot':sp}]})
        s=reopen(s)
        new=next(v for v in get()['vehicles'] if v['model']==granger)
        assert new['spotId']==sp and new['key'] and new['plateEdit'],new
        key=new['key']
        s=patch({'plates':[{'key':key,'from':new['plate'],'to':'KSA 501'}]})
        out=exported();new2=next(v for v in garage.read(out)['vehicles'] if v['key']==key)
        assert new2['plate'].replace(' ','')=='KSA501' and len(garage.read(out)['vehicles'])==2,new2
        rest=api('/api/restore',{'selectionId':sel,'slot':file})
        assert rest['slots'][0]['modified'] and rest['slots'][0]['mazenCheckpoint']
        assert len(garage.read(exported())['vehicles'])==2 and original.read_bytes()==initial
        target=next(v for v in get()['vehicles'] if v['key']=='00001001')
        model='%08x'%(money.joaat('comet7')&0xffffffff)
        s=patch({'experimental':True,'replace':[{'key':target['key'],'model':model}]})
        s=reopen(s)
        cars=get()['vehicles']
        assert any(v['model']==model and v['spotId']==target['spotId'] for v in cars),cars
        assert len(cars)==2 and any(v['key']==key for v in cars)
        assert not any(v['key']=='00001001' for v in cars)
        from garagemobile.local_resume import LocalResume
        resume=LocalResume(app); assert resume.capture()
        latest=exported(); app.close_decrypted(sel)
        assert resume.restore()
        assert app.local_result(app.STATE['slots'][0]).read_bytes()==latest
        assert original.read_bytes()==initial
        print('PASS HTTP add, checkpoint, editable saved record, restore checkpoint, replace, export, LocalResume, original preserved')
    finally:srv.shutdown();t.join()
