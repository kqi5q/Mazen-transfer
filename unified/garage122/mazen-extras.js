const whoNames={lucia:['Lucia','لوسيا'],jason:['Jason','جيسون']};
const colours=[['black','أسود','Black'],['white','أبيض','White'],['red','أحمر','Red'],['blue','أزرق','Blue'],['green','أخضر','Green'],['grey','رمادي','Grey'],['beige','بيج','Beige'],['brown','بني','Brown'],['pink','وردي','Pink'],['purple','بنفسجي','Purple']];
export function openExtra(ctx,mode,{alive,makeDraft}){
  const file=ctx.host.file?.(),who=ctx.store.get().who,ar=ctx.host.lang?.()==='ar',t=(en,a)=>ar?a:en,esc=ctx.esc;
  const label=w=>whoNames[w][ar?1:0],name=(id,w)=>ctx.data.item(id,w)?.name||id;
  const dlg=document.createElement('dialog');dlg.className='mazen-catalog';dlg.dir=ar?'rtl':'ltr';dlg.setAttribute('data-no-i18n','');
  const title={colour:t('Copy and recolour outfit','نسخ الطقم وتغيير ألوانه'),pair:t('Matching duo','تطقيم جيسون ولوسيا'),report:t('Piece compatibility report','تقرير توافق القطع'),photo:t('Export 3D photo','تصدير صورة 3D')}[mode];
  if(!title)return;
  dlg.innerHTML='<h3>'+esc(title)+'</h3><div data-mx-content></div><p role="status" data-mx-status></p><button type="button" data-mx-close>'+esc(t('Close','إغلاق'))+'</button>';
  const q=s=>dlg.querySelector(s),content=q('[data-mx-content]'),status=s=>q('[data-mx-status]').textContent=s,valid=()=>dlg.open&&alive()&&ctx.host.file?.()===file;
  let url='',generated=null,base=null,busy=false;
  const select=(attr,rows)=>'<select '+attr+'>'+rows.map(([k,n])=>'<option value="'+esc(k)+'">'+esc(n)+'</option>').join('')+'</select>';
  const btn=(k,txt)=>'<button type="button" data-mx="'+k+'">'+esc(txt)+'</button>';
  function showPlan(){
    const c=q('[data-mx-colour]').value,p=ctx.builder.mazenRecolourPlan(c,who);
    q('[data-mx-plan]').innerHTML='<p>'+esc(t('Available colour changes: ','تغييرات اللون المتوفرة: ')+p.replaced.length+' / '+(p.replaced.length+p.unchanged.length))+'</p><ul>'+p.replaced.map(([a,b])=>'<li>'+esc(name(a,who))+' → '+esc(name(b,who))+'</li>').join('')+'</ul>';
    q('[data-mx="recolour"]').disabled=!p.replaced.length;
  }
  if(mode==='colour'){
    content.innerHTML='<p>'+esc(t('Only known colours of the same clothing model are used; unavailable pieces stay unchanged. Your original save stays unchanged. Choose another slot with Write if keeping both.','تتغير فقط ألوان نفس موديل القطعة المعروفة. القطع غير المتوفرة تبقى كما هي. الأصل محفوظ، اختر خانة أخرى عند Write إذا أردت الاحتفاظ بالطقمين.'))+'</p>'+select('data-mx-colour',colours.map(x=>[x[0],x[ar?1:2]]))+'<div data-mx-plan></div>'+btn('recolour',t('Use recoloured draft','اعتماد مسودة الألوان'));
    q('[data-mx-colour]').onchange=showPlan;showPlan();
  }
  if(mode==='report'){
    const rows=ctx.store.outfit(who).pieces.map(p=>{const i=ctx.data.item(p.id,who),s=ctx.builder.status(p.id,who);return {p,i,s};});
    const risky=rows.filter(x=>!['safe','added','kept'].includes(x.s)||!x.i?.m3d);
    content.innerHTML='<p>'+esc(t('Local evidence only; a passed check does not prove appearance in-game.','هذا تقرير أدلة محلية فقط؛ نجاح الفحص لا يثبت الظهور داخل اللعبة.'))+'</p><p>'+esc(t('Needs attention: ','تحتاج مراجعة: ')+risky.length+' / '+rows.length)+'</p><ul>'+rows.map(({p,i,s})=>'<li><b>'+esc(name(p.id,who))+'</b> · '+esc(s)+' · '+esc(!i?.m3d?t('No available 3D model','لا يوجد مجسم متاح'):t('3D model available','مجسم متاح'))+(p.hidden?' · '+esc(t('Hidden in preview','مخفية في المعاينة')):'')+'</li>').join('')+'</ul>';
  }
  if(mode==='pair'){
    content.innerHTML='<p>'+esc(t('Same style and palette, separate validated drafts. Write each character manually.','نفس الستايل والألوان، مسودتان منفصلتان بفحص المحرك. احفظ كل شخصية باستخدام Write.'))+'</p>'+select('data-mx-style',[['Black streetwear outfit','أسود / ستريت'],['Black military tactical outfit','عسكري أسود'],['Luxury formal outfit','رسمي فاخر'],['Street gang outfit','عصابات'],['Urban sporty outfit','رياضي']].map(x=>[x[0],ar?x[1]:x[0]]))+select('data-mx-palette',colours.map(x=>[x[0],x[ar?1:2]]))+btn('generate',t('Generate two outfits','ولّد طقمين'))+'<div data-mx-pair></div>';
  }
  if(mode==='photo'){content.innerHTML='<p>'+esc(t('Capture the current 3D view as a portrait PNG.','تصدير صورة PNG عمودية من المجسم الحالي.'))+'</p>'+btn('capture',t('Capture photo','التقاط صورة'))+'<div data-mx-image></div>';}
  dlg.addEventListener('click',async e=>{
    const b=e.target.closest('button');if(!b)return;
    if(b.hasAttribute('data-mx-close')){dlg.close();return;}
    if(!valid()||busy)return;
    const key=b.dataset.mx;
    if(key==='recolour'){
      if(ctx.store.get().who!==who){dlg.close();return;}
      if(ctx.builder.mazenRecolour(q('[data-mx-colour]').value,who)){dlg.close();ctx.announce(t('Recoloured draft ready. Save manually.','المسودة جاهزة، احفظ يدويًا.'));}
      return;
    }
    if(key==='wear-pair'&&generated){
      if(['lucia','jason'].some(w=>JSON.stringify(ctx.store.outfit(w))!==base[w])){status(t('The existing draft changed. Generate again.','تغيرت إحدى المسودتين. أعد التوليد.'));return;}
      // Validate both targets before committing either; no file or engine Write calls.
      const next={};for(const w of ['lucia','jason'])next[w]=makeDraft(ctx.store.outfit(w),generated[w].target,!!generated[w].allowUntested,[]);
      for(const w of ['lucia','jason'])ctx.store.commit(next[w],{who:w,label:'Matching duo'});
      ctx.store.set({selected:null,hover:null});dlg.close();ctx.announce(t('Both outfits staged. Write each separately.','الطقمين جاهزين، احفظ كل شخصية بشكل منفصل.'));return;
    }
    if(key==='generate'){
      if(!ctx.host.mazenPair){status(t('The local engine is unavailable.','المحرك المحلي غير متاح.'));return;}
      busy=true;b.disabled=true;generated=null;q('[data-mx-pair]').textContent='';status(t('Generating and checking both outfits…','جاري توليد وفحص الطقمين…'));
      try{
        base=Object.fromEntries(['lucia','jason'].map(w=>[w,JSON.stringify(ctx.store.outfit(w))]));
        const p=await ctx.host.mazenPair(q('[data-mx-style]').value+' '+q('[data-mx-palette]').value+' matching colour scheme',valid);
        if(!valid())return;
        if(!p.lucia?.verifiedRoundTrip||!p.jason?.verifiedRoundTrip)throw Error('Unverified pair');
        // Both target shapes checked now, and again before commit.
        for(const w of ['lucia','jason'])makeDraft(ctx.store.outfit(w),p[w].target,!!p[w].allowUntested,[]);
        generated=p;
        q('[data-mx-pair]').innerHTML=['lucia','jason'].map(w=>'<h4>'+esc(label(w))+'</h4><ul>'+p[w].pieces.map(i=>'<li>'+esc(i.name||i.id)+' · '+esc(i.color||'')+'</li>').join('')+'</ul><p>'+esc(t('Colour mismatches / omissions: ','قطع أو ألوان غير مطابقة: ')+(p[w].omissions||[]).length)+'</p>').join('')+btn('wear-pair',t('Wear both drafts','لبّس الشخصيتين'));
        status(t('Both passed a local round trip. Check appearance manually.','نجح الفحص المحلي للطقمين. تحقق من الشكل يدويًا.'));
      }catch(err){if(valid())status(String(err?.message||err));}
      finally{busy=false;b.disabled=false;}
      return;
    }
    if(key==='capture'){
      busy=true;b.disabled=true;status(t('Rendering…','جاري التصوير…'));
      try{
        const blob=await ctx.lighting.capture({aspect:'4:5',long:1600,hq:false});
        if(!valid())return;if(!blob||!blob.size)throw Error(t('3D photo unavailable.','المجسم غير جاهز للتصوير.'));
        if(url)URL.revokeObjectURL(url);url=URL.createObjectURL(blob);
        const box=q('[data-mx-image]');box.innerHTML='<img style="max-width:100%;max-height:48dvh;display:block;margin:auto" alt="" src="'+url+'"><a class="btn" href="'+url+'" download="MAZEN-'+who+'-outfit.png">'+esc(t('Download PNG','تحميل PNG'))+'</a>';
        status(t('Preview ready. Download PNG.','الصورة جاهزة، اضغط تحميل.'));
      }catch(err){if(valid())status(String(err?.message||err));}
      finally{busy=false;b.disabled=false;}
    }
  });
  dlg.addEventListener('close',()=>{if(url)setTimeout(()=>URL.revokeObjectURL(url),3000);dlg.remove();},{once:true});
  ctx.root.append(dlg);dlg.showModal();
}
