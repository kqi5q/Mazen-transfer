/* Private wardrobe preferences via authenticated local app DATA; memory mirror only. GPLv3. */
(() => {
  'use strict';
  const KEY='mazen-wardrobe-taste-v1', ENDPOINT='/api/local-wardrobe-taste';
  const COLORS=['black','white','gray','green','blue','red','brown','beige','pink','purple','yellow','orange','camo'];
  const STYLES=['casual','heist','gang','tactical','streetwear','luxury','cyberpunk'];
  const blank=()=>({version:1,enabled:false,colors:{},styles:{}});
  let profile=blank(), lastError='', queue=Promise.resolve();
  const validate=x=>{
    if(!x||Array.isArray(x)||Object.keys(x).sort().join(',')!=='colors,enabled,styles,version'||x.version!==1||typeof x.enabled!=='boolean')throw Error('taste_bad_profile');
    for(const [key,allowed] of [['colors',COLORS],['styles',STYLES]])if(!x[key]||typeof x[key]!=='object'||Array.isArray(x[key])||Object.entries(x[key]).some(([k,v])=>!allowed.includes(k)||!Number.isInteger(v)||v<1||v>100))throw Error('taste_bad_profile');
    return JSON.parse(JSON.stringify(x));
  };
  const enqueue=task=>{const p=queue.then(task);queue=p.catch(()=>{});return p;};
  async function request(body){
    try{
      const response=await fetch(ENDPOINT,{cache:'no-store',credentials:'same-origin',...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});
      const data=await response.json();
      if(!response.ok)throw Error(data?.error||'taste_storage_unavailable');
      profile=validate(data);lastError='';return true;
    }catch(e){lastError=String(e?.message||'taste_storage_unavailable');profile=blank();return false;}
  }
  const ready=()=>enqueue(()=>request());
  const read=()=>JSON.parse(JSON.stringify(profile));
  const error=()=>lastError;
  const enable=on=>enqueue(()=>request({action:'enable',enabled:!!on}));
  const reset=()=>enqueue(()=>request({action:'reset'}));
  const restore=p=>{try{p=validate(p);}catch{return Promise.resolve(false);}return enqueue(()=>request({action:'import',profile:p}));};
  const styleOf=v=>{const words=(v?.pieces||[]).map(p=>p.name+' '+p.role).join(' ').toLowerCase();
    if(/military|armour|armor|tactical|swat|helmet/.test(words))return 'tactical';
    if(/suit|blazer|formal|designer/.test(words))return 'luxury';
    if(/mask|balaclava/.test(words))return 'heist';
    if(/hoodie|cargo|sneaker/.test(words))return 'streetwear';
    return 'casual';};
  const tags=v=>({colors:[...new Set((v?.pieces||[]).map(p=>p.color).filter(c=>COLORS.includes(c)))],style:styleOf(v)});
  const learn=v=>enqueue(async()=>{if(v?.verifiedRoundTrip!==true)return false;if(!await request()||!profile.enabled)return false;return request({action:'learn',...tags(v)});});
  const rank=variants=>{const p=read();if(!p.enabled)return variants;
    const score=v=>{const t=tags(v);return (p.styles[t.style]||0)+(t.colors.reduce((n,c)=>n+(p.colors[c]||0),0)/Math.max(1,t.colors.length));};
    return variants.map((v,i)=>({v,i})).sort((a,b)=>(Number(b.v.verifiedRoundTrip===true)-Number(a.v.verifiedRoundTrip===true))||((b.v.matchedColors||0)-(a.v.matchedColors||0))||(score(b.v)-score(a.v))||a.i-b.i).map(x=>x.v);};
  globalThis.MazenWardrobeTaste=Object.freeze({KEY,read,error,ready,enable,reset,restore,validate,learn,rank});
})();
