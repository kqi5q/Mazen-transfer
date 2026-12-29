import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const root=path.resolve(process.argv[2],'ui','wardrobe');
const imp=x=>import(pathToFileURL(path.join(root,x)));
const {create:newBus}=await imp('bus.js');
const {create:newStore,emptyOutfit}=await imp('store.js');
const {create:newBuilder}=await imp('builder.js');
const {mazenPiecePreset}=await imp('viewer.js');
const {results,colourScore}=await imp('mazen-catalog.js');
const {smartOutfitDraft}=await imp('index.js');
const IDs=['aaaaaaaa','bbbbbbbb','cccccccc','dddddddd','eeeeeeee','ffffffff'];
const [top,alt,shoe,hat,full,rare]=IDs;
const mk=(id,cat,sub,part,slot,family,fit='own')=>({id,name:id,cat,sub,part,slot,model:id,colours:[id],colour:{family},fits:fit,m3d:{web:'fixture'}});
const items={
 [top]:mk(top,'tops','armour','top','11111111','black'),
 [alt]:mk(alt,'tops','shirt','top','11111111','white'),
 [shoe]:mk(shoe,'shoes','boots','feet','22222222','black'),
 [hat]:mk(hat,'hats','helmet','hat','33333333','black'),
 [full]:mk(full,'full','jumpsuit','full','44444444','black'),
 [rare]:mk(rare,'hats','mask','mask','55555555','black','story'),
};
const bus=newBus(),store=newStore({bus,session:null});
const ctx={bus,store,host:{},data:{item:id=>items[id]||null,query:({facets})=>({ids:IDs.filter(id=>!facets.fits||facets.fits.includes(items[id].fits))}),names:async()=>({})}};
const builder=ctx.builder=newBuilder(ctx);
store.commit({...emptyOutfit('lucia'),pieces:[{id:top,state:null,pinned:false,hidden:false},{id:shoe,state:null,pinned:false,hidden:false}]},{who:'lucia'});
let worn=[];bus.on('mazen:item-worn',d=>worn.push(d.id));
assert.equal(mazenPiecePreset(items[top]),'upper');
assert.equal(mazenPiecePreset(items[shoe]),'feet');
assert.equal(mazenPiecePreset(items[hat]),'face');
assert.equal(mazenPiecePreset({cat:'glasses'}),'face');
assert.equal(mazenPiecePreset({sub:'watch'}),'hands');
assert.equal(mazenPiecePreset(null),null);
assert.equal(colourScore(items[top],items[hat]),3);
assert.deepEqual(results(ctx,'lucia','replace',top).map(x=>x.it.id),[alt]);
assert.equal(builder.mazenCandidate(full,'lucia','match',top),false);
assert.ok(results(ctx,'lucia','match',top).some(x=>x.it.id===hat));
assert.deepEqual(results(ctx,'lucia','rare','').map(x=>x.it.id),[rare]);
assert.equal(builder.mazenApply(alt,'lucia','replace',top),true);
assert.deepEqual(store.outfit('lucia').pieces.map(x=>x.id).sort(),[alt,shoe].sort());
assert.deepEqual(worn,[alt]);
assert.equal(builder.undo('lucia'),true);
assert.deepEqual(store.outfit('lucia').pieces.map(x=>x.id).sort(),[top,shoe].sort());
assert.equal(builder.mazenApply(hat,'lucia','match',top),true);
assert.ok(store.outfit('lucia').pieces.some(p=>p.id===top));
assert.ok(store.outfit('lucia').pieces.some(p=>p.id===hat));
assert.equal(builder.mazenApply(hat,'jason','match',top),false);
assert.deepEqual(store.outfit('jason').pieces,[]);
const original=JSON.stringify(store.outfit('lucia'));
const pair={lucia:{kits:[[top,'44e21c90']],label:'00000000',flag:0},jason:{kits:[[shoe,'44e21c90']],label:'00000000',flag:0}};
const drafts=Object.fromEntries(Object.entries(pair).map(([w,v])=>[w,smartOutfitDraft(store.outfit(w),v,false)]));
assert.equal(JSON.stringify(store.outfit('lucia')),original);
assert.equal(drafts.lucia.pieces[0].id,top);assert.equal(drafts.jason.pieces[0].id,shoe);
assert.equal(builder.mazenRecolourPlan('purple','lucia').replaced.length,0);
console.log('PASS: accepted wear event, camera metadata, rare filter, no-clash matches, isolated replacement/undo, paired-draft target validation, unsupported colour retained.');
// The real three.js camera math must not fall back to the same full-body shot
// when a modded/NPC model exposes none of the expected skeleton bone names.
const THREE=await imp('../vendor/three/build/three.module.min.js');
const {presetView}=await imp('viewer-camera.js');
const box=new THREE.Box3(new THREE.Vector3(-.5,0,-.2),new THREE.Vector3(.5,1.8,.2));
for(const aspect of [.6,1,2.5]){
 const view=n=>presetView(THREE,n,{at:()=>null,box,aspect});
 const face=view('face'), feet=view('feet'), upper=view('upper'), full=view('full');
 assert.ok(face.target.y>upper.target.y&&upper.target.y>feet.target.y);
 assert.ok(face.dist<full.dist&&feet.dist<full.dist);
}
assert.equal(mazenPiecePreset(null,'','boots'),'feet');
assert.equal(mazenPiecePreset(null,'accessory','glasses'),'face');
assert.equal(mazenPiecePreset(null,'','vests'),'upper');
assert.equal(mazenPiecePreset({cat:'HATS'},''),'face');
console.log('PASS: fallback camera geometry and police/NPC piece metadata');
