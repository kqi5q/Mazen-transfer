"""Synthetic Smart Tools regressions (no user save or PS5 required)."""
import pytest
import garage
import money
import mazen_smart_tools as M
import savedit
from test_garage_upgrades import _make_garage_save
from test_garage_moves import _with_parts
from test_money_cash import save as money_save
from test_consumables import save as consumable_save, state
import featurelib as fl

def garage_save():
    return _with_parts(_make_garage_save([{'model':'chavosxs','spot':0,'key':0x1001}]))

def test_garage_arabic_capacity_preserves_car():
    b=garage_save()
    before=garage.read(b)
    p=M.preview(b,'garage',{'query':'سيارات رياضية','count':40})
    assert p['changed'] and len(p['vehicles'])==before['freeSpots']==2
    assert len({x['spot'] for x in p['vehicles']})==2
    assert all(x['class'] in M.CATEGORIES['sports'] for x in p['vehicles'])
    out,_=savedit.apply(b,p['edits'])
    after=garage.read(out)
    assert len(after['vehicles'])==3 and after['freeSpots']==0
    assert next(x for x in after['vehicles'] if x['key']=='00001001')==before['vehicles'][0]
    assert not any(x.get('what')=='mission' for x in p['log'])
    assert garage.read(b)==before

def test_unknown_model_and_missing_aircraft():
    b=garage_save()
    with pytest.raises(fl.FeatureError):
        M.preview(b,'garage',{'models':['deadbeef']})
    assert not M.preview(b,'garage',{'query':'قطار وهمي غير موجود','count':2})['changed']
    assert not M.preview(b,'garage',{'category':'aircraft','count':1})['changed']

def test_max_cash_does_not_lower_and_preserves_other_values():
    b=money_save((5000,100))
    p=M.preview(b,'max',{'choices':['money']})
    assert p['changed'] and len(p['log'])==2
    after,_=savedit.apply(b,p['edits'])
    assert [i['value'] for i in money.scan(after)['items'] if i['kind']=='cash']==[20000,20000]
    # As a repeat against a newly opened edited save, max is an idempotent no-op.
    assert not M.preview(after,'max',{'choices':['money']})['changed']

def test_max_consumables_ammo_independent():
    b=consumable_save({}, {})
    p=M.preview(b,'max',{'choices':['ammo']})
    assert p['changed'] and 'consumables' not in p['edits']
    out,_=savedit.apply(b,p['edits'])
    assert state(out)==state(b)
    p=M.preview(b,'max',{'choices':['consumables']})
    out,_=savedit.apply(b,p['edits'])
    assert savedit.ammo(fl.Save(out).text(money.SEC_INV))==savedit.ammo(fl.Save(b).text(money.SEC_INV))

def test_ticket_is_one_use_and_binds_identity():
    b=money_save((5000,100))
    r=M.preview(b,'max',{'choices':['money']})
    t=M.make_ticket(r,'session','SARC0007',b,{})
    with pytest.raises(fl.FeatureError):
        M.consume_ticket(t,'session','SARC0001',b,{})
    t=M.make_ticket(r,'session','SARC0007',b,{})
    assert M.consume_ticket(t,'session','SARC0007',b,{})['edits']==r['edits']
    with pytest.raises(fl.FeatureError):
        M.consume_ticket(t,'session','SARC0007',b,{})
    t=M.make_ticket(r,'session','SARC0007',b,{})
    with pytest.raises(fl.FeatureError):
        M.consume_ticket(t,'session','SARC0007',b+b'0',{})

def test_reject_prior_same_category_not_overwrite():
    b=money_save((5000,100))
    p=M.preview(b,'max',{'choices':['money']})
    with pytest.raises(fl.FeatureError, match='smart_existing_edits'):
        M.preview(b,'max',{'choices':['money']},p['edits'])

def test_favorites_persist_and_explicit_delete(tmp_path):
    p=tmp_path/'favorites.json'
    a=M.favorite_request(p,{'action':'save','name':'Sport','request':{'models':['440851d8'],'category':'sports','count':1}})
    assert M.favorite_request(p,{'action':'list'})==a
    assert M.favorite_request(p,{'action':'delete','id':a['favorites'][0]['id']})=={'favorites':[]}
