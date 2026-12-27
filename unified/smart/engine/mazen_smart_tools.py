# Save Garage - new MAZEN-ST experimental tools; GPL v3, see LICENSE and NOTICE.
"""Local-only Smart Garage and Smart Max plans. The existing engine remains the
single writer: preview is an actual dry-run, and committing uses job_patch's
atomic save. Never generate hash IDs, grant editions, delete cars, or edit missions.
"""
import copy
import hashlib
import json
import re
import secrets
import threading
import time
import unicodedata

import featurelib as fl
import garage
import money
import savedit

MAX_PICKS = 40
MAX_FIELDS = ('money', 'health', 'ammo', 'weapons', 'gold', 'consumables', 'garages', 'skills')
CATEGORIES = {
    'sports': ('Sports', 'Supercars', 'Muscle Cars'),
    'pickup': ('Pickups',),
    'offroad': ('Off-Road Vehicles', 'SUVs'),
    'bike': ('Bikes',),
    'quad': ('Other land vehicles', 'Off-Road Vehicles'),
    'armored': ('Military', 'SUVs', 'Emergency'),
    'aircraft': ('Aircraft',),
    'luxury': ('Supercars', 'Coupes', 'Sedans', 'SUVs'),
}
WORDS = {
    'sports': ('sport', 'sports', 'supercar', 'رياضي', 'رياضية', 'سبورت', 'سريعة', 'سرعة'),
    'pickup': ('pickup', 'pickups', 'بيك اب', 'بيك أب', 'بيكب', 'بيكاب'),
    'offroad': ('offroad', 'off road', 'suv', 'دفع رباعي', 'برية', 'وعرة'),
    'bike': ('bike', 'motorcycle', 'motorcycles', 'دراجة', 'دراجات', 'دبابات'),
    'quad': ('quad', 'atv', 'اربع كفرات', 'أربع كفرات', 'رباعية'),
    'armored': ('armored', 'armoured', 'armour', 'bulletproof', 'مدرع', 'مدرعة', 'مدرعات', 'مضادة للرصاص'),
    'aircraft': ('aircraft', 'plane', 'helicopter', 'طيران', 'طيارة', 'طائرة', 'طائرات', 'هليكوبتر'),
    'luxury': ('luxury', 'luxurious', 'فخم', 'فخمة', 'فاخرة'),
}
COLOR_WORDS = {'black': ('black', 'اسود', 'أسود', 'سوداء'), 'white': ('white', 'ابيض', 'أبيض', 'بيضاء'),
               'red': ('red', 'احمر', 'أحمر', 'حمراء'), 'blue': ('blue', 'ازرق', 'أزرق', 'زرقاء'),
               'silver': ('silver', 'فضي', 'فضية'), 'green': ('green', 'اخضر', 'أخضر', 'خضراء')}
_TX = re.compile(r'[a-z0-9\u0600-\u06ff]+', re.IGNORECASE)

def norm(x):
    return ' '.join(_TX.findall(unicodedata.normalize('NFKC', str(x)).lower()))

def contains(text, word):
    return (' ' + norm(word) + ' ') in (' ' + text + ' ')

def _request_error(detail=''):
    return fl.FeatureError('bad_request', detail)

def _bool(req, key):
    x = req.get(key, False)
    if not isinstance(x, bool):
        raise _request_error(key)
    return x

def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()

def _choose_category(query, category):
    if category != 'auto':
        return [category] if category != 'all' else []
    return [k for k, words in WORDS.items() if any(contains(query, w) for w in words)]

def _quad(c):
    # Only real catalogued quad models whose model/name contains explicit ATV/quad tokens.
    return any(w in norm(c['name'] + ' ' + c['label']) for w in ('quad', 'blazer', 'verus', 'dune atv'))

def _matches_category(c, cat):
    if cat == 'quad':
        return _quad(c)
    if cat == 'armored':
        return bool(c.get('donor', {}).get('protection')) or c['class'] == 'Military'
    return c['class'] in CATEGORIES[cat]

def _eligible(c, experimental):
    return bool(c.get('donor')) and not c['edition'] and not c['editionCar'] and not c['noRecord'] and not c['crashWarn'] and (
        (c['class'] == 'Aircraft' and experimental and c['callable']) or
        (not c['special'] and c['class'] in {'Sports','Supercars','Muscle Cars','Sedans','Coupes','SUVs','Pickups',
                                             'Bikes','Off-Road Vehicles','Other land vehicles','Military','Emergency','Vans','Trucks','Utility'}
         and (experimental or not (c['gameBuild'] or c['tag'] == 'garage_unseen')) and not c['callableExp']))

def catalog(b):
    g = garage.read(b)
    if g.get('problem'):
        raise fl.FeatureError(g['problem'])
    return {'capacity': g['maxVehicles'], 'used': len(g['vehicles']), 'free': g['freeSpots'],
            'spots': g['spots'], 'vehicles': g['vehicles'],
            'models': [{k: c[k] for k in ('model','label','name','class','tag','owned','donor','gameBuild','special','callable')}
                       | {'eligible': _eligible(c, False), 'experimentalEligible': _eligible(c, True)}
                       for c in g['catalogue'] if _eligible(c, True)]}

def _mods(c, performance, colour, rim_query):
    d = garage.mod_catalogue([c['model']])
    slots = d['models'].get(c['model'], [])
    selected, warnings = {}, []
    for sl in slots:
        key = sl['slot']
        options = [(w, d['names'].get(w, '')) for w in sl['options']]
        # Highest label-backed engine/transmission stage only. Avoid arbitrary boost/crash combinations.
        if performance and key in ('engine','transmission'):
            ranked = [(int(m.group(1)), w, label) for w, label in options if (m := re.search(r'(?:stage|level)\s+(\d+)', label, re.I))]
            if ranked:
                _, w, label = max(ranked)
                selected[key] = w
        if colour and key.startswith('respray_ext_'):
            ranked = [(w, label) for w, label in options if contains(norm(label), colour)]
            if ranked:
                selected[key] = ranked[0][0]
        if rim_query and key == 'rims':
            ranked = [(w, label) for w,label in options if rim_query in norm(label)]
            if ranked:
                selected[key] = ranked[0][0]
    if performance and not any(k in selected for k in ('engine','transmission')):
        warnings.append('No named performance stage for this model')
    if colour and not any(k.startswith('respray_ext_') for k in selected):
        warnings.append('No matching supported exterior part finish; original body colour retained')
    if rim_query and 'rims' not in selected:
        warnings.append('No matching supported rim')
    return selected, warnings

def garage_plan(b, req):
    if not isinstance(req, dict) or set(req) - {'query','category','count','property','experimental','rare','performance','protection','colour','rims','models'}:
        raise _request_error('garage parameters')
    query = req.get('query', '')
    rim_query = req.get('rims', '')
    if not isinstance(query, str) or len(query) > 240 or not isinstance(rim_query, str) or len(rim_query)>100:
        raise _request_error('query')
    q = norm(query); rim_query = norm(rim_query)
    cat = req.get('category', 'auto')
    if cat not in ('auto','all', *CATEGORIES):
        raise _request_error('category')
    cats = _choose_category(q, cat)
    exp = _bool(req,'experimental')
    rare, perf, protection = (_bool(req,k) for k in ('rare','performance','protection'))
    colour = req.get('colour','')
    if colour not in ('',*COLOR_WORDS):
        raise _request_error('colour')
    if not colour:
        colour = next((k for k, words in COLOR_WORDS.items() if any(contains(q,w) for w in words)), '')
    count = req.get('count', MAX_PICKS)
    if type(count) is not int or not 1 <= count <= MAX_PICKS:
        raise _request_error('count')
    g = garage.read(b)
    if g.get('problem'):
        raise fl.FeatureError(g['problem'])
    prop = req.get('property','')
    if not isinstance(prop,str) or (prop and not any(x['property']==prop for x in g['spots'])):
        raise _request_error('property')
    spots = [s for s in g['spots'] if s['free'] and not s['experimental'] and not s['ambient'] and not s['notInGame'] and (not prop or s['property']==prop)]
    room = max(0,min(len(spots), g['maxVehicles']-len(g['vehicles']),count))
    all_models = {c['model']: c for c in g['catalogue']}
    chosen = req.get('models', [])
    if not isinstance(chosen,list) or len(chosen)>MAX_PICKS or not all(isinstance(x,str) for x in chosen) or len(set(chosen)) != len(chosen):
        raise _request_error('models')
    if any(m not in all_models for m in chosen):
        raise _request_error('unknown model')
    exact = [c for c in g['catalogue'] if q and any(contains(q, x) for x in (c['label'],c['name']) if x)]
    known_generic = any(contains(q,w) for w in ('car','cars','vehicles','vehicle','سيارات','سيارة','مركبات','مركبة')) or bool(colour)
    if chosen:
        candidates = [all_models[m] for m in chosen]
    else:
        candidates = [c for c in g['catalogue'] if _eligible(c,exp) and not c['owned'] and
                      (any(_matches_category(c,k) for k in cats) if cats else (c in exact if q and not exact and not known_generic else True))]
        if exact and not cats:
            candidates = [c for c in exact if _eligible(c,exp) and not c['owned']]
        rare_models = {x['model'] for x in g['standouts'] if not x['called'] and not x['oversized'] and not x['crashWarn']}
        sport_order={'Sports':0,'Supercars':1,'Muscle Cars':2}
        candidates.sort(key=lambda c:(c not in exact, bool(rare and exp and c['model'] not in rare_models),
                                      c['gameBuild'], sport_order.get(c['class'],0) if 'sports' in cats else 0,
                                      bool(c['donor'].get('upgrades')), c['label'].casefold()))
        # Round-robin requested classes, rather than filling with the first class only.
        if cats and len(cats)>1:
            groups = [[c for c in candidates if _matches_category(c,k)] for k in cats]
            order = []
            while any(groups):
                for group in groups:
                    if group:
                        x=group.pop(0)
                        if x not in order: order.append(x)
            candidates=order
    warnings = []
    if rare and not exp:
        warnings.append('Rare/experimental builds require the explicit experimental option')
    if colour:
        warnings.append('Colour matching uses named supported exterior-part finishes only; full body respray is not exposed for new cars by this engine')
    if not room:
        return {}, [], ['No compatible free garage spot or vehicle limit reached']
    picked, rows = [], []
    # A road-car alias for call-only aircraft, never armed; disclose it explicitly.
    alias = next((c for c in g['catalogue'] if c['slotCar'] and _eligible(c,False) and not c['owned']), None)
    for c in candidates[:max(8,min(100,room*3))]:
        if len(picked)>=room:
            break
        if not _eligible(c,exp) or c['owned']:
            if chosen: warnings.append(c['label']+': owned or not safely supported')
            continue
        spot=spots[len(picked)]
        item={'model':c['model'],'spot':spot['id'],'record':'donor'}
        row={'model':c['model'],'label':c['label'],'class':c['class'],'spot':spot['id'],'location':spot['label'],
             'experimental':bool(c['gameBuild'] or c['tag']=='garage_unseen'), 'mods':{},'warnings':[]}
        if c['class']=='Aircraft':
            if not alias or not exp:
                warnings.append(c['label']+': no supported call alias')
                continue
            item['slotModel']=alias['model']
            row['warnings'].append('Call-only alias: '+alias['label']+'; crash risk; not a verified garage spawn')
            row['experimental']=True
        elif rare and exp:
            prop_row = next((p for p in g['properties'] if p['id']==spot['property']), {})
            so = next((x for x in g['standouts'] if x['model']==c['model'] and not x['called'] and not x['oversized'] and
                      not x['crashWarn'] and (prop_row.get('kind')=='garage' and prop_row.get('owned'))),None)
            if so:
                item['standout']=so['preset']
                row['label']=so['name']; row['experimental']=True
        if not any(k in item for k in ('standout','slotModel')):
            mods, missed = _mods(c,perf,colour,rim_query)
            if mods:
                item['mods']=mods
                row['mods']=mods
                row['experimental']=True
            row['warnings'].extend(missed)
        if protection and 'slotModel' not in item and c['class'] not in ('Bikes','Other land vehicles'):
            if exp:
                item['bulletproof']=True
                row['experimental']=True
            else:
                row['warnings'].append('Protection is experimental; enable explicitly to request it')
        # Reject or omit only the candidate that the existing engine cannot validate.
        trial = {'add': picked+[item], 'experimental':exp or bool(perf or colour or rim_query)}
        try:
            out, applied_log = garage.apply(b,trial)
            hit=next((v for v in applied_log if v.get('step')=='vehicle' and v.get('spot')==spot['id']),None)
            if not hit:
                raise fl.FeatureError('verify_failed')
            if item.get('bulletproof'):
                row['protectionRequested']=True
                row['warnings'].append('Engine accepted protection records; physical PS5 resistance not verified')
        except (money.SaveError,KeyError,TypeError,ValueError) as e:
            warnings.append(c['label']+': '+str(e)[:100])
            continue
        picked.append(item); rows.append(row)
    if not picked:
        warnings.append('No matching supported vehicles fit the selected slots. Existing vehicles are untouched.')
        return {},[],warnings
    final_bytes, _ = garage.apply(b,{'add':picked,'experimental':exp or bool(perf or colour or rim_query)})
    final=garage.read(final_bytes)
    for row in rows:
        v=next((v for v in final['vehicles'] if v.get('spotId')==row['spot']),None)
        if not v:
            raise fl.FeatureError('verify_failed','Vehicle slot missing')
        if row.get('protectionRequested'):
            row['protection']=v.get('protection') or []
            if not row['protection']:
                raise fl.FeatureError('verify_failed','Protection not found in stored record')
    if len(picked)<count:
        warnings.append('Only %d of %d requested vehicles fit or match; no existing car was removed' % (len(picked),count))
    return {'garage': {'add':picked,'experimental':exp or bool(perf or colour or rim_query)}},rows,warnings

def _edits_for_max(b, req):
    if not isinstance(req,dict) or set(req)-{'choices'}:
        raise _request_error('maximum parameters')
    chosen=req.get('choices', [])
    if not isinstance(chosen,list) or not chosen or any(not isinstance(k,str) or k not in MAX_FIELDS for k in chosen) or len(set(chosen))!=len(chosen):
        raise _request_error('choices')
    warnings, edits = [], {}
    # Existing over-limit amounts are not reduced. Never queue artificial pending pay, or add extra bank stacks.
    if 'money' in chosen:
        edits['money']=[{**{k:i[k] for k in ('inv','idx','value')}, **({'src':i['src']} if 'src' in i else {}),'newValue':i['max']}
                        for i in money.scan(b)['items'] if i['kind'] in ('cash','bank','savings','stash') and i.get('max',0)>i['value']]
    if 'health' in chosen:
        import world
        w=world.read(b)
        if w['health']<w['healthMax']:
            edits.setdefault('world',{})['health']=w['healthMax']
        if w['armour']<w['armourMax']:
            edits.setdefault('world',{})['armour']='full'
    if 'ammo' in chosen:
        import ammo
        edits['ammo']=[{**{k:i[k] for k in ('inv','idx','value')},'newValue':i['full']} for i in savedit.ammo(fl.Save(b).text(money.SEC_INV)) if i['full'] and i['value']<i['full']]
        missing={}
        for c in ammo.read(b)['characters']:
            if c['problem']:
                warnings.append(c['name']+': '+c['problem'])
            else:
                missing[c['key']]=[i['id'] for i in c['missing'] if not i['special'] and not i['nonLethal']]
        edits['missingAmmo']=missing
    if 'weapons' in chosen:
        import guns
        choices={}
        for c in guns.read(b)['characters']:
            if c['problem']:
                warnings.append(c['name']+': '+c['problem'])
            else:
                choices[c['key']]=[i['id'] for i in c['offered'] if not i.get('edition') and not i.get('story')]
        edits['guns']=choices
    if 'gold' in chosen:
        import items
        # Use exact named gold plating attachment, not synthetic or inferred gold hashes.
        held=items.read(b)
        rows=[]
        for c in held['characters']:
            who=c['key']
            if c['problem']: continue
            own=set(c['guns'])
            if edits.get('guns',{}).get(who):
                own.update(edits['guns'][who])
            for i in items.SHOWN_ITEMS:
                if i.get('t','').casefold()!='gold plating' or i['k'] not in ('finish','attachment') or items.WHO_CODE[who] not in i['c']:
                    continue
                for gun in i.get('g',[]):
                    if gun in own and i['id'] not in c['guns'].get(gun,{}).get('parts',[]):
                        rows.append({'owner':who,'item':i['id'],'gun':gun})
        edits['items']={'add':rows} if rows else {}
        if not rows: warnings.append('No missing gold plating compatible with owned or selected weapons')
    if 'consumables' in chosen:
        edits['consumables']={'lucia':'all','jason':'all'}
    if 'garages' in chosen:
        plan=garage.fill_plan(b)
        if plan['add']:
            edits['garage']={'add':plan['add'],'experimental':False}
        if plan['left']: warnings.append('%s catalogued vehicles left out by capacity' % plan['left'])
    if 'skills' in chosen:
        import player
        p=player.read(b)
        for c in p['characters']:
            if c.get('attributesProblem'):
                warnings.append(c['name']+': '+c['attributesProblem'])
                continue
            if c['skills'] is not None and all(v<=p['skillMax'] for v in c['skills']) and min(c['skills'])<p['skillMax']:
                edits.setdefault('world',{}).setdefault(c['key'],{})['skills']=p['skillMax']
            if c['meter'] is not None and c['meter']<p['meterFull']:
                edits.setdefault('world',{}).setdefault(c['key'],{})['meter']='full'
    return {k:v for k,v in edits.items() if v},[],warnings

def preview(b, mode, request, base=None):
    """Preview complete request against original bytes, preserving all earlier applied edits.
    A prior edit in same category is never arbitrarily overwritten; user must reopen the exported current save first.
    """
    base = copy.deepcopy(base or {})
    extra,rows,warnings = garage_plan(b,request) if mode=='garage' else _edits_for_max(b,request) if mode=='max' else (None,None,None)
    if extra is None:
        raise _request_error('unknown mode')
    overlap = [k for k in extra if base.get(k)]
    if overlap:
        raise fl.FeatureError('smart_existing_edits', ', '.join(overlap))
    if not extra:
        return {'edits':{},'vehicles':rows,'warnings':warnings,'log':[],'changed':False}
    # Check that any invariant in the original editor's prior recipe still holds.
    combined = {**base,**extra}
    new, log = savedit.apply(b,combined)
    fl.Save(new)
    # Explicitly show all logs including engine-derived stat/compendium effects; no hidden edits.
    prior, _ = savedit.apply(b,base) if base else (b,[])
    if new==prior:
        return {'edits':{},'vehicles':rows,'warnings':warnings+['No additional changes'], 'log':log,'changed':False}
    return {'edits':combined,'vehicles':rows,'warnings':warnings,'log':log,'changed':True,
            'beforeBytes':len(prior),'afterBytes':len(new),
            'beforeSHA256':hashlib.sha256(prior).hexdigest(),'afterSHA256':hashlib.sha256(new).hexdigest()}

# Expiring and selection-bound preview tickets, no save/export data cached.
_TICKETS = {}
_LOCK = threading.Lock()
def _prune():
    now=time.monotonic()
    for k,v in list(_TICKETS.items()):
        if now-v['time']>600:
            _TICKETS.pop(k,None)
    while len(_TICKETS)>=8:
        _TICKETS.pop(next(iter(_TICKETS)))

def make_ticket(result, selection, file, source, applied):
    if not result.get('changed'):
        return None
    with _LOCK:
        _prune()
        token=secrets.token_hex(24)
        _TICKETS[token]={'time':time.monotonic(),'selection':selection,'file':file,
                         'source':hashlib.sha256(source).hexdigest(),'applied':_digest(applied or {}),
                         'edits':copy.deepcopy(result['edits'])}
    return token

def consume_ticket(token, selection, file, source, applied):
    if not isinstance(token,str):
        raise _request_error('ticket')
    with _LOCK:
        _prune()
        item=_TICKETS.pop(token,None)
    if not item or item['selection']!=selection or item['file']!=file or item['source']!=hashlib.sha256(source).hexdigest() or item['applied']!=_digest(applied or {}):
        raise fl.FeatureError('selection_changed','Preview again; save or selection changed')
    return item

# Profile-local favorites are persisted in the app data directory across loopback port changes.
_FAVORITES_LOCK=threading.Lock()
def favorite_request(path, body):
    import os
    from pathlib import Path
    from tempfile import NamedTemporaryFile
    if not isinstance(body,dict) or body.get('action') not in ('list','save','delete'):
        raise _request_error('favorites action')
    path=Path(path)
    with _FAVORITES_LOCK:
        try:
            rows=json.loads(path.read_text('utf-8')) if path.exists() else []
        except (OSError,ValueError):
            raise fl.FeatureError('favorites_layout','Cannot read existing favorites; not overwritten')
        if not isinstance(rows,list) or len(rows)>25:
            raise fl.FeatureError('favorites_layout')
        action=body['action']
        if action=='list':
            return {'favorites':rows}
        if action=='delete':
            target=body.get('id')
            if not isinstance(target,str) or not any(r.get('id')==target for r in rows):
                raise _request_error('unknown favorite')
            rows=[r for r in rows if r['id']!=target]
        else:
            name,request=body.get('name'),body.get('request')
            if not isinstance(name,str) or not 1<=len(name.strip())<=80 or not isinstance(request,dict) or set(request)-{'query','category','count','property','experimental','rare','performance','protection','colour','rims','models'}:
                raise _request_error('favorite')
            models=request.get('models')
            if not isinstance(models,list) or not 1<=len(models)<=MAX_PICKS or not all(isinstance(m,str) and re.fullmatch(r'[0-9a-f]{8}',m) for m in models):
                raise _request_error('favorite models')
            if len(rows)>=25:
                raise fl.FeatureError('favorites_full','Delete a favorite first')
            # No save file, path, account, or owner metadata is stored.
            request={**request,'property':'','count':len(models)}
            raw=json.dumps(request,ensure_ascii=False)
            if len(raw)>4096:
                raise _request_error('favorite too large')
            rows.insert(0,{'id':secrets.token_hex(12),'name':name.strip(),'request':request})
        path.parent.mkdir(parents=True,exist_ok=True)
        temp=None
        try:
            with NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='.mazen-favorites-',delete=False) as f:
                temp=Path(f.name)
                json.dump(rows,f,ensure_ascii=False)
                f.flush();os.fsync(f.fileno())
            os.replace(temp,path)
        finally:
            if temp is not None:temp.unlink(missing_ok=True)
        return {'favorites':rows}
