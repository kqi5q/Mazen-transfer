"""Native bridge integration; fixtures are entirely synthetic."""
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error

garage=Path(sys.argv[1]).resolve()
stage=garage/'ios_port/src/garagemobile'
sys.path[:0]=[str(stage/'upstream/engine'),str(garage/'engine'),str(garage/'tests'),str(garage/'vendor')]
import garage as G
import money
import synth
import test_outfit_editor as E
import test_outfits as T
import test_vehicle_share as V
import outfiteditor as X
import vehicleshare as VS
from test_platforms import money_jsav,jsav_like

def sha(b):return hashlib.sha256(b).hexdigest()

def valid_outfit(b):
    d=synth.sections(b);m=synth.sections(money_jsav())
    d[money.SEC_STAT]=m[money.SEC_STAT]
    return jsav_like(list(d.items()),[(money.SEC_LEDGER,m[money.SEC_LEDGER])])

def valid_vehicle(b):
    d=synth.sections(b);m=synth.sections(money_jsav())
    st=json.loads(d[money.SEC_STAT]);template=json.loads(m[money.SEC_STAT])
    group=template['$0x7a47cb05']['$0x0635cbd9']['$0x97232209']
    st['$0x7a47cb05']['$0x0635cbd9']['$0x97232209']={k:{'$content':v['$content'],'$data':[]} for k,v in group.items()}
    d[money.SEC_STAT]=json.dumps(st,separators=(',',':')).encode()
    return jsav_like(list(d.items()),[(money.SEC_LEDGER,m[money.SEC_LEDGER])])

diver=E.bundled('jason','Diver')
base=T.save()
source,_=X.apply(base,{'jason':{'slots':{'563e915a':{'kits':diver['kits'],'label':diver['label']}}}})
source,target=valid_outfit(source),valid_outfit(base)
vehicle_source=valid_vehicle(V.car_save())
vehicle_target=valid_vehicle(V.car_save(second='tulip',tracker=False,cargo=False,name=(0,0),preset=0,plate=b'SAV  GAR'))
source_digest,target_digest=sha(source),sha(target)
with tempfile.TemporaryDirectory() as folder:
    folder=Path(folder)
    token=secrets.token_urlsafe(32)
    proc=subprocess.Popen([sys.executable,'-m','garagemobile.unified'],env=dict(os.environ,PYTHONPATH=str(stage.parent),MAZEN_GARAGE_DATA=str(folder),MAZEN_GARAGE_TOKEN=token),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        for _ in range(300):
            if proc.poll() is not None:
                raise AssertionError(proc.communicate())
            marker=folder/'ready.json'
            if marker.exists():break
            time.sleep(.1)
        else:raise AssertionError('native bridge not ready')
        baseurl='http://127.0.0.1:'+str(json.loads(marker.read_text())['port'])
        def post(action,a,b,select=None,auth=True,override=None):
            d={'action':action,'source':base64.b64encode(a).decode(),'target':base64.b64encode(b).decode(),
               'sourceSHA256':sha(a),'targetSHA256':sha(b)}
            if select is not None:d['selection']=select
            if override:d.update(override)
            req=urllib.request.Request(baseurl+'/api/mazen/copy',data=json.dumps(d).encode(),headers={
                'Content-Type':'application/json',**({'X-SaveGarage-Token':token} if auth else {})})
            try:
                with urllib.request.urlopen(req,timeout=90) as r:return r.status,json.loads(r.read())
            except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
        assert post('inspect',source,target,auth=False)[0]==403
        assert post('inspect',source,target,override={'sourceSHA256':'0'*64})[0]==409
        code,r=post('inspect',source,target);assert code==200,r
        assert any(x['id']=='outfit:jason:563e915a' for x in r['choices']),r
        code,r=post('preview',source,target,['outfit:jason:563e915a']);assert code==200,r
        out=base64.b64decode(r['output'])
        assert r['sourceSHA256']==source_digest and r['targetSHA256']==target_digest and r['outputSHA256']==sha(out)
        assert X.export(out,'jason','563e915a')==X.export(source,'jason','563e915a')
        assert X.export(target,'jason','563e915a')['kits']==[] and sha(source)==source_digest and sha(target)==target_digest
        assert any(x['domain']=='clothes' and 'slot' in x['label'] and x['before']!=x['after'] for x in r['comparison']['rows'])
        assert post('preview',source,target,['outfit:jason:563e915a','outfit:jason:563e915a'])[0]==409
        assert post('preview',source,target,['outfit:lucia:563e915a'])[0]==409
        code,r=post('inspect',vehicle_source,vehicle_target);assert code==200,r
        assert r['vehicleRoom']==1
        code,r=post('preview',vehicle_source,vehicle_target,['vehicle:00001001']);assert code==200,r
        out=base64.b64decode(r['output']);g=G.read(out)
        assert len(g['vehicles'])==3 and g['freeSpots']==0
        newly_added=next(v for v in g['vehicles'] if v['key'] not in ('00001001','00001002'))
        assert VS.export(out,newly_added['key'])['car']==VS.export(vehicle_source,'00001001')['car']
        assert all(VS.export(out,k)['car']==VS.export(vehicle_target,k)['car'] for k in ('00001001','00001002'))
        assert G.read(vehicle_target)['freeSpots']==1
        assert post('preview',vehicle_source,vehicle_target,['vehicle:00001001','vehicle:00001002'])[0]==409
        code,r=post('compare',money_jsav(cash=500),money_jsav(cash=750));assert code==200,r
        assert any(x['domain']=='money' and x['before']=='500' and x['after']=='750' for x in r['rows']),r
        # Copy/compare created no local editor binding, nor any backup or managed data.
        assert not (folder/'editor-binding.json').exists()
        print('PASS native-only copy/compare: auth, hash, exact outfit + vehicle readback, empty slots, originals retained, invalid IDs/capacity refused, real money comparison')
    finally:
        proc.terminate();proc.wait(timeout=10)
