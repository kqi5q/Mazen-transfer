"""Exercise actual installed endpoints, auth and DATA persistence using two server ports."""
import importlib.util,json,os,pathlib,sys,tempfile,threading,urllib.request,urllib.error
from http.server import ThreadingHTTPServer
root=pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    os.environ['SAVEGARAGE_DATA']=tmp
    os.environ['SAVEGARAGE_TOKEN']='a'*32
    sys.path.insert(0,str(root/'engine'))
    import app
    import wardrobe_taste as taste
    def start():
        server=ThreadingHTTPServer(('127.0.0.1',0),app.H)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        return server
    def req(s,body=None,auth=True):
        url='http://127.0.0.1:%d/api/local-wardrobe-taste'%s.server_address[1]
        h={'Content-Type':'application/json'}
        if auth:h['X-SaveGarage-Token']='a'*32
        r=urllib.request.Request(url,json.dumps(body).encode() if body is not None else None,h)
        try:
            with urllib.request.urlopen(r,timeout=3) as res:return res.status,json.load(res)
        except urllib.error.HTTPError as e:
            return e.code,json.load(e)
    a=start()
    try:
        assert req(a,auth=False)[0]==403
        assert req(a,{'action':'enable','enabled':True},auth=False)[0]==403
        assert req(a)==(200,taste.blank())
        assert req(a,{'action':'enable','enabled':True})[1]['enabled']
        assert req(a,{'action':'learn','colors':['black'],'style':'tactical'})[1]['colors']=={'black':1}
        assert req(a,{'action':'learn','colors':['invalid'],'style':'tactical'})[0]==409
        assert req(a,{'action':'import','profile':{'account':'private'}})[0]==409
        p=pathlib.Path(tmp)/taste.NAME
        original=p.read_bytes()
        b=start()
        try:
            assert b.server_address[1]!=a.server_address[1]
            assert req(b)[1]['colors']=={'black':1}
            assert req(b,{'action':'enable','enabled':False})[1]['enabled'] is False
            assert req(b,{'action':'learn','colors':['blue'],'style':'casual'})[1]['colors']=={'black':1}
            assert req(b,{'action':'reset'})[1]==taste.blank()
            corrupt=b'bad\x00data';p.write_bytes(corrupt)
            assert req(b)[0]==409 and req(b,{'action':'enable','enabled':True})[0]==409
            assert p.read_bytes()==corrupt
            assert req(b,{'action':'reset'})==(200,taste.blank())
            assert any(x.read_bytes()==corrupt for x in pathlib.Path(tmp).glob(taste.NAME+'.corrupt-*'))
            print('actual authenticated HTTP endpoints passed across different ports; strict data, opt-out, corruption preservation')
        finally:b.shutdown();b.server_close()
    finally:a.shutdown();a.server_close()
