"""Focused iOS wardrobe changes; applied after the Build121 overlay."""
from pathlib import Path
import sys, shutil
ui=Path(sys.argv[1]).resolve()/'ui'
here=Path(__file__).resolve().parent
def patch(name,pairs):
    path=ui/name
    s=path.read_text()
    for a,b in pairs:
        if s.count(a)!=1: raise RuntimeError(f'{name}: expected exactly one anchor {a[:100]!r}, got {s.count(a)}')
        s=s.replace(a,b)
    path.write_text(s)

p=ui/'wardrobe/lighting.js'
s=p.read_text()
start=s.index('      <button type="button" class="wdx-lt-btn mazen-preview-action" data-mazen-compare')
end=s.index('\n',start)
s=s[:start]+s[end+1:]
a=s.index('  let faceSheet=null, comparing=false, compareBusy=false;')
b=s.index("  let open = '', last = 'mood';",a)
s=s[:a]+'''  let faceSheet=null;
  const mobile=()=>document.documentElement.hasAttribute('data-sg-ios-preview') && matchMedia('(max-width: 700px), (orientation: landscape) and (max-height: 580px)').matches;
  function cleanTools(t) {
    const on=el.dataset.mazenWardrobeClean!=='true';
    showPop('',false);
    el.dataset.mazenWardrobeClean=String(on);
    t.setAttribute('aria-expanded',String(!on));
    const arabic=document.documentElement.lang==='ar';
    t.setAttribute('aria-label',on?(arabic?'إظهار الأدوات':'Show tools'):(arabic?'إخفاء الأدوات':'Hide tools'));
    t.title=t.getAttribute('aria-label');
    t.querySelector('path').setAttribute('d',on?'M15 5 8 12 15 19':'M5 15 12 8 19 15');
    ctx.viewer?.makeRoom?.(0,0);ctx.viewer?.redraw?.();
  }
'''+s[b:]
s=s.replace('aria-label="Hide tools / show tools" title="Hide tools / show tools" aria-pressed="false">⌃</button>', 'aria-label="Hide tools" title="Hide tools" aria-expanded="true"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 15 12 8 19 15"/></svg></button>')
s=s.replace("    if ('mazenCompare' in t.dataset) {compareOutfit(t);return;}\n",'')
# Hair menu opening from the Browse shortcut should expand a collapsed tool strip; keep the new state explicit.
s=s.replace("    const wasFace=isFace(open);","    if(kind && el?.dataset.mazenWardrobeClean==='true'){const t=ui.querySelector('[data-mazen-tools]');if(t)cleanTools(t);}\n    const wasFace=isFace(open);")
p.write_text(s)
p=ui/'ios-layout-preview.css'; s=p.read_text()
a=s.index(' html[data-sg-ios-preview] .wdx-shell[data-mazen-wardrobe-clean="true"] {')
b=s.index('\n}',a)
s=s[:a]+s[b:]
p.write_text(s+'\n'+(here/'wardrobe.css').read_text())
# A successful accepted individual wear is the single point shared by normal, NPC and police tiles.
patch('wardrobe/builder.js',[
('    if (ok) tell(note, toast);\n    return ok;', '''    if (ok) {
      tell(note, toast);
      if(a.type==='wear' && next.pieces.some(p=>p.id===a.id))bus?.emit('mazen:item-worn',{who:w,id:a.id});
    }
    return ok;'''),
('  return {mount, apply, undo, redo, diff, asSaved, target, status, check, stage, blockers, dispose};','''  // Read-only exact clash prediction, re-checked immediately before applying.
  function mazenCandidate(id,w,mode,anchor){
    if(!HEX8.test(id||'')||w!==who_()||!item(id,w)||now(w).pieces.some(p=>p.id===id))return false;
    const st=estimate(id,w).s;
    if(mode!=='rare' && !['safe','added','unknown'].includes(st))return false;
    if(mode==='rare')return ['story','npc','kit'].includes(item(id,w).fits);
    const a=item(id,w);
    if(!a.slot&&!a.part)return false;
    const drops=now(w).pieces.filter(p=>{const r=clash(id,p.id,w);return !!r&&r!=='layer';}).map(p=>p.id);
    if(mode==='match')return drops.length===0;
    return mode==='replace'&&!!anchor&&drops.length===1&&drops[0]===anchor;
  }
  function mazenApply(id,w,mode,anchor){
    if(!mazenCandidate(id,w,mode,anchor))return false;
    return apply({type:'wear',who:w,id});
  }
  return {mount, apply, undo, redo, diff, asSaved, target, status, check, stage, blockers, mazenCandidate, mazenApply, dispose};''')])
patch('wardrobe/viewer.js',[
("const CAM_LABEL = {full:",'''// Pick real garment metadata, not the currently browsed category.
export function mazenPiecePreset(it,part='') {
  const p=String(it?.part||part||'').toLowerCase(),s=it?.sub||'',c=it?.cat||'';
  if(['ring','watch','bracelet','gloves','nails'].includes(s)||['watch','bracelet','gloves','hands','ring'].includes(p))return 'hands';
  if(['hat','mask','head','glasses','hair','beard','brows','lashes'].includes(p)||['glasses','hats','hair'].includes(c)&&s!=='bodyhair')return 'face';
  if(p==='feet'||c==='shoes')return 'feet';
  if(['neck','top','outer','armour','armor','accessory','bag'].includes(p)||c==='tops'||c==='jewellery'||['bra','neckwear','bag','belt','bodyhair'].includes(s))return 'upper';
  if(['bottom','full'].includes(p)||['full','bottoms','under'].includes(c))return 'full';
  return null;
}
const CAM_LABEL = {full:'''),
("      offs.push(bus.on('item:select', d => highlight(d?.id || null)));",
'''      offs.push(bus.on('item:select', d => highlight(d?.id || null)));
      offs.push(bus.on('mazen:item-worn', d => {
        if(!d?.id || d.who!==who || store?.get().camera?.auto===false)return;
        const it=ctx.data?.item?.(d.id,who), raw=itemOf(d.id);
        const preset=mazenPiecePreset(it,raw?.part);
        if(preset)camera(preset);
        // Unknown NPC hashes: use the exact geometry only if it is already rendered.
        else if(view?.renderer && slots.has(d.id))frameSlot(d.id);
      }));'''),
("          ${ico('refresh', 'Turntable',", "          ${ico('restore', 'Reset camera to full body', 'data-wdx-reset')} ${ico('refresh', 'Turntable',"),
("${ico('restore', 'Reset view', 'data-wdx-reset')}",''),
("else if ('wdxReset' in b.dataset) camera('reset');","else if ('wdxReset' in b.dataset) {camPop(false);setTurntable(false);camera('full');}"),
("else if (k === 'r' || k === 'R') camera('reset');","else if (k === 'r' || k === 'R') {setTurntable(false);camera('full');}"),
])
# Accessible catalog entry buttons in the existing Browse section and Wearing strip.
patch('wardrobe/browse.js',[
('      <div class="wdx-br-wd" data-wdx-br-wd>', '''      <div class="mazen-wardrobe-actions" data-no-i18n>
        <button type="button" class="btn small" data-mazen-catalog="rare">${lang()==='ar'?'قطع نادرة':'Rare pieces'}</button>
        <button type="button" class="btn small" data-mazen-catalog="match">${lang()==='ar'?'قطع متناسقة':'Match a piece'}</button>
        <button type="button" class="btn small" data-mazen-catalog="replace">${lang()==='ar'?'غرفة القياس':'Fitting room'}</button>
      </div>
      <div class="wdx-br-wd" data-wdx-br-wd>''')])
patch('wardrobe/builder.js',[
('${df.head}${moreB}<span class="wdx-wear-end">', '''${df.head}${moreB}<button type="button" class="btn small" data-mazen-catalog="replace" data-no-i18n>${lang()==='ar'?'غرفة القياس':'Fitting room'}</button><button type="button" class="btn small" data-mazen-catalog="match" data-no-i18n>${lang()==='ar'?'قطع متناسقة':'Match a piece'}</button><span class="wdx-wear-end">''')])
patch('wardrobe/index.js',[
("export function layoutFor(width) {", "export function layoutFor(width) {\n  if(typeof document!=='undefined' && document.documentElement.hasAttribute('data-sg-ios-preview') && typeof matchMedia==='function' && matchMedia('(orientation: landscape) and (max-height: 580px)').matches)return 'phone';"),
("    const w = t.closest?.('[data-wdx-who]');",'''    const mc=t.closest?.('[data-mazen-catalog]');
    if(mc){import('./mazen-catalog.js'+v).then(m=>{if(current===me)m.openCatalog(ctx,mc.dataset.mazenCatalog);}).catch(err=>ctx.announce(String(err)));return;}
    const w = t.closest?.('[data-wdx-who]');''')])
shutil.copy2(here/'mazen-catalog.js',ui/'wardrobe/mazen-catalog.js')
print('Build122 wardrobe toolbar, camera on wear, safe catalogue suggestions and fitting room applied')
