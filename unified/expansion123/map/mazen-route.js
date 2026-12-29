// MAZEN-ST experimental finger route. GPL-3.0; uses Save Garage catalogue & ground data.
const dist = (a,b) => Math.hypot(a[0]-b[0], a[1]-b[1]);
const lerp = (a,b,t) => [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];
const finite = p => Array.isArray(p) && p.length >= 2 && p.slice(0,2).every(Number.isFinite);
const round = n => Math.round(n*100)/100;
const fail = k => { throw Error(k); };
export function planFingerRoute(raw, {ground, makeTrack, boxOf, bounds, existing = [], width, kind = 'none', spacing = 10, maxItems = 160, maxVehicles = 40, maxGates = 40, closed = false}) {
  if (!Array.isArray(raw) || raw.length < 2 || raw.length > 2048 || !raw.every(finite)) fail('stroke');
  if (!Number.isFinite(width)||width<5||width>20||!Number.isFinite(spacing)||spacing<5||spacing>30) fail('settings');
  const inside=p=>['x','y','z'].every((k,i)=>Number.isFinite(p[i])&&bounds[k][0]<=p[i]&&p[i]<=bounds[k][1]);
  const project=p=>{const g=ground(p[0],p[1]);if(!g||!Number.isFinite(g.surface)||g.problem||g.low!=null||g.high!=null||g.confidence==='shore')fail('ground');const q=[round(p[0]),round(p[1]),round(g.surface)];if(!inside(q))fail('bounds');return q;};
  const path=[];
  for(const p of raw) if(!path.length||dist(p,path.at(-1))>=1)path.push(p.slice(0,2));
  if(path.length<2)fail('stroke');
  if(closed){if(dist(path[0],path.at(-1))>15)fail('loop');path.push(path[0]);}
  const len=path.slice(1).reduce((s,p,i)=>s+dist(path[i],p),0);
  if(len<10||len>maxGates*20)fail('length');
  // Validate every part of the stroke, including between pointer events; no terrain fallback.
  function checkedLine(a,b){let prev=project(a);const n=Math.max(1,Math.ceil(dist(a,b)/2));for(let i=1;i<=n;i++){const q=project(lerp(a,b,i/n));if(Math.abs(q[2]-prev[2])>1.5)fail('slope');prev=q;}return prev;}
  for(let i=1;i<path.length;i++)checkedLine(path[i-1],path[i]);
  // Retain sharp corners and add metre-spaced route checkpoints. Never truncate an over-limit route.
  const gates=[path[0]], step=Math.max(6,Math.ceil(len/(maxGates-2)));
  for(let i=1;i<path.length;i++){
    const p=path[i], last=gates.at(-1), d=dist(last,p);
    if(d>=step){const n=Math.ceil(d/step);for(let j=1;j<=n;j++)gates.push(lerp(last,p,j/n));}
    else if(i===path.length-1&&d>=1)gates.push(p);
    else if(i<path.length-1&&d>=3){const a=path[i-1],b=path[i+1],u=[p[0]-a[0],p[1]-a[1]],v=[b[0]-p[0],b[1]-p[1]],den=Math.hypot(...u)*Math.hypot(...v);if(den&&(u[0]*v[0]+u[1]*v[1])/den<0.6)gates.push(p);}
  }
  if(closed&&dist(gates.at(-1),gates[0])<1)gates.pop();
  if(gates.length<2||gates.length>maxGates||(closed&&gates.length<3))fail('limitGates');
  const points=gates.map(project), track=makeTrack(points,closed);
  const line=track.pts.map(x=>project(x.p));
  for(let i=1;i<line.length;i++)checkedLine(line[i-1],line[i]);
  if(closed)checkedLine(line.at(-1),line[0]);
  // The simulated smooth track must stay close to the verified surface; no untested flyover guesses.
  for(let i=0;i<line.length;i++)if(Math.abs(track.pts[i].p[2]-line[i][2])>1.5)fail('slope');
  const objects=[];
  if(kind!=='none'){
    if(!['cone','barrier'].includes(kind))fail('settings');
    const b=boxOf(kind);
    if(!Array.isArray(b)||b.length!==6||!b.every(Number.isFinite))fail('catalogue');
    const span=b[3]-b[0], depth=b[4]-b[1], gap=Math.max(spacing,span+1);
    if(span<=0||depth<=0||b[5]<=b[2])fail('catalogue');
    const envelope=(x)=>{const bb=boxOf(x.k);if(!bb||bb.length!==6)return null;const rad=Math.hypot(Math.max(Math.abs(bb[0]),Math.abs(bb[3])),Math.max(Math.abs(bb[1]),Math.abs(bb[4])),Math.max(Math.abs(bb[2]),Math.abs(bb[5])));return rad;};
    let last=-gap;
    for(let i=0;i<line.length;i++){
      const t=track.pts[i];if(t.s-last<gap)continue;last=t.s;
      const a=line[Math.max(0,i-1)],c=line[Math.min(line.length-1,i+1)],d=dist(a,c);if(d<0.1)continue;
      const ux=(c[0]-a[0])/d,uy=(c[1]-a[1])/d,heading=Math.atan2(uy,ux)*180/Math.PI;
      for(const side of [-1,1]){
        const off=width/2+depth/2+0.35, p=line[i],cx=p[0]-uy*off*side,cy=p[1]+ux*off*side;
        const z=project([cx,cy])[2],x=cx-ux*(b[0]+b[3])/2+uy*(b[1]+b[4])/2,y=cy-uy*(b[0]+b[3])/2-ux*(b[1]+b[4])/2;
        const item={k:kind,p:[round(x),round(y),round(z-b[2]+0.01)],r:[0,0,round(heading)],f:true,g:0};
        for(const dx of [b[0],b[3]])for(const dy of [b[1],b[4]]){const xx=x+ux*dx-uy*dy,yy=y+uy*dx+ux*dy,g=project([xx,yy]);if(Math.abs(g[2]-z)>0.6)fail('footprint');for(const zz of [b[2],b[5]])if(!inside([xx,yy,item.p[2]+zz]))fail('bounds');}
        // Conservative bounding spheres account for existing rotated pieces without pretending to know game collisions.
        const rr=envelope(item);
        for(const e of [...existing,...objects]){const er=envelope(e);if(er!==null&&Math.hypot(...item.p.map((v,j)=>v-e.p[j]))<rr+er+0.2)fail('overlap');}
        objects.push(item);
        if(existing.length+objects.length>Math.min(160,maxItems))fail('limitItems');
      }
    }
  }
  if(existing.length+objects.length>Math.min(160,maxItems))fail('limitItems');
  if(existing.filter(x=>x.k.startsWith('v:')).length>Math.min(40,maxVehicles))fail('limitVehicles');
  return {points,line,objects,length:track.length,closed};
}
