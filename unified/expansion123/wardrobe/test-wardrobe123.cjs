const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=process.argv[2]||'fixture';
const app=fs.readFileSync(path.join(root,'ui/app.js'),'utf8');
const start=app.indexOf('      // Preview-only generation: original empty slots'),end=app.indexOf('      lastCheck: () => OE.check[file()] || null,',start);
assert(start>=0&&end>start,'installed app entry points');
let persisted={version:1,enabled:false,colors:{},styles:{}};
const profileContext={fetch:async(path,opt)=>{assert.equal(path,'/api/local-wardrobe-taste');
 if(opt.body){const b=JSON.parse(opt.body);if(b.action==='enable')persisted.enabled=b.enabled;
 if(b.action==='reset')persisted={version:1,enabled:persisted.enabled,colors:{},styles:{}};
 if(b.action==='learn'&&persisted.enabled){for(const c of b.colors)persisted.colors[c]=(persisted.colors[c]||0)+1;persisted.styles[b.style]=(persisted.styles[b.style]||0)+1;}}
 return {ok:true,json:async()=>persisted};}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'taste.js'),'utf8'),profileContext);
const taste=profileContext.MazenWardrobeTaste;assert.equal(taste.read().enabled,false);
const variant=id=>({target:{kits:[[id,'12345678'],['aabbccdd','12345678'],['11223344','12345678']],label:'deadbeef',flag:0},verifiedRoundTrip:true,allowUntested:false,warnings:[],matchedColors:0,pieces:[{name:'black hoodie',color:'black',owned:true,warnings:[]}]});
const red={...variant('12345678'),pieces:[{name:'red jacket',color:'red',owned:true,warnings:[]}]},black=variant('87654321');
const slots=Array.from({length:11},(_,i)=>({slot:i.toString(16).padStart(8,'0'),empty:true,listed:true}));
slots[0].empty=false;slots[1].unknown=true;slots[2].pending=true;
const d={outfitEditor:{jason:{slots:{'00000003':{original:true}},allowUntested:true},lucia:{slots:{'other':{keep:true}}}},pins:['pinned']};
const c={slots,current:{slot:'00000004'}};
let alive=true,failCheck=false,race=false,renders=0,snapshots=0,inspectFail=false;
const ctx={file:()=> 'test',S:{state:{selectionId:'selection'}},running:()=>false,oeLoad:async()=>{},oeChar:()=>c,
  draftOf:()=>d,oeStaged:(f,w,s)=>slots.find(x=>x.slot===s)?.pending,oeFree:()=>true,oeEdit:x=>x,
  api:async(path,p)=>{if(race)d.outfitEditor.lucia.slots.new={foreign:true};return failCheck?{refused:'fixture failure'}:{problems:{jason:Object.fromEntries(Object.keys(p.edit.jason.slots).map(s=>[s,[]]))}};},
  OE:{check:{}},oeSnap:()=>snapshots++,oeAutoCheck:()=>{},wdRender:()=>renders++,MazenWardrobeTaste:taste,
  window:{SGSmartOutfit:{transport:async(path,p)=>path.endsWith('/generate')?{variants:[variant(p.slot)]}:inspectFail?{verifiedRoundTrip:false}:{...variant(p.slot),target:p.target}}}};
const entry=vm.runInNewContext('({'+app.slice(start,end)+'})',ctx);
(async()=>{
  assert.equal(await taste.learn(black),false);assert.equal(await taste.enable(true),true);assert.equal(await taste.learn(black),true);assert.equal(taste.rank([red,black])[0],black);
  assert.equal(taste.rank([{...red,matchedColors:1},black])[0].matchedColors,1);assert.equal(await taste.enable(false),true);assert.equal(taste.rank([red,black])[0],red);await taste.reset();assert.equal(Object.keys(taste.read().colors).length,0);
  const plan=await entry.mazenBatch('jason',10,'streetwear',()=>alive);
  assert.equal(plan.rows.length,6);assert.deepEqual([...plan.rows].map(x=>x.slot),['00000005','00000006','00000007','00000008','00000009','0000000a']);
  const selected=plan.rows.slice(0,5).map(x=>x.slot);const before=JSON.stringify(d);
  await assert.rejects(entry.mazenBatchStage(plan,selected.slice(0,4),()=>alive));assert.equal(JSON.stringify(d),before);
  inspectFail=true;await assert.rejects(entry.mazenBatchStage(plan,selected,()=>alive));inspectFail=false;assert.equal(JSON.stringify(d),before);
  failCheck=true;await assert.rejects(entry.mazenBatchStage(plan,selected,()=>alive));failCheck=false;assert.equal(JSON.stringify(d),before);
  alive=false;await assert.rejects(entry.mazenBatchStage(plan,selected,()=>alive));alive=true;assert.equal(JSON.stringify(d),before);
  slots[5].empty=false;await assert.rejects(entry.mazenBatchStage(plan,selected,()=>alive));slots[5].empty=true;assert.equal(JSON.stringify(d),before);
  race=true;await assert.rejects(entry.mazenBatchStage(plan,selected,()=>alive));race=false;assert.equal(Object.keys(d.outfitEditor.jason.slots).length,1);assert.equal(d.outfitEditor.lucia.slots.new.foreign,true);
  assert.equal(await entry.mazenBatchStage(plan,selected,()=>alive),5);assert.equal(snapshots,1);assert.equal(renders,1);assert.equal(Object.keys(d.outfitEditor.jason.slots).length,6);assert.equal(d.outfitEditor.jason.allowUntested,true);assert.equal(d.outfitEditor.jason.slots['00000003'].original,true);assert.equal(d.outfitEditor.lucia.slots.other.keep,true);assert.deepEqual(d.pins,['pinned']);
  await assert.rejects(entry.mazenBatchStage(plan,selected,()=>alive));assert.equal(snapshots,1);console.log('wardrobe entry tests passed: generation, 5-stage atomic, stale slot, race, failure, pins, opt-out and ranking');
})().catch(e=>{console.error(e);process.exitCode=1});
