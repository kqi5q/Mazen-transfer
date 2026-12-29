"""Actual local HTTP handler, synthetic slot state (gallery itself never reads/writes save bytes)."""
import os,tempfile,threading,secrets,urllib.request,urllib.error,re,json,sys
from pathlib import Path
stage=Path(sys.argv[1])
sys.path[:0]=[str(stage/p) for p in ('engine','engine/workers','vendor')]
with tempfile.TemporaryDirectory() as td:
    token=secrets.token_urlsafe(32)
    os.environ.update(SAVEGARAGE_DATA=td,SAVEGARAGE_HOST='127.0.0.1',SAVEGARAGE_PORT='0',SAVEGARAGE_TOKEN=token,SAVEGARAGE_NO_BROWSER='1',SAVEGARAGE_DESKTOP='1',SAVEGARAGE_SHELL='ios/1.0')
    import app
    app.STATE.update(session=td, localEdit=True, xboxCloudSession=False, selectionId='fixture', slots=[{'file':'SARC0007'}])
    srv=app.ThreadingHTTPServer(('127.0.0.1',0),app.H)
    app.SRV['s']=srv
    t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    def req(body):
        q=urllib.request.Request(f'http://127.0.0.1:{srv.server_address[1]}/api/mazen-vehicle-gallery',data=json.dumps(body).encode(),headers={'X-SaveGarage-Token':token,'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(q,timeout=15) as r: return json.loads(r.read())
        except urllib.error.HTTPError as e: return json.loads(e.read())
    try:
        code=re.search(r"code: '(SGV2-[^']+)'",(stage/'ui/app.js').read_text()).group(1)
        b={'file':'SARC0007','selectionId':'fixture','action':'save','code':code}
        assert req({**b,'selectionId':'wrong'})['error']=='selection_changed'
        r=req(b); assert len(r['vehicles'])==1
        assert req({**b,'action':'list'})['vehicles']==r['vehicles']
        assert req({**b,'file':'wrong'})['error']=='bad_slot'
        assert app.JOB['status']=='idle'
        print('PASS actual local HTTP route: save, list, selection and slot guards, no save job')
    finally:srv.shutdown();t.join()
