"""MAZEN-ST iOS mobile fixes layered on the pinned 1.70.0 sources."""
from pathlib import Path
import re, sys
ui = Path(sys.argv[1]).resolve() / 'ui'
here = Path(__file__).resolve().parent

def patch(name, replacements):
    p = ui / name
    s = p.read_text()
    for old,new in replacements:
        if old not in s: raise RuntimeError(f'{name}: missing anchor {old[:100]}')
        s = s.replace(old,new)
    p.write_text(s)

p = ui / 'mazen-car-studio.css'
s = p.read_text()
# Scope only the iOS car overrides; the map studio shares upstream .st.
s = re.sub(r'(?<![\w-])\.st(?=\s|\{|\s*>)', '.st:not(.mbs)', s)
p.write_text(s)
with (ui / 'ios-layout-preview.css').open('a') as f:
    f.write('\n' + (here / 'mobile-fixes.css').read_text())

# Map favorites are codes only, never a copy of an actual save. Load is an
# ordinary draft change, validated by the official decoder and undoable.
patch('builder.js', [
    ('const TIPS = \'save-garage-builder-tips\';', r'''const TIPS = 'save-garage-builder-tips';
  const FAV = 'mazen-map-favourites-v1';
  const mazenAr = () => document.documentElement.lang === 'ar';
  const mt = (en, ar) => mazenAr() ? ar : en;
  function favs() { try { const a = JSON.parse(localStorage.getItem(FAV) || '[]'); return Array.isArray(a) ? a.filter(x => typeof x.name === 'string' && typeof x.code === 'string' && x.code.startsWith(CODE)).slice(0, 20) : []; } catch { return []; } }
  function saveFavs(a) { try { localStorage.setItem(FAV, JSON.stringify(a)); return true; } catch { say(mt('Could not store favourites.', 'تعذر حفظ المفضلة.')); return false; } }
  function drawFavs() { const box = $('[data-mb-favs]'); if (box) { const old=box.value; box.innerHTML = favs().map((x,i)=>\`<option value="\${i}">\${esc(x.name)}</option>\`).join(''); if (old && Array.from(box.options).some(x=>x.value===old)) box.value=old; } }
  function checkBuild() {
    const bad=S.items.filter(x=>!thing.has(x.k)||!inside(x)||x.r.length!==3||!x.r.every(Number.isFinite)).length;
    const over=S.items.length>LIM.maxItems||cars()>LIM.maxVehicles;
    const startBad=S.start&&!inside({p:S.start});
    return {bad,over,startBad,ok:!bad&&!over&&!startBad};
  }'''.replace('\\`','`').replace('\\${','${')),
    ('<button type="button" class="st-done" data-mb="close">${ic(\'check\')}<span>Done</span></button>', '''<button type="button" class="st-done" data-mb="close">${ic('check')}<span>Done</span></button>
      <p class="mb-checkline" data-mazen-map-check role="status"></p>'''),
    ('<button type="button" class="st-chip" data-mb="paste">${ic(\'download\')}<span>Load this code</span></button>', '''<button type="button" class="st-chip" data-mb="paste">${ic('download')}<span>Load this code</span></button>
          <div class="mb-favs" data-no-i18n><h4>${mt('Favourite builds','الخرائط المفضلة')}</h4>
          <input data-mb-favname maxlength="60" placeholder="${mt('Name this build','اسم التصميم')}" aria-label="${mt('Build name','اسم التصميم')}">
          <button type="button" class="st-chip" data-mb="favsave">${mt('Save favourite','حفظ في المفضلة')}</button>
          <select data-mb-favs aria-label="${mt('Favourite builds','الخرائط المفضلة')}"></select>
          <button type="button" class="st-chip" data-mb="favload">${mt('Load favourite (undoable)','فتح التصميم (يمكن التراجع)')}</button>
          <button type="button" class="st-chip" data-mb="favremove">${mt('Remove selected favourite','حذف التصميم المختار')}</button></div>'''),
    ("    mode(b) { setMode(b.dataset.to); },", """    async favsave() {
      const name=$('[data-mb-favname]').value.trim(); if (!name || !checkBuild().ok) {say(mt('Enter a name and check the build.', 'اكتب الاسم وتحقق من التصميم.'));return;}
      try {const code=await encode(S.items,S.start,plainRace()); const a=favs(); if(a.length>=20){say(mt('20 favourites maximum.','الحد 20 تصميماً.'));return;} a.push({name,code}); if(saveFavs(a)){drawFavs();say(mt('Favourite saved locally.','تم حفظ التصميم محلياً.'));}} catch {say(mt('Could not encode the build.','تعذر إنشاء رمز التصميم.'));}
    },
    async favload() { const x=favs()[Number($('[data-mb-favs]').value)]; if(!x)return; $('[data-mb-paste]').value=x.code; await acts.paste(); },
    favremove() { const i=Number($('[data-mb-favs]').value),a=favs(); if(!a[i]||!window.confirm(mt('Remove this favourite?','حذف التصميم المفضل؟')))return; a.splice(i,1);if(saveFavs(a))drawFavs(); },
    mode(b) { setMode(b.dataset.to); },"""),
    ("    $('[data-mb-count]').innerHTML = ", """    const ck=checkBuild(), line=$('[data-mazen-map-check]');
    if(line){line.dataset.bad=String(!ck.ok);line.textContent=(ck.ok?mt('Local check passed','الفحص المحلي ناجح'):mt('Invalid build: check positions or limits','تصميم غير صالح: تحقق من المواقع والحدود'))+' · '+S.items.length+'/'+LIM.maxItems+' · '+cars()+'/'+LIM.maxVehicles+' · '+mt('PS5 experimental','تجريبي على PS5');}
    $('[data-mb-count]').innerHTML = """),
    ('if (got.race) setRace(got.race);','setRace(got.race);'),
    ("if (got.race) setMode('race');", "setMode(got.race?'race':'build');"),
    ('    drawLib(); draw();\n    let seen', '    drawLib(); draw(); drawFavs();\n    let seen'),
])

# Camera controls use the existing viewer APIs; changing angle or preview
# never writes a save. Hair/makeup expand the stage and allocate real space.
patch('wardrobe/lighting.js', [
    ('return `<div class="wdx-lt-bar" role="toolbar" aria-label="Lighting and backdrop" data-wdx-rove="light">', '''return `<div class="wdx-lt-bar" role="toolbar" aria-label="Lighting and backdrop" data-wdx-rove="light">
      <button type="button" class="wdx-lt-btn mazen-preview-action" data-mazen-tools aria-label="Hide tools / show tools" title="Hide tools / show tools" aria-pressed="false">⌃</button>
      <button type="button" class="wdx-lt-btn mazen-preview-action" data-mazen-compare aria-label="Before / after" title="Before / after" aria-pressed="false">⇄</button>'''),
    ('  let open = \'\', last = \'mood\';', '''  let faceSheet=null, comparing=false, compareBusy=false;
  const mobile=()=>document.documentElement.hasAttribute('data-sg-ios-preview') && matchMedia('(max-width: 700px), (orientation: landscape) and (max-height: 580px)').matches;
  const shell=()=>el?.closest('.wdx-shell');
  function cleanTools(t) {
    const sh=shell(); if(!sh||compareBusy||comparing)return;
    const on=sh.dataset.mazenWardrobeClean!=='true';showPop('');
    sh.dataset.mazenWardrobeClean=String(on);t.setAttribute('aria-pressed',String(on));t.textContent=on?'⌄':'⌃';
    ctx.viewer?.makeRoom?.(0,0);ctx.viewer?.redraw?.();
  }
  async function compareOutfit(t) {
    if(compareBusy || shell()?.dataset.mazenWardrobeClean==='true')return;
    const sh=shell(), st=store.get(), original=st.saved[st.who]; if(!sh||!original){emit('announce',{text:'No saved outfit to compare.'});return;}
    showPop('');compareBusy=true;t.disabled=true;comparing=!comparing;
    const nodes=[...sh.children].filter(x=>x!==el&&x.tagName!=='DIALOG');
    if(comparing){sh.dataset.mazenCompare='true'; for(const x of nodes){x.dataset.mazenWasInert=String(x.inert);x.inert=true;}}
    t.setAttribute('aria-pressed',String(comparing));t.textContent=comparing?(document.documentElement.lang==='ar'?'بعد':'After'):'⇄';
    try {await ctx.viewer?.dress?.(comparing?original.pieces:store.outfit(st.who).pieces);}
    finally {if(!comparing){delete sh.dataset.mazenCompare;for(const x of nodes){x.inert=x.dataset.mazenWasInert==='true';delete x.dataset.mazenWasInert;}}compareBusy=false;t.disabled=false;}
  }
  let open = '', last = 'mood';'''),
    ("    if (!v?.makeRoom) return;", "    if (!v?.makeRoom) return;\n    if(mobile() && isFace(open)){v.makeRoom(0,0);return;}"),
    ("    open = PANELS[kind] || OWN[kind] ? kind : '';", """    const wasFace=isFace(open);
    open = PANELS[kind] || OWN[kind] ? kind : '';
    if(mobile()){
      el.dataset.mazenFace=String(isFace(open));
      if(isFace(open)&&!wasFace){faceSheet=store.get().ui.sheet;store.set({ui:{...store.get().ui,sheet:'peek'}});}
      if(wasFace&&!isFace(open)){if(faceSheet)store.set({ui:{...store.get().ui,sheet:faceSheet}});faceSheet=null;ctx.viewer?.camera?.('three-quarter');}
    }"""),
    ("    if ('wdxLtMain' in t.dataset)", """    if ('mazenTools' in t.dataset) {cleanTools(t);return;}
    if ('mazenCompare' in t.dataset) {compareOutfit(t);return;}
    if ('wdxLtMain' in t.dataset)"""),
])

# Car preview mode is a CSS view change, no draft changes. Comparison reads
# original and pending parts using the same functions as the editor.
patch('app.js', [
    ('<section class="st-view">\n        <div class="st-stage" data-ge3d-host', '''<section class="st-view">
        <button type="button" class="mazen-preview-action mazen-car-clean" data-act="st-mazen-clean" aria-pressed="false" title="Clean 3D preview">⛶</button>
        <div class="st-stage" data-ge3d-host'''),
    ('<div class="st-cams" role="group" aria-label="${esc(T(\'View controls\'))}">', '<div class="st-cams" role="group" aria-label="${esc(T(\'View controls\'))}"><button type="button" class="mazen-preview-action" data-act="st-mazen-compare" aria-label="Before / after" title="Before / after">⇄</button>'),
])
# Separate anchor avoids interfering with the original high-quality routing.
patch('app.js', [
    ('  function stAct(b) {\n    const a = b.dataset.act, s = slotOf(S.slot);\n    if (!s) return;', """  function stAct(b) {
    const a = b.dataset.act, s = slotOf(S.slot);
    if (!s) return;
    if(a==='st-mazen-clean'){const el=b.closest('.st'),on=el.dataset.mazenClean!=='true';el.dataset.mazenClean=String(on);b.setAttribute('aria-pressed',String(on));b.textContent=on?'×':'⛶';return;}
    if(a==='st-mazen-compare'){
      const car=geCar();if(!car)return;const I=ST.hqWay?stInfoHq(s,car):stInfo(s,car);
      const rows=I.slots.filter(sl=>I.now(sl)!==I.cur(sl)).map(sl=>[geSlotLabel(sl),I.name(sl,I.now(sl)),I.name(sl,I.cur(sl))]);
      const M=stChModel(s,car); for(const x of M?.cats||[])if(x.changed&&!rows.some(r=>r[0]===x.label))rows.push([x.label,x.name(x.was),x.name(x.cur)]);
      const lang=document.documentElement.lang,ar=lang==='ar',dlg=document.createElement('dialog');dlg.className='mazen-compare-dialog';
      const keys=new Set([...Object.keys(gePicks(s.file,car)),...Object.keys(geSwaps(s.file,car)),...Object.entries(pmStore(s.file,car,false)).filter(([,x])=>!x?.saved).map(([k])=>k)]);
      dlg.innerHTML='<h3>'+esc(ar?'قبل وبعد: خيارات السيارة':'Before / after: vehicle options')+'</h3><p>'+esc(car.label)+'</p><p>'+esc(ar?'مقارنة القطع القابلة للقراءة، ليست حفظاً للتعديلات.':'Readable part differences; no changes are written.')+'</p><ul>'+rows.map(r=>'<li><b>'+esc(r[0])+'</b><br>'+esc(r[1])+' → '+esc(r[2])+'</li>').join('')+'</ul><p>'+esc((ar?'عدد الخانات المعدلة في المسودة: ':'Changed draft keys: ')+keys.size)+'</p><button type="button" class="btn">'+esc(ar?'رجوع':'Close')+'</button>';
      document.body.append(dlg);dlg.querySelector('button').onclick=()=>dlg.close();dlg.addEventListener('close',()=>dlg.remove(),{once:true});dlg.showModal();return;
    }"""),
])
print('MAZEN-ST 121 mobile layout, clean previews, comparisons, map validation and favourites applied')
