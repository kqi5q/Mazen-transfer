/* MAZEN-ST local Smart Tools, separate from existing wardrobe and garage editors. GPL v3. */
(() => {
  'use strict';
  let adapter, dlg;
  const ar = () => /^ar/i.test(document.documentElement.lang || '');
  const tr = (en, arabic) => ar() ? arabic : en;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const labels = {
    money:['Money (normal game caps)','الأموال (حدود اللعبة المعتمدة)'],
    health:['Health and armour','الصحة والدرع'],
    ammo:['Full supported ammo','الذخيرة الكاملة المدعومة'],
    weapons:['Available standard weapons','الأسلحة العادية المتاحة'],
    gold:['Compatible gold plating','الطلاء الذهبي المتوافق'],
    consumables:['Consumables','المستهلكات'],
    garages:['Fill existing free garage spots','تعبئة خانات القراجات الفارغة'],
    skills:['Supported character skills and meter','مهارات الشخصيات والطاقة المدعومة']
  };
  const categories={auto:['Understand description','فهم الوصف'],all:['All supported','جميع المدعوم'],sports:['Sports / supercars / muscle','رياضية وفائقة وعضلية'],pickup:['Pickups','بيك أب'],offroad:['Off-road / SUVs','دفع رباعي'],bike:['Motorcycles','دراجات'],quad:['ATV / quad','رباعية العجلات'],armored:['Armored / military','مدرعة وعسكرية'],aircraft:['Aircraft (experimental call only)','طائرات (استدعاء تجريبي فقط)'],luxury:['Luxury','فخمة']};
  const colors={'':['Keep original / infer from description','الأصل / استنتاج من الوصف'],black:['Black','أسود'],white:['White','أبيض'],red:['Red','أحمر'],blue:['Blue','أزرق'],green:['Green','أخضر'],silver:['Silver','فضي']};
  const options = o => Object.entries(o).map(([id,p])=>'<option value="'+esc(id)+'">'+esc(tr(...p))+'</option>').join('');
  const button=(id,label,cls='')=>'<button type="button" class="mt-btn '+cls+'" id="'+id+'">'+esc(label)+'</button>';
  const check=(id,en,a)=>'<label class="mt-check"><input type="checkbox" id="'+id+'"><span>'+esc(tr(en,a))+'</span></label>';
  const status=(el,msg,kind='')=>{el.className='mt-status '+kind;el.textContent=msg;};
  const reason=e=>{const code=e?.code || e?.message || 'request_failed'; const known={
    smart_existing_edits:['This category already has a saved edit. Export/reopen the edited save to avoid overwriting it.','توجد تعديلات محفوظة في هذا القسم. افتح النسخة المعدّلة من جديد لتجنب استبدالها.'],
    selection_changed:['Save or selection changed. Preview again.','تغيرت التخزينة أو الاختيار. أعد المعاينة.'],
    unsupported_save_layout:['The layout is not supported for this selection.','بنية التخزينة لا تدعم هذا الاختيار.'],
    busy:['Another save operation is running.','هناك عملية حفظ جارية.'],
    request_failed:['Connection interrupted. Check state; no automatic write retry.','انقطع الاتصال. تحقق من حالة الحفظ؛ لا إعادة تلقائية للكتابة.']
  };return [known[code]?tr(...known[code]):code,e?.detail].filter(Boolean).join(': ');};
  const currentMatches=ctx=>{const c=adapter.current();return c && c.file===ctx.file && c.selectionId===ctx.selectionId && !c.dirty && !c.busy;};
  function open(mode){
    let ctx=adapter?.current();
    if(!ctx)return;
    if(dlg?.open)dlg.close();
    dlg=document.createElement('dialog');
    const dialog=dlg;
    dlg.className='mazen-tools';dlg.dir=ar()?'rtl':'ltr';dlg.setAttribute('aria-label',mode==='garage'?'Smart Garage':'Smart Max');
    const title=mode==='garage'?'Smart Garage':'Smart Max';
    dlg.innerHTML='<div class="mt-layout"><header class="mt-head"><div><h2>'+title+'</h2><p>'+esc(tr('Local catalogue • real engine • preview before saving','كتالوج حقيقي • محرك محلي • معاينة قبل الحفظ'))+'</p></div>'+button('mt-close','✕')+'</header><main class="mt-scroll"><p class="mt-status" id="mt-status" role="status"></p><div id="mt-form" class="mt-section"></div><section id="mt-result" class="mt-section" hidden></section></main><footer class="mt-footer">'+button('mt-preview',tr('Preview changes','معاينة التعديلات'),'primary')+button('mt-apply',tr('Apply selected changes','تطبيق التعديلات المحددة'))+'</footer></div>';
    document.body.appendChild(dlg);dlg.showModal();
    const $=id=>dialog.querySelector('#'+id), st=$('mt-status'), form=$('mt-form'), result=$('mt-result'), apply=$('mt-apply'), preview=$('mt-preview');
    let ticket=null, plan=null, catalog=[], spots=[], busy=false;
    const checked=id=>$(id)?.checked===true, val=id=>$(id)?.value || '';
    const invalid=()=>{ticket=null;plan=null;apply.disabled=true;};
    const setBusy=(on)=>{busy=on;preview.disabled=on;apply.disabled=on || !ticket; form.inert=on;};
    apply.disabled=true;
    dialog.addEventListener('close',()=>{dialog.remove();}, {once:true});
    $('mt-close').onclick=()=>{if(!busy)dlg.close();};
    dlg.addEventListener('cancel',e=>{if(busy)e.preventDefault();});
    if(ctx.dirty||ctx.busy){
      status(st,tr('Save or discard the current manual edits first; Smart Tools will never overwrite an unsaved draft.','احفظ أو ألغِ تعديلاتك اليدوية أولاً. الأدوات الذكية لن تستبدل المسودة غير المحفوظة.'),'mt-warn');
      preview.disabled=true;form.hidden=true;return;
    }
    status(st,tr('Selected save: ','التخزينة المحددة: ')+ctx.file);
    if(mode==='max'){
      form.innerHTML='<h3>'+esc(tr('Choose independent changes','اختر تعديلاتك بشكل مستقل'))+'</h3><p class="mt-note">'+esc(tr('Nothing selected by default. No story or mission completion commands. Engine discovery counters may update to reflect new owned items.','لا يوجد خيار محدد مسبقاً. لن يتم تغيير المهمات أو تقدم القصة؛ قد تُحدَّث إحصاءات الاكتشاف المرتبطة بالأغراض الجديدة.'))+'</p>'+
        Object.entries(labels).map(([k,v])=>check('mt-'+k,...v)).join('');
    }else{
      form.innerHTML='<h3>'+esc(tr('Build a coordinated garage','كوّن مجموعة مركبات'))+'</h3><p class="mt-note" id="mt-room">'+esc(tr('Reading current garage…','جارٍ قراءة القراجات…'))+'</p>'+
        '<label class="mt-field">'+esc(tr('Describe the collection','صف مجموعة المركبات'))+'<textarea id="mt-query" maxlength="240" placeholder="'+esc(tr('Black sports cars, pickups, quad bikes…','سيارات رياضية سوداء، بيك أب، دبابات رباعية…'))+'"></textarea></label>'+
        '<div class="mt-grid"><label class="mt-field">'+esc(tr('Type','النوع'))+'<select id="mt-category">'+options(categories)+'</select></label><label class="mt-field">'+esc(tr('Count','العدد'))+'<input type="number" id="mt-count" min="1" max="40" value="5"></label><label class="mt-field">'+esc(tr('Garage','القراج'))+'<select id="mt-property"><option value="">'+esc(tr('Any eligible garage','أي قراج مدعوم'))+'</option></select></label><label class="mt-field">'+esc(tr('Exterior-part finish','لون الأجزاء الخارجية'))+'<select id="mt-colour">'+options(colors)+'</select></label></div>'+
        '<label class="mt-field">'+esc(tr('Rim name (optional)','اسم الجنط (اختياري)'))+'<input id="mt-rims" maxlength="100" placeholder="Sport"></label>'+
        check('mt-performance','Highest named engine/transmission stages','أعلى مراحل المحرك وناقل الحركة المسماة')+
        check('mt-experimental','Allow experimental catalogue builds and call-only aircraft','السماح بالمركبات التجريبية والطائرات بالاستدعاء فقط')+
        check('mt-rare','Prefer rare standout versions when available','تفضيل النسخ النادرة حين تتوفر')+
        check('mt-protection','Request supported experimental protection records (not verified bulletproof in-game)','طلب سجلات الحماية التجريبية المدعومة (لا ضمان ضد الرصاص داخل اللعبة)')+
        '<p class="mt-note">'+esc(tr('A named trim finish is not a body respray. Existing cars are never deleted. For exact body paint or individual customizations, use the existing Car Editor.','لون الأجزاء لا يعني تغيير لون جسم المركبة بالكامل. لن تُحذف أي مركبة موجودة. استخدم محرر السيارة الحالي للألوان والتخصيص الدقيق.'))+'</p>'+
        '<label class="mt-field">'+esc(tr('Find specific models (optional)','ابحث عن مركبات محددة (اختياري)'))+'<input type="search" id="mt-search"></label><div class="mt-pick" id="mt-picks"></div>'+
        '<label class="mt-field">'+esc(tr('Favourite collection','تشكيلة مفضلة'))+'<select id="mt-favs"><option value="">'+esc(tr('Choose a saved collection','اختر تشكيلة محفوظة'))+'</option></select></label><label class="mt-field">'+esc(tr('New favourite name','اسم المفضلة الجديدة'))+'<input id="mt-favname" maxlength="80"></label><div class="mt-actions">'+button('mt-loadfav',tr('Load favourite','تحميل المفضلة'))+button('mt-savefav',tr('Save last preview as favourite','حفظ المعاينة كمفضلة'))+button('mt-delfav',tr('Delete favourite','حذف المفضلة'))+'</div>';
      const picked=new Set();
      const pickList=()=>{
        const q=val('mt-search').trim().toLowerCase(), exp=checked('mt-experimental');
        const shown=catalog.filter(x=>(exp?x.experimentalEligible:x.eligible)&&(!q||(x.label+' '+x.name+' '+x.class).toLowerCase().includes(q)||picked.has(x.model))).slice(0,150);
        $('mt-picks').innerHTML=shown.map(c=>'<label class="mt-check"><input type="checkbox" data-mt-model="'+esc(c.model)+'" '+(picked.has(c.model)?'checked':'')+'><span>'+esc(c.label)+' <small>('+esc(c.class)+')</small></span></label>').join('') || esc(tr('No matching model','لا توجد مركبة مطابقة'));
      };
      form.addEventListener('change',e=>{const id=e.target.dataset.mtModel;if(id){if(e.target.checked){if(picked.size>=40){e.target.checked=false;return;}picked.add(id);}else picked.delete(id);}if(e.target.id==='mt-experimental')pickList();});
      $('mt-search').addEventListener('input',pickList);
      let savedFavorites=[];
      const refreshFavs=()=>{$('mt-favs').innerHTML='<option value="">'+esc(tr('Choose a saved collection','اختر تشكيلة محفوظة'))+'</option>'+savedFavorites.map(f=>'<option value="'+esc(f.id)+'">'+esc(f.name)+'</option>').join('');};
      const favCall=async(body)=>{const r=await adapter.api('/api/mazen-smart/favorites',{file:ctx.file,selectionId:ctx.selectionId,...body});if(r.refused)throw Object.assign(new Error(r.refused),{code:r.refused,detail:r.detail});savedFavorites=r.favorites||[];refreshFavs();};
      favCall({action:'list'}).catch(e=>status(st,reason(e),'mt-warn'));
      $('mt-loadfav').onclick=()=>{const f=savedFavorites.find(x=>x.id===val('mt-favs'));if(!f)return;const r=f.request||{};for(const k of ['query','category','count','property','colour','rims'])if(k in r)$('mt-'+k).value=r[k];for(const k of ['experimental','rare','performance','protection'])$('mt-'+k).checked=r[k]===true;picked.clear();(r.models||[]).forEach(x=>picked.add(x));pickList();invalid();result.hidden=true;};
      $('mt-savefav').onclick=async()=>{if(!plan?.vehicles?.length){status(st,tr('Preview a collection first','عاين التشكيلة أولاً'),'mt-warn');return;}const name=val('mt-favname');if(!name||!name.trim()){status(st,tr('Enter a favourite name','أدخل اسم التشكيلة'),'mt-warn');return;}try{await favCall({action:'save',name:name.trim(),request:{...request(),property:'',models:plan.vehicles.map(x=>x.model),count:plan.vehicles.length}});status(st,tr('Favourite saved locally','حُفظت التشكيلة محلياً'));}catch(e){status(st,reason(e),'mt-warn');}};
      $('mt-delfav').onclick=async()=>{const id=val('mt-favs');if(!id)return;try{await favCall({action:'delete',id});status(st,tr('Favourite removed','حُذفت التشكيلة المحددة'));}catch(e){status(st,reason(e),'mt-warn');}};
      form.__picked=picked;
      setBusy(true);
      adapter.api('/api/garage?file='+encodeURIComponent(ctx.file)).then(g=>{
        if(!currentMatches(ctx))throw new Error('selection_changed');
        catalog=(g.catalogue||[]).filter(c=>c.donor&&!c.edition&&!c.editionCar&&!c.noRecord&&!c.crashWarn).map(c=>({...c,
          eligible:!c.special&&!c.gameBuild&&c.tag!=='garage_unseen'&&!c.callableExp&&c.class!=='Aircraft',
          experimentalEligible:c.class==='Aircraft'?c.callable:!c.special&&!c.callableExp
        }));
        spots=g.spots||[];
        const props=new Map(spots.filter(s=>s.free&&!s.experimental).map(s=>[s.property,s.label]));
        $('mt-property').innerHTML+=Array.from(props.entries()).map(([k,v])=>'<option value="'+esc(k)+'">'+esc(v)+'</option>').join('');
        $('mt-room').textContent=tr('Free eligible spots: ','الخانات الفارغة المدعومة: ')+(g.freeSpots||0)+' • '+tr('Vehicles: ','المركبات: ')+(g.vehicles||[]).length+'/'+g.maxVehicles;
        pickList();
      }).catch(e=>status(st,reason(e),'mt-warn')).finally(()=>setBusy(false));
    }
    const request=()=>mode==='max'?{choices:Object.keys(labels).filter(k=>checked('mt-'+k))}:
      {query:val('mt-query'),category:val('mt-category'),count:Number(val('mt-count')),property:val('mt-property'),colour:val('mt-colour'),rims:val('mt-rims'),experimental:checked('mt-experimental'),rare:checked('mt-rare'),performance:checked('mt-performance'),protection:checked('mt-protection'),models:[...(form.__picked||[])]};
    form.addEventListener('change',e=>{if(!['mt-search','mt-favs','mt-favname'].includes(e.target.id)){invalid();result.hidden=true;}});
    form.addEventListener('input',e=>{if(!['mt-search','mt-favs','mt-favname'].includes(e.target.id)){invalid();result.hidden=true;}});
    preview.onclick=async()=>{
      if(busy||!currentMatches(ctx)){status(st,tr('Save or selection changed; close and reopen this tool.','تغيرت التخزينة أو المسودة؛ أغلق الأداة وافتحها مجدداً.'),'mt-warn');return;}
      invalid();result.hidden=true;setBusy(true);status(st,tr('Checking the real save in memory… Nothing is written.','جارٍ فحص التخزينة فعلياً في الذاكرة… لن تُكتب أي بيانات.'));
      try{
        const p=await adapter.api('/api/mazen-smart/preview',{file:ctx.file,selectionId:ctx.selectionId,mode,request:request()});
        if(p.refused)throw Object.assign(new Error(p.refused),{code:p.refused,detail:p.detail});
        if(!currentMatches(ctx))throw new Error('selection_changed');
        plan=p;ticket=p.ticket;
        const veh=(p.vehicles||[]).map(v=>{
          const m=catalog.find(x=>x.model===v.model)||{model:v.model,label:v.label};
          const img=adapter.image(m);const safe=/^art\/vehicles\/[\w.\-]+$/.test(img||'');
          const warnings=(v.warnings||[]).join(' • ');
          return '<li class="mt-card">'+(safe?'<img loading="lazy" src="'+esc(img)+'" alt="">':'')+'<div><b>'+esc(v.label)+'</b><small>'+esc(v.location)+' • '+esc(v.spot)+'</small>'+(v.experimental?'<small class="mt-warn">'+esc(tr('Experimental','تجريبي'))+'</small>':'')+(warnings?'<small class="mt-warn">'+esc(warnings)+'</small>':'')+'</div></li>';
        }).join('');
        const logs=(p.log||[]).map(x=>'<li>'+esc(x.label||x.step||x.what||'change')+((x.from!=null||x.to!=null)?' · '+esc(x.from)+' → '+esc(x.to):'')+(x.skipped||x.leftOut?' • '+esc(tr('Some parts skipped by engine','قطع رفضها المحرك')):'')+'</li>').join('');
        result.innerHTML='<h3>'+esc(tr('Verified preview','معاينة مفحوصة'))+'</h3>'+(veh?'<ul class="mt-list">'+veh+'</ul>':'')+
          '<p class="mt-note">'+esc(tr('Existing edits are retained. Engine-derived changes are included below.','التعديلات السابقة محفوظة. تعرض القائمة أيضاً التغييرات التابعة التي نفذها المحرك.'))+'</p>'+
          (p.warnings||[]).map(w=>'<p class="mt-warn">'+esc(w)+'</p>').join('')+'<ul class="mt-log">'+logs+'</ul>';
        result.hidden=false;
        status(st,p.changed?tr('Preview ready. Review changes before applying.','المعاينة جاهزة. راجع التغييرات قبل التطبيق.'):tr('No new changes could be applied.','لا توجد تعديلات جديدة قابلة للتطبيق.'));
      }catch(e){status(st,reason(e),'mt-warn');}
      finally{setBusy(false);}
    };
    apply.onclick=async()=>{
      if(busy||!ticket||!currentMatches(ctx))return;
      const token=ticket;ticket=null;setBusy(true);status(st,tr('Applying the reviewed plan once…','جارٍ تطبيق الخطة التي راجعتها مرة واحدة…'));
      try{await adapter.commit({file:ctx.file,selectionId:ctx.selectionId,ticket:token});dialog.close();}
      catch(e){status(st,reason(e)+'\n'+tr('Check the save state before previewing again; writes are not retried automatically.','تحقق من حالة التخزينة قبل المحاولة؛ لا تتم إعادة الكتابة تلقائياً.'),'mt-warn');}
      finally{if(dialog.open)setBusy(false);}
    };
  }
  document.addEventListener('click', e=>{const b=e.target.closest?.('[data-mazen-tools]');if(b){e.preventDefault();open(b.dataset.mazenTools);}});
  window.MazenSmartTools={
    bind(x){adapter=x;},
    entry(){return '<div class="mazen-tools-entry" data-no-i18n><button type="button" data-mazen-tools="garage"><span class="mt-icon">▦</span><span><strong>Smart Garage</strong><small>'+esc(tr('Preview a vehicle collection','معاينة تشكيلة مركبات'))+'</small></span></button><button type="button" data-mazen-tools="max"><span class="mt-icon">↗</span><span><strong>Smart Max</strong><small>'+esc(tr('Selective quick edits','تعديلات سريعة محددة'))+'</small></span></button></div>';}
  };
})();
