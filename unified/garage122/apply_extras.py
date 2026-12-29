"""Additional approved draft-only wardrobe features."""
from pathlib import Path
import sys, shutil
ui=Path(sys.argv[1]).resolve()/'ui'
here=Path(__file__).resolve().parent
def patch(name,pairs):
 p=ui/name;s=p.read_text()
 for a,b in pairs:
  if s.count(a)!=1:raise RuntimeError(f'{name}: anchor {a[:90]} count {s.count(a)}')
  s=s.replace(a,b)
 p.write_text(s)
patch('wardrobe/builder.js',[
('  return {mount, apply, undo, redo, diff, asSaved, target, status, check, stage, blockers, mazenCandidate, mazenApply, dispose};','''  function mazenRecolourPlan(family,w){
    const o=now(w),used=new Set(o.pieces.map(p=>p.id)),replaced=[],unchanged=[];
    const pieces=o.pieces.map(p=>{
      const it=item(p.id,w);
      if(it?.colour?.family===family){unchanged.push(p.id);return p;}
      const cand=(it?.colours||[]).find(id=>{
        const x=item(id,w);
        return x&&x.model===it.model&&x.colour.family===family&&!used.has(id)&&gameState(id,w)&&
          ['safe','added'].includes(estimate(id,w).s)&&!o.pieces.some(q=>q.id!==p.id&&clash(id,q.id,w)&&clash(id,q.id,w)!=='layer');
      });
      if(!cand){unchanged.push(p.id);return p;}
      used.add(cand);replaced.push([p.id,cand]);return {...p,id:cand,state:gameState(cand,w)};
    });
    return {outfit:{...o,pieces},replaced,unchanged};
  }
  function mazenRecolour(family,w){
    if(w!==who_())return false;
    const plan=mazenRecolourPlan(family,w);
    return !!plan.replaced.length&&apply({type:'load',who:w,colour:true,outfit:plan.outfit});
  }
  return {mount, apply, undo, redo, diff, asSaved, target, status, check, stage, blockers, mazenCandidate, mazenApply, mazenRecolourPlan, mazenRecolour, dispose};''')])
patch('wardrobe/data.js',[
('  function hay(C, x) {','''  const mazenAliases={
    tops:'ملابس علوية تيشيرت قميص',bottoms:'بنطلون سروال تنورة',shoes:'حذاء جزمة شوز جزم',hats:'قبعة طاقية خوذة ماسك قناع',
    glasses:'نظارة نظارات',jewellery:'اكسسوارات مجوهرات',hair:'شعر',full:'طقم بدلة فستان',under:'ملابس داخلية',
    armour:'درع واقي صدري',helmet:'خوذة',hat:'قبعة كاب طاقية',mask:'ماسك قناع',gloves:'قفاز قفازات',belt:'حزام',
    watch:'ساعة',necklace:'سلسلة عقد',bracelet:'سوار',ring:'خاتم',boots:'جزمة بوت حذاء',pants:'بنطلون',trousers:'بنطلون سروال',
    jacket:'جاكيت معطف',shirt:'قميص',tshirt:'تيشيرت',hoodie:'هودي',shorts:'شورت',bag:'حقيبة شنطة',skirt:'تنورة',
    black:'اسود أسود',white:'ابيض أبيض',grey:'رمادي',red:'احمر أحمر',blue:'ازرق أزرق',green:'اخضر أخضر',beige:'بيج',
    brown:'بني',pink:'وردي',purple:'بنفسجي',yellow:'اصفر أصفر',orange:'برتقالي',metal:'معدني فضي ذهبي'};
  function hay(C, x) {'''),
('    const words = [local.names?.[x.id], x.n, x.cn, x.lb, x.k, sub, cat, ...x.fs, x.id];','''    const words = [local.names?.[x.id], x.n, x.cn, x.lb, x.k, sub, cat, ...x.fs, x.id, mazenAliases[x.c], mazenAliases[x.s], ...x.fs.map(f=>mazenAliases[f])];
    if(x.n){const t=tr(x.n);if(t&&t!==x.n)words.push(t);}''')])
patch('wardrobe/browse.js',[
("    apply();\n  }\n\n  function dispose() {","""    apply();
    if(lang()==='ar')data()?.names?.([],who()).then(()=>{if(el)refresh();}).catch(()=>{});
  }

  function dispose() {"""),
('        <button type="button" class="btn small" data-mazen-catalog="replace">${lang()===\'ar\'?\'غرفة القياس\':\'Fitting room\'}</button>', '''        <button type="button" class="btn small" data-mazen-catalog="replace">${lang()==='ar'?'غرفة القياس':'Fitting room'}</button>
        <button type="button" class="btn small" data-mazen-extra="colour">${lang()==='ar'?'تلوين الطقم':'Recolour outfit'}</button>
        <button type="button" class="btn small" data-mazen-extra="pair">${lang()==='ar'?'تطقيم الشخصيتين':'Matching duo'}</button>
        <button type="button" class="btn small" data-mazen-extra="report">${lang()==='ar'?'تقرير القطع':'Piece report'}</button>
        <button type="button" class="btn small" data-mazen-extra="photo">${lang()==='ar'?'تصدير صورة':'Export photo'}</button>''')])
patch('wardrobe/index.js',[
("    const mc=t.closest?.('[data-mazen-catalog]');",'''    const mx=t.closest?.('[data-mazen-extra]');
    if(mx){import('./mazen-extras.js'+v).then(m=>{if(current===me)m.openExtra(ctx,mx.dataset.mazenExtra,{alive:()=>current===me,makeDraft:smartOutfitDraft});}).catch(err=>ctx.announce(String(err)));return;}
    const mc=t.closest?.('[data-mazen-catalog]');''')])
patch('app.js',[
('      lastCheck: () => OE.check[file()] || null,','''      // Both variants are read-only validated with the same local Studio transport.
      mazenPair: async (prompt,alive) => {
        const f=file(),selection=S.state?.selectionId;
        const ok=()=>alive()&&file()===f&&S.state?.selectionId===selection&&!running();
        if(!f||!selection||!window.SGSmartOutfit||!ok())throw Error('Open a supported save first.');
        await oeLoad(f);
        const pair={};
        for(const who of ['lucia','jason']){
          if(!ok())throw Error('Save selection changed.');
          const c=oeChar(f,who);
          if(!c||c.problem)throw Error('Character data unavailable: '+who);
          const slots=c.slots.filter(x=>x.listed!==false&&!x.unknown&&x.slot!==c.current?.slot&&!oeStaged(f,who,x.slot));
          const slot=(slots.find(x=>oeFree(f,who,c,x))||slots[0])?.slot;
          if(!slot)throw Error('No validation slot: '+who);
          const r=await window.SGSmartOutfit.transport('/api/smart-outfit/generate',{file:f,selectionId:selection,who,slot,prompt,level:'Normal',density:65,seed:1},ok);
          const v=(r?.variants||[]).filter(x=>x.verifiedRoundTrip===true).sort((a,b)=>(b.matchedColors||0)-(a.matchedColors||0))[0];
          if(!v)throw Error('No verified outfit: '+who);
          pair[who]=v;
        }
        if(!ok())throw Error('Save selection changed.');
        return pair;
      },
      lastCheck: () => OE.check[file()] || null,''')])
shutil.copy2(here/'mazen-extras.js',ui/'wardrobe/mazen-extras.js')
print('Approved colour-only draft, Arabic search, outfit photo, piece evidence report and paired outfit suggestions applied')

# New builder labels are genuine localized strings in every upstream language.
# The custom Arabic/English overlay still owns its visible UI localization.
translations={
 'ar':('غرفة القياس','قطع متناسقة'),
 'de':('Umkleidekabine','Passendes Kleidungsstück finden'),
 'es':('Probador','Buscar una prenda a juego'),
 'fr':('Cabine d’essayage','Trouver une pièce assortie'),
 'hu':('Próbafülke','Hozzáillő ruhadarab keresése'),
 'it':('Camerino','Trova un capo da abbinare'),
 'ja':('試着室','合わせるアイテムを探す'),
 'ko':('피팅룸','어울리는 의상 찾기'),
 'nl':('Paskamer','Bijpassend kledingstuk zoeken'),
 'pl':('Przymierzalnia','Znajdź pasujący element'),
 'pt-BR':('Provador','Encontrar peça que combine'),
 'ru':('Примерочная','Подобрать подходящую вещь'),
 'tr':('Deneme kabini','Uyumlu parça bul'),
 'vi':('Phòng thử đồ','Tìm món đồ phù hợp'),
 'zh-CN':('试衣间','寻找搭配单品'),
 'zh-TW':('試衣間','尋找搭配單品'),
}
import json
for code,(fitting,matching) in translations.items():
    path=ui/'i18n'/f'{code}.json'
    data=json.loads(path.read_text(encoding='utf-8'))
    data.setdefault('Fitting room',fitting)
    data.setdefault('Match a piece',matching)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
