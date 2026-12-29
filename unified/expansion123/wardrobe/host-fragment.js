      // Preview-only generation: original empty slots, never pending edits/clears or active slot.
      mazenBatch: async (who,count,prompt,alive) => {
        const f=file(),selection=S.state?.selectionId;
        const ok=()=>alive()&&file()===f&&S.state?.selectionId===selection&&!running();
        if(!['lucia','jason'].includes(who)||!Number.isInteger(count)||count<5||count>10||!f||!selection||!ok())throw Error('Open a supported save first.');
        await oeLoad(f);
        const c=oeChar(f,who);
        if(!c||c.problem||!ok())throw Error('Character data unavailable.');
        const d=draftOf(f).outfitEditor?.[who]?.slots||{};
        const slots=c.slots.filter(x=>x.empty===true&&x.listed!==false&&!x.unknown&&x.slot!==c.current?.slot&&!(x.slot in d)&&!oeStaged(f,who,x.slot)&&oeFree(f,who,c,x));
        if(slots.length<5)throw Error('At least 5 genuinely empty outfit slots are required. Available: '+slots.length);
        const safe=v=>v?.verifiedRoundTrip===true&&v.allowUntested===false&&!v.target?.allowUnwritten&&!v.warnings?.length&&v.target?.kits?.length>=3&&v.pieces?.every(p=>!p.warnings?.length&&p.owned===true&&!p.maskMayDisappear&&!p.armourMayRevert);
        await globalThis.MazenWardrobeTaste?.ready();
        const seen=new Set(), rows=[];
        for(const [i,x] of slots.slice(0,count).entries()){
          if(!ok())throw Error('Save selection changed.');
          const r=await window.SGSmartOutfit.transport('/api/smart-outfit/generate',{file:f,selectionId:selection,who,slot:x.slot,prompt,level:'Normal',density:65,seed:i+1},ok);
          const options=globalThis.MazenWardrobeTaste?.rank(r?.variants||[])||r?.variants||[];
          const v=options.find(v=>safe(v)&&!seen.has(JSON.stringify([...v.target.kits].sort())));
          if(!v)continue;
          seen.add(JSON.stringify([...v.target.kits].sort()));
          rows.push({slot:x.slot,number:c.slots.indexOf(x)+1,variant:v});
        }
        if(!ok())throw Error('Save selection changed.');
        return {selection,f,who,rows};
      },
      mazenBatchStage: async (plan,selected,alive) => {
        const {f,selection,who}=plan;
        const ok=()=>alive()&&file()===f&&S.state?.selectionId===selection&&!running();
        if(!ok()||!['lucia','jason'].includes(who)||!Array.isArray(selected)||selected.length<5||selected.length>10||new Set(selected).size!==selected.length)throw Error('Choose 5–10 unique verified outfits.');
        const c=oeChar(f,who), rows=selected.map(slot=>plan.rows.find(x=>x.slot===slot));
        const empty=slot=>{const x=c?.slots.find(z=>z.slot===slot);return !!x&&x.empty===true&&x.listed!==false&&!x.unknown&&x.slot!==c.current?.slot&&!(slot in (draftOf(f).outfitEditor?.[who]?.slots||{}))&&!oeStaged(f,who,slot)&&oeFree(f,who,c,x);};
        if(!rows.every(x=>x&&empty(x.slot)))throw Error('A selected slot is no longer empty. Nothing staged.');
        const initial=JSON.stringify(draftOf(f).outfitEditor||{}), candidates={};
        for(const row of rows){
          if(!ok()||!empty(row.slot))throw Error('Save or slot changed. Nothing staged.');
          const got=await window.SGSmartOutfit.transport('/api/smart-outfit/inspect',{file:f,selectionId:selection,who,slot:row.slot,target:row.variant.target,allowUntested:false},ok);
          if(got?.verifiedRoundTrip!==true||got.allowUntested!==false||got.target?.allowUnwritten||got.warnings?.length||!got.target?.kits?.length||!got.pieces?.every(p=>!p.warnings?.length&&p.owned===true&&!p.armourMayRevert&&!p.maskMayDisappear))throw Error('Outfit failed revalidation. Nothing staged.');
          candidates[row.slot]=got.target;
        }
        const next=JSON.parse(initial);
        next[who]||={slots:{}};next[who].slots||={};
        Object.assign(next[who].slots,candidates);
        // Combined read-only check exactly as regular Outfit Editor, no mutation before success.
        const check=await api('/api/outfit-editor/check',{file:f,edit:oeEdit(next)});
        if(check?.refused||!check?.problems?.[who]||rows.some(r=>!Array.isArray(check.problems[who][r.slot])||check.problems[who][r.slot].length))throw Error('Combined validation refused. Nothing staged.');
        if(!ok()||JSON.stringify(draftOf(f).outfitEditor||{})!==initial||!rows.every(r=>empty(r.slot)))throw Error('Existing drafts changed. Nothing staged.');
        // Synchronous single commit with one normal Outfit Editor undo snapshot; unrelated drafts/pins stay untouched.
        oeSnap(f);draftOf(f).outfitEditor=next;delete OE.check[f];oeAutoCheck(f);wdRender(false);
        for(const r of rows)globalThis.MazenWardrobeTaste?.learn(r.variant);
        return rows.length;
      },
