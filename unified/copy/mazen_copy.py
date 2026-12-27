"""Native-only, stateless copying and read-only comparison between two managed JSAV saves.
Every write is a dry-run using the pinned Save Garage engines. The Swift manager alone
commits a validated preview as a new immutable archive revision after confirmation.
"""
import base64
from collections import Counter
import hashlib
import re

import featurelib as fl
import money
import garage
import outfiteditor
import outfits
import vehicleshare
import savedit

CAP = 20
WHO = ('lucia','jason')
RECOGNISED = (money.SaveError, KeyError, TypeError, ValueError, IndexError, AttributeError)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def fail(code, detail=''):
    return fl.FeatureError(code, detail)

def _read(fn,b):
    try:
        return fn(b),None
    except RECOGNISED as e:
        return None,str(e)[:200]

def _outfit_read(b):
    return outfiteditor.read(b)

def _garage_read(b):
    g=garage.read(b)
    if g.get('problem'): raise fail(g['problem'])
    return g

def _summary_entry(id,title,detail,kind):
    return {'id':id,'title':title,'detail':detail,'kind':kind}

def inspect(source,target):
    choices=[]; warnings=[]
    sc, se=_read(_outfit_read,source); tc,te=_read(_outfit_read,target)
    garment_room={}
    if sc and tc:
        dest={c['key']:c for c in tc['characters']}
        for c in sc['characters']:
            who=c['key']
            dc=dest.get(who)
            if c.get('problem') or not dc or dc.get('problem'):
                warnings.append('Clothes ('+who+'): unsupported source or target layout')
                continue
            free=_vacant(dc)
            garment_room[who]=len(free)
            for i,s in enumerate(c['slots'],1):
                if not s.get('listed') or s.get('unknown') or not s.get('pieces') or not free:
                    continue
                title=s.get('labelName') or 'Outfit'
                choices.append(_summary_entry('outfit:'+who+':'+s['slot'],who.title()+' • '+title+' #'+str(i),
                               str(s['pieces'])+' pieces • destination '+str(len(free))+' free listed slots','outfit'))
    else:
        warnings.append('Clothes comparison/copy unavailable: '+(se or te or 'unsupported_layout'))
    sg,sge=_read(_garage_read,source); tg,tge=_read(_garage_read,target)
    car_room=0
    if sg and tg:
        car_room=len(_free_spots(tg))
        if car_room:
            for v in sg['vehicles']:
                k=v.get('key')
                if v.get('shareable') and v.get('spotId') and isinstance(k,str) and re.fullmatch(r'[a-f0-9]{8}',k):
                    # The real preview, not this catalogue list, decides whether a configuration is transferable.
                    choices.append(_summary_entry('vehicle:'+k,v.get('label') or v['model'],
                               'Parked vehicle • '+str(v.get('spotId'))+' • cargo stays in source','vehicle'))
    else:
        warnings.append('Vehicles comparison/copy unavailable: '+(sge or tge or 'unsupported_layout'))
    return {'choices':choices,'outfitRoom':garment_room,'vehicleRoom':car_room,'warnings':warnings,
            'comparison':compare(source,target,sc=sc,tc=tc,sg=sg,tg=tg)}

def _vacant(character):
    active=(character.get('current') or {}).get('slot')
    slots=character.get('slots',[])
    used=sum(not (s.get('empty') or s.get('leftover')) for s in slots)
    return [s['slot'] for s in slots if s.get('listed') and s.get('empty') and not s.get('unknown') and s['slot']!=active][:max(0,outfits.LIMIT-used)]

def _free_spots(g):
    n=max(0,g['maxVehicles']-len(g['vehicles']))
    return [s for s in g['spots'] if s.get('free') and not s.get('experimental') and not s.get('ambient') and not s.get('notInGame')][:n]

def _clothes_rows(c):
    for i,s in enumerate(c['slots'],1):
        if not s.get('listed'): continue
        # Actual garment/state pair sequence, not just item count; label/flag identity are also compared.
        comp=[(x.get('id'),x.get('state')) for x in s.get('kits',[])]
        sig=(tuple(comp),s.get('label'),s.get('flag'))
        yield (i,s,sig)

def compare(source,target,*,sc=None,tc=None,sg=None,tg=None):
    """Read-only semantic changes. No claim to compare unknown save fields."""
    rows=[]; unavailable=[]
    def row(domain,label,before,after):
        rows.append({'domain':domain,'label':label,'before':str(before),'after':str(after)})
    try:
        def cash(b):
            result={}
            for i in money.scan(b)['items']:
                key=(i.get('inv'),i.get('kind'))
                result[key]=result.get(key,0)+i.get('value',0)
            return result
        a,z=cash(source),cash(target)
        for k in sorted(set(a)|set(z),key=str):
            before,after=a.get(k,'—'),z.get(k,'—')
            if before!=after:
                who={0:'Lucia',1:'Jason'}.get(k[0],str(k[0]))
                row('money',who+' / '+str(k[1]),before,after)
        if a==z: row('money','Supported balances','Same','Same')
    except RECOGNISED:unavailable.append('Money')
    try:
        sc=sc or _outfit_read(source);tc=tc or _outfit_read(target)
        aa={c['key']:c for c in sc['characters']};zz={c['key']:c for c in tc['characters']}
        for who in WHO:
            a,z=aa[who],zz[who]
            if a.get('problem') or z.get('problem'):
                unavailable.append('Clothes / '+who);continue
            count0=len(a['owned']) if a.get('owned') is not None else None
            count1=len(z['owned']) if z.get('owned') is not None else None
            if count0 is not None and count1 is not None:
                row('clothes',who.title()+' / owned catalogued clothes',count0,count1)
            else:unavailable.append('Owned clothes / '+who)
            def label(s):
                return (s.get('labelName') or ('Empty' if s.get('empty') else 'Outfit'))+' • '+str(s.get('pieces',0))+' pieces'
            for (i,x,sig),(j,y,oth) in zip(_clothes_rows(a),_clothes_rows(z)):
                if i==j and sig!=oth:
                    # Equal piece count may hide a change of model or garment state.
                    row('clothes',who.title()+' / slot '+str(i)+' (garment or state changed)',label(x),label(y))
            cur_a=(a.get('current') or {}).get('kits',[])
            cur_z=(z.get('current') or {}).get('kits',[])
            if [(x.get('id'),x.get('state')) for x in cur_a]!=[(x.get('id'),x.get('state')) for x in cur_z]:
                row('clothes',who.title()+' / worn outfit (garments changed)',len(cur_a),len(cur_z))
    except RECOGNISED:unavailable.append('Clothes')
    try:
        sg=sg or _garage_read(source);tg=tg or _garage_read(target)
        a=Counter((v.get('label') or v.get('model') or '?') for v in sg['vehicles'])
        z=Counter((v.get('label') or v.get('model') or '?') for v in tg['vehicles'])
        row('vehicles','Vehicle count',len(sg['vehicles']),len(tg['vehicles']))
        row('vehicles','Free supported garage spots',len(_free_spots(sg)),len(_free_spots(tg)))
        for k in sorted(set(a)|set(z)):
            if a[k]!=z[k]:row('vehicles',k,a[k],z[k])
        # A matching named slot can contain a different model or part configuration, even with the same counts.
        aa={v.get('spotId'):v for v in sg['vehicles'] if v.get('spotId')}
        zz={v.get('spotId'):v for v in tg['vehicles'] if v.get('spotId')}
        for k in sorted(set(aa)&set(zz)):
            x,y=aa[k],zz[k]
            sig=lambda v:(v.get('model'),v.get('plate'),v.get('installedParts'),v.get('protection'),v.get('mods'),v.get('paintFinish'))
            if sig(x)!=sig(y):
                row('vehicles','Spot '+k+' / configuration changed',x.get('label') or x.get('model'),y.get('label') or y.get('model'))
    except RECOGNISED:unavailable.append('Vehicles')
    return {'rows':rows[:400],'unavailable':list(dict.fromkeys(unavailable)), 'scope':'Saved outfits, supported wardrobe counts, parked vehicles/models/configuration and parsed balances only'}

def preview(source,target,selection):
    if not isinstance(selection,list) or not 1<=len(selection)<=CAP or not all(isinstance(s,str) for s in selection) or len(set(selection))!=len(selection):
        raise fail('bad_request','Choose between 1 and '+str(CAP)+' entries')
    if source==target:
        # Byte-equal source and target can be different managed files, but every selected item is already identical.
        raise fail('same_save_content','The selected saves already have identical contents')
    out=target; summary=[]; warnings=[]; new_slots=[]
    chosen_outfits=[]; chosen_cars=[]
    for identifier in selection:
        parts=identifier.split(':')
        if len(parts)==3 and parts[0]=='outfit' and parts[1] in WHO and re.fullmatch(r'[a-f0-9]{8}',parts[2]):
            chosen_outfits.append((parts[1],parts[2]))
        elif len(parts)==2 and parts[0]=='vehicle' and re.fullmatch(r'[a-f0-9]{8}',parts[1]):
            chosen_cars.append(parts[1])
        else: raise fail('bad_request','Unknown copy selection')
    if chosen_outfits:
        src={c['key']:c for c in _outfit_read(source)['characters']}
        dst={c['key']:c for c in _outfit_read(target)['characters']}
        rooms={who:_vacant(dst[who]) for who in WHO}
        edit={}
        already={}
        for who,slot in chosen_outfits:
            if src[who].get('problem') or dst[who].get('problem'):
                raise fail('outfits_layout',who)
            entry=next((s for s in src[who]['slots'] if s['slot']==slot),None)
            if not entry or not entry.get('listed') or entry.get('unknown') or not entry.get('pieces'):
                raise fail('not_offered',who+' '+slot)
            exported=outfiteditor.export(source,who,slot)
            _,_,value=outfiteditor.from_export(exported)
            if who not in already:
                already[who]=[]
                for s in dst[who]['slots']:
                    if s.get('listed') and not s.get('unknown') and s.get('pieces'):
                        _,_,v=outfiteditor.from_export(outfiteditor.export(target,who,s['slot']))
                        already[who].append(v)
            if value in already[who]:
                warnings.append(who.title()+' '+(exported.get('labelName') or slot)+': identical outfit already in destination, skipped')
                continue
            if not rooms[who]:
                raise fail('no_free_outfit_slot',who+' has no compatible empty listed slot')
            spot=rooms[who].pop(0)
            edit.setdefault(who,{'slots':{}})['slots'][spot]=value
            already[who].append(value)
            new_slots.append((who,spot,value))
            summary.append(who.title()+' • '+(exported.get('labelName') or 'Outfit')+' • '+str(len(value['kits']))+' pieces → empty slot '+spot)
        if edit:
            checks=outfiteditor.check(out,edit)
            for who,slots in checks.items():
                for slot,problems in slots.items():
                    if problems:raise fail('outfit_not_verified',who+' '+slot+': '+', '.join(problems))
            out,_=savedit.apply(out,{'outfitEditor':edit})
            for who,slot,expected in new_slots:
                _,_,got=outfiteditor.from_export(outfiteditor.export(out,who,slot))
                if expected!=got:raise fail('verify_failed','outfit readback mismatch')
    if chosen_cars:
        sg,tg=_garage_read(source),_garage_read(out)
        free=_free_spots(tg)
        if len(chosen_cars)>len(free):raise fail('no_free_vehicle_spot','Selected '+str(len(chosen_cars))+' but only '+str(len(free))+' compatible spots')
        shared=[]; expected=[]
        for key,spot in zip(chosen_cars,free):
            v=next((v for v in sg['vehicles'] if v.get('key')==key and v.get('shareable') and v.get('spotId')),None)
            if not v:raise fail('share_not_parked',key)
            exported=vehicleshare.export(source,key)
            car=exported['car']
            checks=vehicleshare.catalogue_check(car)
            if checks.get('skipped'):raise fail('share_unsupported_parts',exported['label'])
            shared.append({'car':car,'spot':spot['id']})
            expected.append((spot['id'],car))
            summary.append(exported['label']+' → '+spot['label']+' / '+spot['id'])
            if exported.get('dropped'):
                warnings.append(exported['label']+': sharing omits tracker/non-spawnable markers and cargo; original stays untouched')
        old={v['key']:v for v in tg['vehicles'] if v.get('key')}
        out,_=savedit.apply(out,{'garage':{'shared':shared,'experimental':True}})
        after=_garage_read(out)
        for k,v in old.items():
            current=next((a for a in after['vehicles'] if a.get('key')==k),None)
            # Derived UI controls (move eligibility) can differ when another spot becomes occupied.
            # Check the underlying displayed record/configuration and rely on garage.apply's own byte-level add guards.
            stable=('model','key','guid','spotId','slotModel','plate','policeLook','policeVariant','installedParts',
                    'paintFinish','protection','trunk','condition','mods')
            if not current or any(current.get(k)!=v.get(k) for k in stable):
                raise fail('verify_failed','Existing vehicle changed')
        for spot,car in expected:
            current=next((v for v in after['vehicles'] if v.get('spotId')==spot),None)
            if not current or not current.get('key'):raise fail('verify_failed','Vehicle not found after write')
            got=vehicleshare.export(out,current['key'])['car']
            if got!=car:raise fail('verify_failed','Shared configuration did not round-trip exactly')
        warnings.append('Vehicles use experimental shared-configuration path. Cargo, original serials and tracker state are never copied. PS5 behavior unverified.')
    if not summary or out==target:raise fail('no_change','All selected entries already exist or no supported change')
    out=money.repad(out)
    return {'output':base64.b64encode(out).decode('ascii'),'sourceSHA256':digest(source),'targetSHA256':digest(target),'outputSHA256':digest(out),
            'summary':summary,'warnings':warnings,'comparison':compare(target,out)}

def endpoint(app,handler):
    """POST /api/mazen/copy, private native bridge only. No user path access, files, or editor session mutation."""
    import json
    import binascii
    handler._answered=False
    if not handler._native():
        return handler._send(403,{'error':'forbidden'})
    try:
        max_save=min(app.MAX_RECOVERY,32*1024*1024)
        n=int(handler.headers.get('Content-Length','0'))
        if not 0<n<=((max_save+2)//3)*8+32768:
            return handler._send(413,{'error':'copy_size_limit'})
        body=handler.rfile.read(n)
        if len(body)!=n:return handler._send(400,{'error':'incomplete'})
        request=json.loads(body)
        if not isinstance(request,dict) or set(request)-{'action','source','target','sourceSHA256','targetSHA256','selection'}:
            raise fail('bad_request')
        action=request.get('action')
        if action not in ('inspect','preview','compare'):raise fail('bad_request')
        source=base64.b64decode(request['source'],validate=True)
        target=base64.b64decode(request['target'],validate=True)
        if not 0<len(source)<=max_save or not 0<len(target)<=max_save:
            raise fail('copy_size_limit')
        if digest(source)!=request.get('sourceSHA256') or digest(target)!=request.get('targetSHA256'):
            raise fail('copy_hash_mismatch')
        app.validate_recovery(source);app.validate_recovery(target)
        if source[:8]!=target[:8]:raise fail('copy_incompatible_version')
        if action=='inspect':answer=inspect(source,target)
        elif action=='compare':answer=compare(source,target)
        else:
            answer=preview(source,target,request.get('selection'))
            app.validate_recovery(base64.b64decode(answer['output'],validate=True),template=target)
        return handler._send(200,answer)
    except app.Fail as e:
        return handler._send_fail(e)
    except money.SaveError as e:
        return handler._send(409,{'error':str(e),'detail':str(getattr(e,'detail','') or '')[:500]})
    except (ValueError,KeyError,TypeError,IndexError,RecursionError,binascii.Error):
        return handler._send(400,{'error':'copy_unsupported_layout'})
