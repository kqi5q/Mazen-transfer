  // MAZEN vehicle gallery. The engine stores validated, identity-free Save Garage codes.
  const VG = {rows: null, backup: null};
  let vgReadId=0;
  const vgSay = (en, ar) => document.documentElement.lang?.toLowerCase().startsWith('ar') ? ar : en;
  const vgLocal = () => Boolean(S.state?.localEdit && S.state?.selectionId);
  function vgContext(s) { return JSON.stringify([S.state?.selectionId, s?.file]); }
  async function vgRequest(s, action, extra = {}) {
    const ctx = vgContext(s);
    const r = await api('/api/mazen-vehicle-gallery', {file:s.file, selectionId:S.state.selectionId, action, ...extra});
    if (ctx !== vgContext(slotOf(S.slot))) return false;
    if (r.refused) { toast(vgSay('Vehicle gallery refused: ', 'تعذر حفظ السيارة: ') + vshSays(r.refused), 'error'); return false; }
    VG.rows = r.vehicles; VG.backup = r.backup;
    return true;
  }
  function vgHTML(s, X) {
    if (!vgLocal()) return '';
    const label = (en, ar) => esc(vgSay(en, ar));
    const rows = VG.rows?.map(x => {
      const m = X.byId.get(x.model);
      return `<li>${m ? gaPicImg(m) : ''}<span class="nm" data-no-i18n>${esc(m?.label || x.model)}</span>
        <button class="btn small" data-act="vsh-gallery-preview" data-id="${esc(x.id)}">${label('Preview in this save','معاينة في هذه التخزينة')}</button>
        <button class="btn small quiet" data-act="vsh-gallery-delete" data-id="${esc(x.id)}">${label('Remove from gallery','حذف من المعرض')}</button></li>`;
    }).join('');
    return `<div class="group vsh"><div class="section-head"><h3>${label('My vehicle gallery','معرض سياراتي')}</h3>
      <p>${label('Keep your actual vehicle builds, without trackers, cargo or save identities. Preview only in an unused garage slot. Experimental on PS5.','احتفظ بتعديلات سياراتك الفعلية، دون أجهزة التعقب أو الحمولة أو معرّفات التخزينة. المعاينة في خانة قراج شاغرة فقط. تجريبي على PS5.')}</p></div>
      <div class="row"><button class="btn small" data-act="vsh-gallery-list">${label('Refresh gallery','تحديث المعرض')}</button>
      <button class="btn small" data-act="vsh-gallery-backup">${label('Export gallery JSON','تصدير المعرض JSON')}</button>
      <button class="btn small" data-act="vsh-gallery-import">${label('Import gallery JSON','استيراد المعرض JSON')}</button></div>
      ${VG.rows === null ? `<p class="note">${label('Refresh to open your gallery. Save vehicles from the Share menu.','اضغط تحديث لفتح المعرض. احفظ السيارة من قائمة المشاركة.')}</p>` : rows ? `<ul class="vsh-list">${rows}</ul>` : `<p class="note">${label('No saved vehicles.','لا توجد سيارات محفوظة.')}</p>`}</div>`;
  }
  function vgBackupDialog(s, importing) {
    const d = document.createElement('dialog');
    d.className = 'dialog';
    d.innerHTML = `<div class="dialog-box"><h2>${esc(vgSay(importing?'Import gallery':'Export gallery',importing?'استيراد المعرض':'تصدير المعرض'))}</h2><textarea rows="8" dir="ltr" style="width:100%" ${importing?'':'readonly'}></textarea><div class="dialog-actions"><button class="btn primary">${esc(vgSay(importing?'Merge gallery':'Select to copy',importing?'دمج المعرض':'تحديد للنسخ'))}</button><button class="btn quiet">${esc(vgSay('Close','إغلاق'))}</button></div></div>`;
    const box = d.querySelector('textarea'), [apply, close] = d.querySelectorAll('button');
    box.value = importing ? '' : JSON.stringify(VG.backup);
    const ctx = vgContext(s);
    apply.onclick = async () => {
      if (!importing) { box.focus(); box.select(); return; }
      if (ctx !== vgContext(slotOf(S.slot))) { d.close(); return; }
      apply.disabled = true;
      try { if (await vgRequest(s,'import',{backup:box.value})) {d.close(); gaRender();} }
      catch { toast(vgSay('Could not import gallery','تعذر استيراد المعرض'), 'error'); }
      finally {apply.disabled = false;}
    };
    close.onclick = ()=>d.close(); d.onclose = ()=>d.remove();
    document.body.append(d); d.showModal();
  }
  function vgFreeTarget(file, target) {
    if (!target?.startsWith('s:') || vshParking(target)) return false;
    const spot = target.slice(2);
    if ((S.garage[file]?.vehicles || []).some(v => v.spotId === spot)) return false;
    return vshTargets(file, gaPlan(file)).free.some(o => o.id === target);
  }
