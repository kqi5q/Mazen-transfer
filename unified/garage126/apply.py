"""The embedded editor's compact correction, applied after all existing overlays."""
from pathlib import Path
import re,sys
ui=Path(sys.argv[1]).resolve()/'ui'
def edit(name,fn):
    p=ui/name;s=p.read_text();n=fn(s)
    assert n!=s,name
    p.write_text(n)
def once(s,a,b):
    assert s.count(a)==1,(a[:100],s.count(a))
    return s.replace(a,b)
# Separate independent namespaces and fail closed for unrecognized modes.
edit('wardrobe/lighting.js',lambda s:s.replace('data-mazen-tools','data-mazen-preview-tools').replace("'mazenTools' in t.dataset","'mazenPreviewTools' in t.dataset"))
edit('ios-layout-preview.css',lambda s:s.replace('[data-mazen-tools]','[data-mazen-preview-tools]')+'\nhtml[data-sg-ios-preview] .mazen-wardrobe-actions {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin:4px 0}\nhtml[data-sg-ios-preview] .mazen-wardrobe-actions button {min-width:0;white-space:normal;min-height:38px;line-height:1.12}\nhtml[data-sg-ios-preview] .pending.mazen-saved-summary .pending-fold {min-height:44px;font-size:clamp(14px,4vw,20px);font-family:var(--sg-font-text)}\n')
edit('mazen-smart-tools.js',lambda s:once(once(s,"  function open(mode){","  function open(mode){\n    if(mode!=='garage' && mode!=='max')return;"),"e.target.closest?.('[data-mazen-tools]')","e.target.closest?.('button[data-mazen-tools=\"garage\"],button[data-mazen-tools=\"max\"]')"))
# Remove only the rejected optional controls from Browse and Wearing; retained
# code and saved profiles allow a future restoration. No new taste learning.
def browse(s):
    a=s.index('      <div class="mazen-wardrobe-actions"')
    b=s.index('      </div>',a)+len('      </div>')
    old=s[a:b]
    lines=[l for l in old.splitlines() if '<button' not in l or 'data-mazen-catalog="match"' in l or 'data-mazen-extra="pair"' in l]
    assert len(lines)==4
    return s[:a]+'\n'.join(lines)+s[b:]
edit('wardrobe/browse.js',browse)
edit('wardrobe/builder.js',lambda s:once(s,'<button type="button" class="btn small" data-mazen-catalog="replace" data-no-i18n>${lang()===\'ar\'?\'غرفة القياس\':\'Fitting room\'}</button>',''))
def taste(s):
    s=once(s,'        await globalThis.MazenWardrobeTaste?.ready();\n        next=globalThis.MazenWardrobeTaste?.rank(next)||next;\n','')
    s=once(s,'\n        globalThis.MazenWardrobeTaste?.learn(got);','')
    return once(s,'else globalThis.MazenWardrobeTaste?.learn(v);','')
edit('smart-outfit.js',taste)
# Additional real catalogue aliases, including police group fallback.
def viewer(s):
    a=s.index('export function mazenPiecePreset');b=s.index('const CAM_LABEL',a)
    s=s[:a]+"""export function mazenPiecePreset(it,part='',group='') {
  const norm=x=>String(x||'').toLowerCase().replace(/[ _-]+/g,'');
  const p=norm(it?.part), r=norm(part), c=norm(it?.cat), sub=norm(it?.sub), g=norm(group);
  const has=(...keys)=>[p,r,c,sub,g].some(x=>keys.includes(x));
  if(has('watch','watches','bracelet','bracelets','ring','rings','gloves','hands','nails'))return 'hands';
  if(has('bodyhair'))return 'upper';
  if(has('hat','hats','helmet','helmets','mask','masks','head','glasses','sunglasses','eyes','hair','beard','beards','brows','lashes','face','teeth'))return 'face';
  if(has('feet','foot','shoe','shoes','boot','boots','socks','sneakers'))return 'feet';
  if(has('neck','top','tops','shirt','shirts','outer','outerwear','armour','armor','vest','vests','accessory','accessories','bag','jewellery','bra','neckwear','belt','belts','bodyupper'))return 'upper';
  if(has('bottom','bottoms','pants','full','under','bodylower','legs'))return 'full';
  return null;
}
"""+s[b:]
    old="""      offs.push(bus.on('mazen:item-worn', d => {
        if(!d?.id || d.who!==who || store?.get().camera?.auto===false)return;
        const it=ctx.data?.item?.(d.id,who), raw=itemOf(d.id);
        const preset=mazenPiecePreset(it,raw?.part);
        if(preset)camera(preset);
        // Unknown NPC hashes: use the exact geometry only if it is already rendered.
        else if(view?.renderer && slots.has(d.id))frameSlot(d.id);
      }));"""
    new="""      offs.push(bus.on('mazen:item-worn', focusWorn));
      offs.push(bus.on('item:select', d => {
        if(d?.id && store?.outfit?.(who)?.pieces.some(p=>p.id===d.id))focusWorn({id:d.id,who});
      }));"""
    s=once(s,old,new)
    s=once(s,'  function syncBar() {',"""  // The accepted builder event also includes NPC/police metadata. Do not
  // focus refused or removed pieces; stop rotation so the user can inspect.
  let pendingFocus=null;
  function focusWorn(d) {
    if(!d?.id || d.who!==who || store?.get().camera?.auto===false)return;
    const it=ctx.data?.item?.(d.id,who),raw=itemOf(d.id);
    const preset=mazenPiecePreset(it,raw?.part||d.part,d.group);
    pendingFocus=null;
    setTurntable(false);
    if(preset){camera(preset,{instant:true});return;}
    if(view?.renderer && slots.has(d.id)){frameSlot(d.id);return;}
    pendingFocus={who,id:d.id};
  }
  function syncBar() {""")
    s=once(s,"      slots.set(p.id, {id: p.id, key: e.key, tier: 'web', uniforms: U, hidden, item: p.item, part: p.item.part});","""      slots.set(p.id, {id: p.id, key: e.key, tier: 'web', uniforms: U, hidden, item: p.item, part: p.item.part});
      if(pendingFocus?.who===who && pendingFocus.id===p.id && want.some(x=>x.id===p.id)) {
        pendingFocus=null;
        if(view?.renderer)frameSlot(p.id);
      }""")
    s=once(s,"    cam.moved = false;\n    if (name === 'hands'","    pendingFocus=null;\n    cam.moved = false;\n    if (name === 'hands'")
    s=once(s,"cam.active = true; cam.moved = true; cam.tween = null;","cam.active = true; cam.moved = true; cam.tween = null; pendingFocus=null;")
    return s
edit('wardrobe/viewer.js',viewer)
edit('wardrobe/builder.js',lambda s:once(once(s,"{who:w,id:a.id});","{who:w,id:a.id,part:a.focusPart,group:a.focusGroup});"),"force: d?.force, skin: d?.skin}","force: d?.force, skin: d?.skin, focusPart:d?.focusPart, focusGroup:d?.focusGroup}"))
edit('wardrobe/browse-other.js',lambda s:once(s,"    else emit('item:try', {id, who: w, force: true, skin: skinFull(id, w), ...(row ? {state: row[2]} : {})});","""    else {
      const item=catalogue(w).find(x=>x.id===id);
      emit('item:try', {id, who:w, force:true, skin:skinFull(id,w), focusPart:item?.slot, focusGroup:row?.[3]||item?.filter, ...(row?{state:row[2]}:{})});
    }"""))
# Missing/renamed bones previously fell back to the full body, even with Face
# or Feet selected. Preserve actual bone targets; if missing, use model bounds.
edit('wardrobe/viewer-camera.js',lambda s:once(s,"    } else { h = null; dir = new THREE.Vector3(...SPEC['three-quarter'][2]); }","""    } else {
      const fraction={face:0.91,feet:0.12,upper:0.69,hands:0.53}[name];
      if(fraction!=null && size.y>0){
        target.y=box.min.y+size.y*fraction;
        h=size.y*({face:0.26,feet:0.32,upper:0.57,hands:0.29}[name]);
        if(name==='hands')target.x=centre.x+size.x*(side==='R'?-0.30:0.30);
        w=h*0.8;
      }else {h=null;dir=new THREE.Vector3(...SPEC['three-quarter'][2]);}
    }"""))
# Local-edit saved footer uses existing fold interaction and keeps Export.
def app(s):
    s=once(s,'<div class="sum"><span id="pending-title">Edits saved on this computer</span>${slotLine(s)}<small>Export the file or send it straight to your PS5.</small></div>\n         <div class="row"><button class="btn" data-act="local-export">${ic(\'download\')}Export the file</button>\n           <button class="btn primary" data-act="local-return">${ic(\'send\', 1)}Send to PS5</button></div>', '<div class="sum">${title}${slotLine(s)}<small>Export the file. Use MAZEN-ST to encrypt and transfer to PS5.</small></div>\n         <div class="row"><button class="btn" data-act="local-export">${ic(\'download\')}Export the file</button></div>')
    s=once(s,'    const foldable = isDirty && n > 0 && !busy && !localLine && !jobLine && !big, notes = `${!!auto}|${!!trunk}`;','''    const savedSummary=st.localEdit && !isDirty && direct;
    const phase=savedSummary?'saved':'dirty';
    const foldable = (savedSummary || isDirty && n > 0) && !busy && !localLine && !jobLine && !big, notes = `${phase}|${!!auto}|${!!trunk}`;
    pendingEl.classList.toggle('mazen-saved-summary',savedSummary);
    if(S.pendingFold && S.pendingFold.phase && S.pendingFold.phase!==phase)S.pendingFold=null;
    if(S.pendingFold)S.pendingFold.phase=phase;''')
    s=once(s,"    const count = n === 1 ? '1 change not saved yet' : `${nf.format(n)} changes not saved yet`;","    const count = savedSummary ? 'Edits saved on this computer' : n === 1 ? '1 change not saved yet' : `${nf.format(n)} changes not saved yet`;")
    return s
edit('app.js',app)
print('Build126: separated actions; two wardrobe buttons; real body-bound fallback focus; foldable local save result')
