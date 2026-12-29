export function openWardrobe123(ctx,mode,alive){
  const f=ctx.host.file?.(),who=ctx.store.get().who,ar=ctx.host.lang?.()==='ar',t=(e,a)=>ar?a:e,esc=ctx.esc;
  const valid=()=>dlg.open&&alive()&&ctx.host.file?.()===f&&ctx.store.get().who===who;
  const dlg=document.createElement('dialog');dlg.className='mazen-catalog';dlg.dir=ar?'rtl':'ltr';dlg.setAttribute('data-no-i18n','');
  const title=mode==='batch'?t('Fill empty outfit slots','تعبئة خانات الأطقم الفارغة'):t('My taste','ذوقي الشخصي');
  dlg.innerHTML='<header><h2>'+esc(title)+'</h2><button type="button" class="btn small" data-close>'+t('Close','إغلاق')+'</button></header><div data-content></div>';
  document.body.append(dlg);dlg.showModal();dlg.addEventListener('close',()=>dlg.remove());
  dlg.querySelector('[data-close]').onclick=()=>dlg.close();
  const body=dlg.querySelector('[data-content]');
  if(mode==='taste'){
    const taste=globalThis.MazenWardrobeTaste;
    function draw(msg=''){
      if(!taste){body.textContent=t('Taste profile unavailable','ملف التفضيلات غير متاح');return;}
      const p=taste.read(),top=o=>Object.entries(o).sort((a,b)=>b[1]-a[1]).slice(0,5).map(([k,v])=>esc(k)+': '+v).join(' · ')||t('None yet','لا توجد بيانات بعد');
      body.innerHTML='<p>'+t('Optional, private and local. Learn only from explicitly saved favourites or outfits you choose to wear/stage. It reorders real verified generator results; no save IDs or prompts are stored.','اختياري ومحلي وخاص. يتعلم من الأطقم التي تختار ارتداءها أو حفظها في المفضلة صراحةً، ويعيد ترتيب النتائج الحقيقية. لا يحفظ بيانات التخزينة أو الوصف.')+'</p><label><input type="checkbox" data-enable '+(p.enabled?'checked':'')+'> '+t('Learn my taste','تعلّم ذوقي')+'</label><p>'+t('Colours','الألوان')+': '+top(p.colors)+'</p><p>'+t('Styles','الأنماط')+': '+top(p.styles)+'</p><button class="btn" data-reset>'+t('Reset learned choices','مسح التفضيلات المكتسبة')+'</button><p role="status">'+esc(msg)+'</p>';
      if(taste.error())body.querySelector('[role="status"]').textContent=t('Profile unavailable; preferences disabled. Reset preserves any corrupt original.','ملف التفضيلات غير متاح؛ تم تعطيل التعلم. إعادة الضبط تحفظ نسخة الأصل التالف.');
      const block=()=>body.querySelectorAll('button,input,textarea').forEach(e=>e.disabled=true);
      body.querySelector('[data-enable]').onchange=async e=>{const checked=e.target.checked;block();const ok=await taste.enable(checked);if(valid())draw(ok?'':t('Storage unavailable','التخزين غير متاح'));};
      body.querySelector('[data-reset]').onclick=async()=>{block();const ok=await taste.reset();if(valid())draw(ok?t('Preferences cleared','تم مسح التفضيلات'):t('Storage unavailable','التخزين غير متاح'));};
      body.insertAdjacentHTML('beforeend','<details><summary>'+t('Move taste preferences','نقل تفضيلات الذوق')+'</summary><button type="button" class="btn" data-export>'+t('Export profile','تصدير الملف')+'</button><textarea data-json rows="4" aria-label="'+t('Profile JSON','ملف التفضيلات JSON')+'"></textarea><button type="button" class="btn" data-review>'+t('Review profile','معاينة الملف')+'</button><p data-review-text></p><button type="button" class="btn" data-import hidden>'+t('Replace taste profile','استبدال ملف التفضيلات')+'</button></details>');
      const area=body.querySelector('[data-json]'),review=body.querySelector('[data-review-text]'),apply=body.querySelector('[data-import]');let pending=null;
      body.querySelector('[data-export]').onclick=()=>{area.value=JSON.stringify(taste.read(),null,2);area.select();pending=null;apply.hidden=true;};
      area.oninput=()=>{pending=null;apply.hidden=true;review.textContent='';};
      body.querySelector('[data-review]').onclick=()=>{try{pending=taste.validate(JSON.parse(area.value));review.textContent=JSON.stringify(pending);apply.hidden=false;}catch{pending=null;apply.hidden=true;review.textContent=t('Invalid taste profile','ملف تفضيلات غير صالح');}};
      apply.onclick=async()=>{if(!pending)return;block();const ok=await taste.restore(pending);if(valid())draw(ok?t('Profile restored','تم استعادة التفضيلات'):t('Storage unavailable; no changes','التخزين غير متاح؛ لم تُحفظ تغييرات'));};
    }
    body.textContent=t('Loading private taste profile…','جاري قراءة ملف الذوق الخاص…');taste?.ready().then(()=>{if(valid())draw();});return;
  }
  body.innerHTML='<p>'+t('Generate 5–10 catalogue-verified outfits for this character. Only originally empty slots are used. Existing outfits, other drafts and pins are not changed.','توليد ٥–١٠ أطقم متوافقة مع الشخصية من الكتالوج. تُستخدم الخانات الفارغة أصلًا فقط؛ تبقى الأطقم والتعديلات الأخرى والقطع المثبتة كما هي.')+'</p><label>'+t('Description','وصف الأطقم')+' <input data-prompt maxlength="200" value="Black streetwear with jacket cargo pants sneakers"></label><label>'+t('Count','العدد')+' <select data-count>'+[5,6,7,8,9,10].map(n=>'<option>'+n+'</option>').join('')+'</select></label><button type="button" class="btn primary" data-generate>'+t('Generate preview','توليد ومعاينة')+'</button><p role="status" data-status></p><div data-rows></div><button type="button" class="btn" data-stage hidden>'+t('Write selected drafts','كتابة الأطقم المحددة كمسودة')+'</button><p>'+t('After staging, manually choose Save edits in the main editor. PS5 appearance is not guaranteed by validation.','بعد كتابة المسودات، اضغط حفظ التعديلات يدويًا داخل المحرر الرئيسي. الفحص لا يضمن ظهور الأطقم داخل PS5.')+'</p>';
  const q=s=>body.querySelector(s),status=s=>{q('[data-status]').textContent=s;};
  let plan=null,busy=false;
  q('[data-generate]').onclick=async()=>{
    if(busy||!valid())return;busy=true;q('[data-generate]').disabled=true;q('[data-stage]').hidden=true;q('[data-rows]').textContent='';plan=null;status(t('Reading and verifying real catalogue outfits…','جاري قراءة الأطقم والتحقق من الكتالوج…'));
    try{
      plan=await ctx.host.mazenBatch(who,Number(q('[data-count]').value),q('[data-prompt]').value,valid);
      if(!valid())return;
      q('[data-rows]').innerHTML=plan.rows.map(r=>'<details><summary><label><input type="checkbox" data-slot="'+esc(r.slot)+'" checked> '+t('Slot','خانة')+' '+r.number+' · '+r.variant.pieces.length+' '+t('pieces','قطع')+'</label></summary><ul>'+r.variant.pieces.map(p=>'<li>'+esc(p.name)+' · '+esc(p.color||t('unknown colour','لون غير مؤكد'))+'</li>').join('')+'</ul></details>').join('');
      status(plan.rows.length>=5?t('Review the pieces, then mark 5–10 outfits.','راجع القطع ثم اختر ٥–١٠ أطقم.'):t('Fewer than 5 safe distinct outfits found. Change description or free more slots. Nothing changed.','وجدنا أقل من ٥ أطقم مختلفة آمنة. غيّر الوصف أو وفّر خانات فارغة. لم يتغير شيء.'));
      q('[data-stage]').hidden=plan.rows.length<5;
    }catch(e){if(valid())status(String(e.message||e));}finally{busy=false;if(valid())q('[data-generate]').disabled=false;}
  };
  q('[data-stage]').onclick=async()=>{
    if(busy||!valid()||!plan)return;
    const selected=[...body.querySelectorAll('[data-slot]:checked')].map(x=>x.dataset.slot);
    busy=true;q('[data-stage]').disabled=true;q('[data-generate]').disabled=true;status(t('Rechecking every selected slot and the combined edit…','إعادة التحقق من الخانات والتعديلات مجتمعة…'));
    try{const n=await ctx.host.mazenBatchStage(plan,selected,valid);if(!valid())return;status(t('Drafts staged: ','تم تجهيز المسودات: ')+n+' — '+t('Manually Save edits now.','احفظ التعديلات يدويًا الآن.'));q('[data-stage]').hidden=true;plan=null;ctx.announce?.(t('Outfit drafts ready for Save edits','مسودات الأطقم جاهزة للحفظ'));}
    catch(e){if(valid())status(String(e.message||e));}
    finally{busy=false;if(valid()){q('[data-stage]').disabled=false;q('[data-generate]').disabled=false;}}
  };
}
