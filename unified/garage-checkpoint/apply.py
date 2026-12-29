#!/usr/bin/env python3
import sys
from pathlib import Path
root=Path(sys.argv[1]); ui=root/'ui/app.js'; engine=root/'engine/app.py'
js=ui.read_text(); py=engine.read_text()
def rep(src,a,b):
    if src.count(a)!=1: raise RuntimeError(f'anchor count {src.count(a)}: {a[:120]}')
    return src.replace(a,b,1)
py=rep(py,"def local_result(slot):",'''def mazen_garage_checkpoint(body):
    """Reopen a structural garage edit without moving binding or overwriting original."""
    import hashlib
    with LOCK:
        if not SHELL.startswith('ios/') or not STATE.get('localEdit') or STATE.get('xboxCloudSession') or STATE.get('platform') or STATE.get('encrypted'):
            raise Fail('selection_changed')
        if JOB['status'] == 'running':
            raise Fail('busy')
        slots = STATE.get('slots') or []
        if len(slots) != 1 or body.get('selectionId') != STATE.get('selectionId') or body.get('file') != slots[0]['file']:
            raise Fail('selection_changed')
        slot = slots[0]
        applied = (slot.get('applied') or {}).get('garage') or {}
        if not slot.get('modified') or not any(applied.get(k) for k in ('add','replace','shared')):
            raise Fail('no_change')
        if JOB.get('kind') != 'patch' or JOB.get('status') != 'done' or body.get('job') != JOB.get('id') or slot['file'] not in (JOB.get('slotFiles') or []):
            raise Fail('selection_changed')
        sess = Path(STATE['session'])
        output = sess / 'edited' / slot['inner']
        if output.is_symlink() or not output.is_file():
            raise Fail('invalid_recovery_file')
        data = output.read_bytes()
        validate_recovery(data, slot_bytes(slot))
        import garage
        got = garage.read(data)
        if got.get('problem') or not isinstance(got.get('vehicles'), list):
            raise Fail('invalid_recovery_file')
        digest = hashlib.sha256(data).hexdigest()
        folder = sess / 'mazen-checkpoints' / (digest + '-' + secrets.token_hex(4)) / slot['file']
        folder.mkdir(parents=True)
        write_whole(folder / slot['inner'], data, sync=True)
        reopened = read_slot(slot['file'], folder, standalone=True)
        if (folder / slot['inner']).read_bytes() != data:
            raise Fail('invalid_recovery_file')
        reopened.update(subtitle=slot.get('subtitle'), savedAt=slot.get('savedAt'),
                        revision='mazen-' + digest, modified=True, applied=None,
                        changes=slot.get('changes') or [], mazenCheckpoint=True)
        STATE['slots'][0] = reopened
        CACHE.clear()
    return public_state()


def local_result(slot):''')
py=rep(py,"if path not in ('/api/mazen-vehicle-gallery',", "if path not in ('/api/mazen-garage-checkpoint', '/api/mazen-vehicle-gallery',")
py=rep(py,"                if path == '/api/restore':\n                    with LOCK:","                if path == '/api/mazen-garage-checkpoint':\n                    return self._send(200, mazen_garage_checkpoint(body))\n                if path == '/api/restore':\n                    with LOCK:")
py=rep(py,"                        (Path(STATE['session']) / 'edited' / sl['inner']).unlink(missing_ok=True)\n                        sl.update(modified=False, applied=None, changes=[])","""                        out = Path(STATE['session']) / 'edited' / sl['inner']
                        if sl.get('mazenCheckpoint'):
                            write_whole(out, slot_bytes(sl), sync=True)
                            sl.update(modified=True, applied=None, changes=[])
                        else:
                            out.unlink(missing_ok=True)
                            sl.update(modified=False, applied=None, changes=[])""")
js=rep(js,"    safely('drafts', () => dkState(st));\n  }","    safely('drafts', () => dkState(st));\n    safely('garage checkpoint', () => mazenReopenSavedCars(st));\n  }")
js=rep(js,"  function safely(what, fn) {",'''  function mazenGarageCheckpointReady(st, s) {
    const g = s?.applied?.garage;
    return !!(st?.shell?.startsWith('ios/') && st.localEdit && !st.platform && !st.encrypted
      && !st.xboxCloudSession && st.slots?.length === 1 && s?.modified && !running()
      && st.job?.kind === 'patch' && st.job.status === 'done'
      && g && ['add','replace','shared'].some(k=>g[k]?.length)
      && S.drafts[s.file] && !dirty(s));
  }
  function mazenReopenSavedCars(st, manual=false) {
    const s=slotOf(S.slot);
    if (!mazenGarageCheckpointReady(st,s) || S.mazenCheckpointBusy || document.querySelector('dialog[open]') || document.hidden) return;
    const key=JSON.stringify([st.selectionId,s.file,st.job.id]);
    if (!manual && S.mazenCheckpointAttempt === key) return;
    S.mazenCheckpointAttempt=key;
    S.mazenCheckpointBusy=true;
    const d=document.createElement('dialog'); d.className='dialog'; d.setAttribute('aria-label','Loading saved vehicles');
    d.innerHTML='<div class="dialog-box"><p role="status">'+esc(T('Loading saved vehicles…'))+'</p></div>';
    d.addEventListener('cancel',e=>e.preventDefault());
    document.body.append(d);
    try {d.showModal();} catch {d.remove();S.mazenCheckpointBusy=false;return;}
    api('/api/mazen-garage-checkpoint',{selectionId:st.selectionId,file:s.file,job:st.job.id}).then(next=>{
      if (S.state?.selectionId!==st.selectionId) return;
      onState(next);
    }).catch(e=>toast(T('Saved edits are safe. Reopen saved vehicles to continue.')+' '+(e.code||''),'warn'))
      .finally(()=>{d.close();d.remove();S.mazenCheckpointBusy=false;renderPending();});
  }
  function safely(what, fn) {''')
js=rep(js,"<button class=\"btn\" data-act=\"local-export\">${ic('download')}Export the file</button></div>`","<button class=\"btn\" data-act=\"local-export\">${ic('download')}Export the file</button>${mazenGarageCheckpointReady(st,s) ? '<button class=\"btn primary\" data-act=\"mazen-checkpoint\">'+esc(T('Reopen saved vehicles'))+'</button>' : ''}</div>`")
js=rep(js,"    if (a === 'm3d') { openM3d(b.dataset, b); return; }","    if (a === 'mazen-checkpoint') { mazenReopenSavedCars(S.state,true); return; }\n    if (a === 'm3d') { openM3d(b.dataset, b); return; }")
js=rep(js,"const text = q.kind === 'restore' ? 'You removed every edit for this save. Put its original back instead?'","const text = q.kind === 'restore' ? (s.mazenCheckpoint ? 'Return to the last saved vehicle checkpoint? Earlier changes stay saved.' : 'You removed every edit for this save. Put its original back instead?')")
js=rep(js,"      const open = !!(c?.v && !rm && !rep && S.ga.open", """      const previewM = rep ? (repM || {label:rep.label || rep.model}) : m;
      const previewPick = rep || c?.pick;
      const previewSO = previewPick && gaStandout(X,previewPick);
      const previewLabel = rep ? (rep.label || previewSO?.name || previewM?.label || rep.model) : (so?.name || m?.label);
      const open = !!(c?.v && !rm && !rep && S.ga.open""")
js=rep(js,"${gaPic(c?.pick ? gaPickModel(m, c.pick) : m, 'ga-vcard-pic', so, c?.v)}","${gaPic(previewPick ? gaPickModel(previewM,previewPick) : previewM, 'ga-vcard-pic', previewSO, rep ? null : c?.v)}")
js=rep(js,"${carName(so ? {label: so.name} : m)}${subLine}${gaM3d(m, so?.config ?? null)}","${carName(previewLabel ? {label:previewLabel} : previewM)}${subLine}${gaM3d(previewM, previewSO?.config ?? null)}")
js=rep(js,"${rep ? `<div class=\"ga-repl-banner\"><span class=\"vh\">Will be replaced by</span>${ic('arrow-right', true)}${carName((rep.standout || rep.police || rep.policeSpec) ? {label: rep.label} : repM || {label: rep.label || rep.model})}</div>` : ''}","${rep ? `<div class=\"ga-repl-banner\"><span>${esc(T('Replaces'))}</span> ${carName(m)}</div>` : ''}")
js=rep(js,"${m?.class ? `<span>${esc(gaClass(m.class))}</span> · ` : ''}${gaPropIn(x.prop)}${x.ambient ? ' · <span>Parking</span>' : ''}</span>`;","${previewM?.class ? `<span>${esc(gaClass(previewM.class))}</span> · ` : ''}${gaPropIn(x.prop)}${x.ambient ? ' · <span>Parking</span>' : ''}</span>`;")
js=rep(js,"    const inside = spots => {\n      const names = new Map();\n      for (const {car} of spots) { const x = car?.v || car?.pick;", """    const previewCar = o => {const old=o.car?.v, pick=o.car?.pick, sh=old && !g.remove[o.id] && !g.replace[o.id] ? vshAt(g,o.id) : null;
      return old && g.replace[o.id] ? g.replace[o.id] : sh ? {model:sh.car.model,label:sh.label} : pick || old;};
    const inside = spots => {
      const names = new Map();
      for (const o of spots) { const x = previewCar(o);""")
js=rep(js,"const first = grp.allSpots.find(o => o.car?.v)?.car.v;","const first = grp.allSpots.map(previewCar).find(Boolean);")
js=rep(js,"c?.pick ? `<div class=\"ga-car-acts\"><button class=\"btn small quiet\" data-act=\"ga-remove\" data-key=\"${esc(c.key)}\">${ic('restore')}Undo</button></div>` : ''}","c?.pick ? `<div class=\"ga-car-acts\">${stAddWrites(c.pick) ? geBtn('a:' + c.key,m?.label || '') : ''}<button class=\"btn small quiet\" data-act=\"ga-remove\" data-key=\"${esc(c.key)}\">${ic('restore')}Undo</button></div>` : ''}")
# Smart Tools applies server-side rather than changing the local draft. Adopt
# exactly the returned job only if the previous clean draft remained unchanged.
js=rep(js,"    for (const s of st.slots || []) if (!pendingDec(s)) safely('seed', () => seedDraft(s));", """    const smartPending=S.mazenSmartCommit;
    if(smartPending && smartPending.selectionId!==st.selectionId)S.mazenSmartCommit=null;
    else if(smartPending?.job!=null && job.id===smartPending.job && job.kind==='patch' && ['done','error'].includes(job.status)){
      if(job.status==='done' && job.slotFiles?.includes(smartPending.file) && S.drafts[smartPending.file] &&
          norm(draftList(draftOf(smartPending.file)))===smartPending.before)dropDrafts([smartPending.file]);
      S.mazenSmartCommit=null;
    }
    for (const s of st.slots || []) if (!pendingDec(s)) safely('seed', () => seedDraft(s));""")
js=rep(js,"        S.saving = {file: s.file, at: Date.now()}; S.localError = null; S.saveAsk = null; renderPending();\n        try {\n          const r = await api('/api/mazen-smart/apply', body);","""        const pending={selectionId:body.selectionId,file:body.file,before:norm(draftList(draftOf(s.file))),job:null};
        S.mazenSmartCommit=pending;
        S.saving = {file: s.file, at: Date.now()}; S.localError = null; S.saveAsk = null; renderPending();
        try {
          const r = await api('/api/mazen-smart/apply', body);
          pending.job=r?.job ?? null;""")
js=rep(js,"        } finally { S.saving = null; renderJob(); renderPending(); }","        } finally { if(S.mazenSmartCommit===pending && pending.job==null)S.mazenSmartCommit=null; S.saving = null; renderJob(); renderPending(); }")
# Cache namespace includes the immutable local baseline revision, not merely the
# session. A pre-checkpoint HTTP fetch cannot populate the new baseline's cache.
py=rep(py,"    k = (STATE['session'],) + key","""    with LOCK:
        local_rev = (STATE['slots'][0].get('revision', '') if STATE.get('localEdit') and len(STATE.get('slots') or []) == 1 else '')
        k = ((STATE['session'], local_rev) if STATE.get('localEdit') else (STATE['session'],)) + key""")
js=rep(js,"      try { S.garage[file] = await api('/api/garage?file=' + encodeURIComponent(file)); } catch (e) { S.garage[file] = {failed: e.code || 'request_failed'}; }", """      const rev=slotOf(file)?.revision, selection=S.state?.selectionId;
      let result;
      try { result = await api('/api/garage?file=' + encodeURIComponent(file)); } catch (e) { result = {failed: e.code || 'request_failed'}; }
      if(S.state?.selectionId!==selection || slotOf(file)?.revision!==rev)return;
      S.garage[file]=result;""")

js=rep(js,'data-act="ga-repl-undo" data-spot="${spot}" aria-describedby="${sid}-n">${ic(\'restore\')}Keep this car</button>','data-act="ga-repl-undo" data-spot="${spot}" aria-describedby="${sid}-n">${ic(\'restore\')}${esc(T(\'Undo\'))}</button>')
ui.write_text(js); engine.write_text(py)
