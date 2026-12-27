"""Stage MAZEN Smart Garage and Smart Max into a copied, already patched iOS bundle.
No upstream source is edited in place. Run after patch_ui.py and smart-outfit.patch.
"""
from pathlib import Path
import sys

ROOT=Path(sys.argv[1])
def edit(rel, marker, replacement):
    p=ROOT/rel
    t=p.read_text()
    if t.count(marker)!=1:
        raise SystemExit(f"Cannot inject Smart Tools into {rel}: expected one marker, got {t.count(marker)}")
    p.write_text(t.replace(marker,replacement,1))

route = '''            if path in ('/api/mazen-smart/preview', '/api/mazen-smart/apply', '/api/mazen-smart/favorites'):
                # MAZEN-ST local editor only: never open a worker or bypass the regular transfer/authentication flow.
                import mazen_smart_tools as mst
                import charlooks
                from hashlib import sha256
                if not STATE.get('localEdit') or STATE.get('xboxCloudSession'):
                    raise Fail('selection_changed')
                selection = body.get('selectionId')
                name = body.get('file')
                if not selection or selection != STATE.get('selectionId') or not isinstance(name, str):
                    raise Fail('selection_changed')
                with LOCK:
                    if JOB['status'] == 'running':
                        raise Fail('busy')
                    slot = slot_by_file(name)
                    if not slot:
                        raise Fail('bad_slot')
                    source = slot_bytes(slot)
                    applied = slot.get('applied') or {}
                try:
                    if path.endswith('/favorites'):
                        return self._send(200, mst.favorite_request(DATA / 'mazen-garage-favorites.json', body))
                    if path.endswith('/preview'):
                        with charlooks.session_scope(charlooks_customs()):
                            result = mst.preview(source, body.get('mode'), body.get('request'), applied)
                        if selection != STATE.get('selectionId') or slot_by_file(name) is not slot:
                            raise Fail('selection_changed')
                        result['ticket'] = mst.make_ticket(result, selection, name, source, applied)
                        result.pop('edits', None)
                        return self._send(200, result)
                    item = mst.consume_ticket(body.get('ticket'), selection, name, source, applied)
                    def commit_smart_tools():
                        current = slot_by_file(name)
                        if not current or selection != STATE.get('selectionId') or item['source'] != sha256(slot_bytes(current)).hexdigest() or item['applied'] != mst._digest(current.get('applied') or {}):
                            raise Fail('selection_changed')
                        job_patch(name, item['edits'])
                    return self._send(200, {'job': start_job('patch', commit_smart_tools, slots=[name])})
                except money.SaveError as e:
                    return self._send(200, {'refused': str(e), 'detail': str(getattr(e, 'detail', '') or '')[:400]})
                except (ValueError, KeyError, TypeError, IndexError) as e:
                    return self._send(200, {'refused': 'unsupported_save_layout', 'detail': type(e).__name__ + ': ' + str(e)[:120]})
'''
edit('engine/app.py', "                if path not in ('/api/patch', '/api/preview',", 
     "                if path not in ('/api/mazen-smart/preview', '/api/mazen-smart/apply', '/api/mazen-smart/favorites', '/api/patch', '/api/preview',")
edit('engine/app.py', "            if path == '/api/decrypt-slot':", route+"            if path == '/api/decrypt-slot':")
edit('ui/index.html', '  <script defer src="app.js"></script>', 
     '  <link rel="stylesheet" href="mazen-smart-tools.css">\n  <script defer src="mazen-smart-tools.js"></script>\n  <script defer src="app.js"></script>')
edit('ui/app.js', '      ${paCard(s)}\n      <ul class="hub-grid"', 
     '      ${paCard(s)}\n      ${st.localEdit && !st.xboxCloudSession && window.MazenSmartTools ? window.MazenSmartTools.entry() : ""}\n      <ul class="hub-grid"'.replace('st.localEdit','S.state.localEdit').replace('st.xboxCloudSession','S.state.xboxCloudSession'))
# Adapter belongs within the closure: no internals exported, no changes to Smart Outfit.
adapter = """
  if (window.MazenSmartTools) {
    window.MazenSmartTools.bind({
      current() { const s = slotOf(S.slot); return s && S.state.localEdit && !S.state.xboxCloudSession
        ? {file: s.file, selectionId: S.state.selectionId, dirty: dirty(s), busy: running() || !!S.saving} : null; },
      api,
      image(model) { const x = gaArt(model); return x ? 'art/vehicles/' + x[1] : ''; },
      async commit(body) {
        const s = slotOf(S.slot);
        if (!s || s.file !== body.file || S.state.selectionId !== body.selectionId || dirty(s) || running() || S.saving)
          throw Object.assign(new Error('selection_changed'), {code: 'selection_changed'});
        S.saving = {file: s.file, at: Date.now()}; S.localError = null; S.saveAsk = null; renderPending();
        try {
          const r = await api('/api/mazen-smart/apply', body);
          if (r?.refused) throw Object.assign(new Error(r.refused), {code: r.refused, detail:r.detail});
          await api('/api/state').then(onState).catch(() => {});
          return r;
        } finally { S.saving = null; renderJob(); renderPending(); }
      }
    });
  }
"""
edit('ui/app.js', '  // ------------------------------------------------------------ start\n  const openHash', adapter+'\n  // ------------------------------------------------------------ start\n  const openHash')
print('Staged local-only Smart Garage / Smart Max routes and full-screen UI')
