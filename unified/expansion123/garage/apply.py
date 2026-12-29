#!/usr/bin/env python3
"""Apply gallery overlay after existing MAZEN Build122 scripts; fail closed on drift."""
import shutil, sys
from pathlib import Path
root = Path(sys.argv[1]); here = Path(__file__).parent
ui = root/'ui/app.js'; engine = root/'engine/app.py'
js=ui.read_text(); py=engine.read_text()
def replace(src,a,b):
    if src.count(a)!=1:
        raise RuntimeError(f'expected one anchor ({src.count(a)}): {a[:100]}')
    return src.replace(a,b,1)
if 'const VG = {rows:' in js or 'import mazen_vehicle_gallery' in py:
    raise RuntimeError('Gallery overlay already applied')
js=replace(js,"  const VSH = {file: '',", (here/'gallery-ui.js').read_text()+"\n  const VSH = {gallery:false,file: '',")
js=replace(js,"Object.assign(VSH, {file, text: '',", "vgReadId++; Object.assign(VSH, {gallery:false,file, text: '',")
js=replace(js,'<button type="button" class="btn small quiet" data-act="vsh-dup"', '${vgLocal() ? `<button type="button" class="btn small quiet" data-act="vsh-gallery-save" data-key="${esc(key)}">${ic(\'heart\')}<span>${esc(vgSay(\'Keep in my gallery\',\'حفظ في معرض سياراتي\'))}</span></button>` : \'\'}<button type="button" class="btn small quiet" data-act="vsh-dup"')
js=replace(js,"return {free, parking, cars};","return VSH.gallery ? {free:free.filter(o => !(GAVehiclesAt(file,o.id.slice(2)))), parking:[], cars:[]} : {free, parking, cars};")
js=replace(js,"  function vshTargets(file, plan) {","  const GAVehiclesAt = (file,spot) => (S.garage[file]?.vehicles || []).some(v=>v.spotId===spot);\n  function vshTargets(file, plan) {")
js=replace(js,"    const x = vshPicked();\n    if (!x || x.refused || !VSH.target)","    const x = vshPicked();\n    if (!x || x.refused || !VSH.target || (VSH.gallery && !vgFreeTarget(file,VSH.target)))")
js=replace(js,"async function vshRead(file, kind, text) {","async function vshRead(file, kind, text, gallery=false) {\n    const readId=++vgReadId, readCtx=vgContext(slotOf(S.slot));\n    VSH.gallery=gallery;")
js=replace(js,"    if (r.refused || !Array.isArray(r.cars) || !r.cars.length) { VSH.err","    if (readId !== vgReadId || readCtx !== vgContext(slotOf(S.slot)) || VSH.file !== file) return;\n    if (r.refused || !Array.isArray(r.cars) || !r.cars.length) { VSH.err")
js=replace(js,"    return `<div class=\"group vsh\"><div class=\"section-head\"><h3>Import a shared car","    return `${vgHTML(s,X)}<div class=\"group vsh\"><div class=\"section-head\"><h3>Import a shared car")
js=replace(js,"T('Choose a spot or a car to replace')","VSH.gallery ? vgSay('Choose an unused garage slot','اختر خانة قراج شاغرة') : T('Choose a spot or a car to replace')")
js=replace(js,"T(t.free.length ? 'Pick a free spot, or a car this one replaces.' : 'No garage spot is free. Pick a car this one replaces.')","VSH.gallery ? vgSay('Select an unused garage slot. No vehicles will be replaced.','اختر خانة قراج شاغرة. لن يتم استبدال أي سيارة.') : T(t.free.length ? 'Pick a free spot, or a car this one replaces.' : 'No garage spot is free. Pick a car this one replaces.')")
js=replace(js,"const X = gaIndex(G), g = gaDraft(s.file);\n    if (a === 'vsh-copy'", """const X = gaIndex(G), g = gaDraft(s.file);
    if (a.startsWith('vsh-gallery-') && a !== 'vsh-gallery-save') {
      if (!vgLocal()) return;
      try {
        if (a === 'vsh-gallery-preview') {
          const x = VG.rows?.find(x=>x.id===b.dataset.id);
          if (!x) return;
          vshReset(s.file); VSH.text=x.code; S.ga.sub='share';
          await vshRead(s.file,'code',x.code,true);
          $('#vsh-msg')?.scrollIntoView({block:'center'}); return;
        }
        if (a === 'vsh-gallery-delete') {
          if (await vgRequest(s,'delete',{id:b.dataset.id})) gaRender(); return;
        }
        if (a === 'vsh-gallery-import') {vgBackupDialog(s,true); return;}
        if (await vgRequest(s,'list')) {
          gaRender(); if(a==='vsh-gallery-backup') vgBackupDialog(s,false);
        }
      } catch { toast(vgSay('Vehicle gallery unavailable','معرض السيارات غير متاح'),'error'); }
      return;
    }
    if (a === 'vsh-gallery-save' && !vgLocal()) return;
    const galleryCtx = vgContext(s);
    if (a === 'vsh-gallery-save' || a === 'vsh-copy'""")
js=replace(js,"      if (a === 'vsh-dup') {","""      if (a === 'vsh-gallery-save') {
        if (galleryCtx !== vgContext(slotOf(S.slot))) return;
        if (left.length || !c.code) {toast(vgSay('Save Garage could not capture your edits. Fix the refused edits first.','تعذر حفظ تعديلات السيارة؛ أصلح التعديلات المرفوضة أولاً.'),'error'); return;}
        try {
          if (await vgRequest(s,'save',{code:c.code})) {
            toast(vgSay('Vehicle saved in your gallery','تم حفظ السيارة في معرضك'),'ok');
            if (S.ga.sub === 'share') gaRender();
          }
        } catch { toast(vgSay('Vehicle gallery unavailable','معرض السيارات غير متاح'),'error'); }
        return;
      }
      if (a === 'vsh-dup') {""")
js=replace(js,"if (!x || x.refused || !VSH.target || !VSH.trial || VSH.trial.refused) return;","if (!x || x.refused || !VSH.target || !VSH.trial || VSH.trial.refused || VSH.checking || (VSH.gallery && !vgFreeTarget(s.file,VSH.target))) return;")
py=replace(py,"if path not in ('/api/mazen-smart/preview'", "if path not in ('/api/mazen-vehicle-gallery', '/api/mazen-smart/preview'")
py=replace(py,"            if path in ('/api/mazen-smart/preview',", """            if path == '/api/mazen-vehicle-gallery':
                import mazen_vehicle_gallery as vg
                import featurelib as _fl
                if not STATE.get('localEdit') or STATE.get('xboxCloudSession') or not body.get('selectionId') or body['selectionId'] != STATE.get('selectionId'):
                    raise Fail('selection_changed')
                with LOCK:
                    if JOB['status'] == 'running':
                        raise Fail('busy')
                    if not slot_by_file(body.get('file') or ''):
                        raise Fail('bad_slot')
                    try:
                        return self._send(200, vg.request(DATA / 'mazen-vehicle-gallery.json', body))
                    except _fl.FeatureError as e:
                        return self._send(200, {'refused': str(e), 'detail': getattr(e, 'detail', None)})
            if path in ('/api/mazen-smart/preview',""")
ui.write_text(js);engine.write_text(py)
shutil.copy2(here/'mazen_vehicle_gallery.py', root/'engine/mazen_vehicle_gallery.py')
