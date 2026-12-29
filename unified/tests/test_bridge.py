"""Synthetic regression of embedded server, managed identity, edit/export/restart."""
import json,os,secrets,subprocess,sys,tempfile,time,uuid,urllib.request,urllib.error
from pathlib import Path
garage=Path(sys.argv[1]).resolve()
package=garage/'ios_port/src'
with tempfile.TemporaryDirectory() as td:
    root=Path(td); fixtures=root/'fixtures';fixtures.mkdir()
    env=dict(os.environ,PYTHONPATH=os.pathsep.join(str(garage/p) for p in ('engine','vendor','tests')))
    subprocess.run([sys.executable,str(garage/'ios_port/tests/make_simulator_fixtures.py'),str(fixtures)],env=env,check=True)
    sys.path[:0]=[str(garage/p) for p in ('engine','vendor','tests')]
    import money
    raw=(fixtures/'simulator_fixture.bin').read_bytes()
    expected=(fixtures/'simulator_expected.bin').read_bytes()
    data=root/'server';data.mkdir()
    token=secrets.token_urlsafe(32);bid=str(uuid.uuid4())
    def start():
        (data/'ready.json').unlink(missing_ok=True)
        proc=subprocess.Popen([sys.executable,'-m','garagemobile.unified'],env=dict(os.environ,PYTHONPATH=str(package),MAZEN_GARAGE_DATA=str(data),MAZEN_GARAGE_TOKEN=token),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for _ in range(300):
            if proc.poll() is not None:
                print(proc.communicate());raise AssertionError('server failed')
            if (data/'ready.json').exists():
                return proc,'http://127.0.0.1:'+str(json.loads((data/'ready.json').read_text())['port'])
            time.sleep(.1)
        proc.terminate();raise AssertionError('no readiness marker')
    def req(path,body=None,auth=True,json_body=False):
        payload=json.dumps(body).encode() if json_body else body
        headers={'Content-Type':'application/json' if json_body else 'application/octet-stream'}
        if auth:headers['X-SaveGarage-Token']=token
        request=urllib.request.Request(base+path,data=payload,headers=headers)
        try:
            with urllib.request.urlopen(request,timeout=60) as response:return response.status,response.read()
        except urllib.error.HTTPError as e:return e.code,e.read()
    def j(path,body=None):
        code,result=req(path,body,json_body=body is not None)
        assert code==200,(path,code,result)
        return json.loads(result)
    proc,base=start()
    try:
        assert req('/api/local-garlic-backups',auth=False)[0]==403
        assert j('/api/local-garlic-backups')=={'available':False}
        for forbidden in ('/api/local-garlic-backups/upload','/api/local-garlic-backups/restore','/api/velocity/settings'):
            assert req(forbidden,b'{}')[0]==403
        assert req('/api/mazen/open?name=SARC0007&binding='+bid,raw,auth=False)[0]==403
        assert req('/api/mazen/open?name=../SARC0007&binding='+bid,raw)[0]==400
        code,res=req('/api/mazen/open?name=SARC0007&binding='+bid,raw)
        assert code==200,res
        assert req('/api/mazen/export?binding='+bid)==(200,b'')
        assert req('/api/mazen/export?binding='+str(uuid.uuid4()))[0]==409
        st=j('/api/state');cash=next(x for x in money.scan(raw)['items'] if x['kind']=='cash')
        job=j('/api/patch',{'slot':st['slots'][0]['file'],'selectionId':st['selectionId'],'money':[{'inv':cash['inv'],'idx':cash['idx'],'value':500,'newValue':750}]})
        for _ in range(300):
            st=j('/api/state')
            if st['job']['status']!='running':break
            time.sleep(.1)
        assert st['job']['status']=='done',st['job']
        assert req('/api/mazen/export?binding='+bid)==(200,expected)
        assert req('/api/mazen/open?name=SARC0001&binding='+str(uuid.uuid4()),raw)[0]==409
    finally:proc.terminate();proc.wait(timeout=10)
    proc,base=start()
    try:
        assert req('/api/mazen/export?binding='+bid)==(200,expected)
        assert req('/api/mazen/close',b'{}')[0]==200
        assert req('/api/mazen/export?binding='+bid)[0]==409
        new=str(uuid.uuid4())
        assert req('/api/mazen/open?name=SARC0001&binding='+new,raw)[0]==200
        assert req('/api/mazen/export?binding='+new)==(200,b'')
        print('PASS: auth, path validation, exact exported bytes, restart recovery, close, isolated new selection')
    finally:proc.terminate();proc.wait(timeout=10)
