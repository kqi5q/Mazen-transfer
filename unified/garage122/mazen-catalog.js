// MAZEN-ST catalogue tools: known item hashes only, existing outfit builder, one Undo per selection.
const HEX=/^[0-9a-f]{8}$/;
const rare=new Set(['story','kit','npc']);
const neutrals=new Set(['black','white','grey','beige','metal']);
export function colourScore(a,b){
  const x=a?.colour?.family,y=b?.colour?.family;
  if(!x||!y)return 0;
  return x===y?3:neutrals.has(y)?2:neutrals.has(x)?1:0;
}
export function results(ctx,who,mode,anchor,filter=''){
  const base=ctx.data.item(anchor||'',who);
  if(mode!=='rare'&&!base)return [];
  const ret=ctx.data.query({who,cat:'all',sub:'all',q:filter,facets:mode==='rare'?{fits:[...rare]}:{},offset:0,limit:Infinity});
  const ids=new Set();
  for(const id of ret.ids||[]){
    const i=ctx.data.item(id,who);if(!i)continue;
    ids.add(id);
    if(mode==='match')for(const v of i.colours||[])if(HEX.test(v))ids.add(v);
  }
  const list=[];
  for(const id of ids){
    if(!HEX.test(id)||!ctx.builder.mazenCandidate(id,who,mode,anchor))continue;
    const it=ctx.data.item(id,who);if(!it)continue;
    const score=mode==='match'?colourScore(base,it):0;
    if(mode==='match'&&!score)continue;
    if(mode==='replace'&&base.slot&&it.slot&&base.slot!==it.slot)continue;
    list.push({it,score});
  }
  list.sort((a,b)=>b.score-a.score||Number(!!b.it.thumb)-Number(!!a.it.thumb)||String(a.it.name||a.it.id).localeCompare(String(b.it.name||b.it.id)));
  return list;
}
export function openCatalog(ctx,mode){
  if(!['rare','match','replace'].includes(mode))return;
  const st=ctx.store.get(),who=st.who,originalFile=st.file;
  const ar=ctx.host.lang?.()==='ar',tr=(en,a)=>ar?a:en;
  const esc=ctx.esc, name=i=>i?.name||i?.id||tr('Unknown','غير معروف');
  const title={rare:tr('Rare & story pieces','قطع نادرة وملابس المهمات'),match:tr('Matching pieces','قطع متناسقة'),replace:tr('Fitting room','غرفة القياس')}[mode];
  const dlg=document.createElement('dialog');dlg.className='mazen-catalog';dlg.setAttribute('data-no-i18n','');dlg.dir=ar?'rtl':'ltr';
  const worn=ctx.store.outfit(who).pieces;
  let anchor=worn.some(p=>p.id===st.selected)?st.selected:worn.at(-1)?.id||'',page=0,list=[];
  dlg.innerHTML='<h3>'+esc(title)+'</h3><p>'+esc(mode==='rare'?tr('Catalogue tags: story, NPC and try-on. Rarity and appearance on PS5 are not guaranteed.','من تصنيفات المهمات وملابس NPC والتجريبية. الندرة وظهورها على PS5 ليست مضمونة.'):mode==='replace'?tr('Replace only the selected piece. Other pieces remain unchanged.','استبدل القطعة المختارة فقط، دون تغيير بقية الطقم.'):tr('Matching colour families, with no predicted removal of other clothes.','ألوان متناسقة، ولا يُقترح حذف أي قطعة أخرى.'))+'</p><div class="mc-controls">'+(mode==='rare'?'':'<select data-mc-anchor aria-label="'+esc(tr('Select worn piece','اختر قطعة من الطقم'))+'">'+worn.map(p=>'<option value="'+esc(p.id)+'" '+(p.id===anchor?'selected':'')+'>'+esc(name(ctx.data.item(p.id,who)||p))+'</option>').join('')+'</select>')+'<input type="search" data-mc-q placeholder="'+esc(tr('Search catalogue','ابحث في الكتالوج'))+'"><button type="button" data-mc-close>'+esc(tr('Close','إغلاق'))+'</button></div><p data-mc-count role="status"></p><div class="mc-grid" data-mc-grid></div><div class="mc-controls"><button type="button" data-mc-prev>'+esc(tr('Previous','السابق'))+'</button><button type="button" data-mc-next>'+esc(tr('Next','التالي'))+'</button></div>';
  const q=s=>dlg.querySelector(s);
  function thumb(i){
    const t=i.thumb;if(!t)return '<span class="mc-thumb">'+esc(tr('No image','لا توجد صورة'))+'</span>';
    if(t.url)return '<img class="mc-thumb" loading="lazy" alt="" src="'+esc(t.url)+'">';
    if(t.sheet&&t.w&&t.h){const scale=72/t.w;return '<span class="mc-thumb" style="background-image:url(&quot;'+esc(t.sheet)+'&quot;);background-position:'+(-t.x*scale)+'px '+(-t.y*scale)+'px;background-size:'+t.sw*scale+'px '+t.sh*scale+'px"></span>';}
    return '<span class="mc-thumb">'+esc(tr('No image','لا توجد صورة'))+'</span>';
  }
  function render(){
    const off=page*24;
    q('[data-mc-count]').textContent=String(list.length)+' '+tr('catalogue options','خيار في الكتالوج')+' · '+tr('Draft only; Write to save manually.','معاينة فقط، احفظ يدويًا باستخدام Write.');
    q('[data-mc-grid]').innerHTML=list.slice(off,off+24).map(({it})=>'<article class="mc-card">'+thumb(it)+'<b>'+esc(name(it))+'</b><small>'+esc(it.colour?.name||it.fits||'')+'</small><button type="button" data-mc-id="'+it.id+'">'+esc(mode==='replace'?tr('Replace','استبدال'):tr('Try on','جرّب القطعة'))+'</button></article>').join('');
    q('[data-mc-prev]').disabled=page<=0;q('[data-mc-next]').disabled=off+24>=list.length;
  }
  function refresh(){page=0;list=results(ctx,who,mode,anchor,q('[data-mc-q]').value.trim());render();}
  q('[data-mc-anchor]')?.addEventListener('change',e=>{anchor=e.target.value;refresh();});
  let timer=0;q('[data-mc-q]').addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(refresh,150);});
  dlg.addEventListener('click',e=>{
    const b=e.target.closest('button');if(!b)return;
    if(b.hasAttribute('data-mc-close')){dlg.close();return;}
    if(b.hasAttribute('data-mc-prev')){if(page>0)page--;render();return;}
    if(b.hasAttribute('data-mc-next')){if((page+1)*24<list.length)page++;render();return;}
    if(!HEX.test(b.dataset.mcId||''))return;
    const now=ctx.store.get();
    if(now.file!==originalFile||now.who!==who){dlg.close();return;}
    if(ctx.builder.mazenApply(b.dataset.mcId,who,mode,anchor)){dlg.close();return;}
    q('[data-mc-count]').textContent=tr('The current outfit or compatibility changed. Choose another piece.','تغير الطقم أو التوافق. اختر قطعة أخرى.');
  });
  dlg.addEventListener('close',()=>{clearTimeout(timer);dlg.remove();},{once:true});
  // The dialog is owned by the wardrobe and is removed if it unmounts.
  (ctx.root||document.querySelector('.wdx')||document.body).append(dlg);dlg.showModal();refresh();
}
