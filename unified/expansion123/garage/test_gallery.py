"""Real upstream vehicleshare code + gallery persistence tests.
Usage: python test_gallery.py STAGE (overlay applied)
"""
import json, re, sys, tempfile
from pathlib import Path
stage=Path(sys.argv[1])
sys.path[:0]=[str(stage/'engine')]
import vehicleshare as vs
import featurelib as fl
import mazen_vehicle_gallery as vg
code=re.search(r"code: '(SGV2-[^']+)'",(stage/'ui/app.js').read_text()).group(1)
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'gallery.json'
    original=vs.read({'code':code})[0]
    row=vg.request(p,{'action':'save','code':code})['vehicles'][0]
    assert vs.read({'code':row['code']})[0]==original
    assert len(vg.request(p,{'action':'save','code':code})['vehicles'])==1
    backup=vg.request(p,{'action':'list'})['backup']
    assert set(backup)=={'format','vehicles'}
    assert set(backup['vehicles'][0])=={'code'}
    before=p.read_bytes()
    for obj in [{'format':vg.FORMAT,'vehicles':[{'code':'SGV2-garbage'}]},
                {'format':vg.FORMAT,'vehicles':[{'code':code,'account':'secret'}]}]:
        try: vg.request(p,{'action':'import','backup':json.dumps(obj)})
        except fl.FeatureError: pass
        else: raise AssertionError('invalid backup accepted')
        assert p.read_bytes()==before
    vg.request(p,{'action':'delete','id':row['id']})
    assert not vg.request(p,{'action':'list'})['vehicles']
    assert vg.request(p,{'action':'import','backup':json.dumps(backup)})['vehicles']==[row]
    p.write_bytes(b'corrupted')
    try: vg.request(p,{'action':'save','code':code})
    except fl.FeatureError: pass
    else: raise AssertionError('existing corrupt file overwritten')
    assert p.read_bytes()==b'corrupted'
print('PASS actual upstream code round-trip, deduplication, metadata/invalid-code refusal, delete/restore, corruption preservation')
