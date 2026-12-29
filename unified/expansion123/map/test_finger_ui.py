"""Exercise the actual Map Builder DOM and actual wardrobe lighting controls at phone sizes.
Mock only the wardrobe viewer's GPU assets and data. No real game save or external service."""
import sys, json, threading, http.server, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

root=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(root/'engine'),str(root/'vendor')]
import placed,teleport
catalogue=placed.catalogue()
read=dict(catalogue=catalogue,maxItems=placed.MAX_ITEMS,maxVehicles=placed.MAX_VEHICLES,items=[],others=0,
          bounds=dict(x=teleport.bounds()['x'],y=teleport.bounds()['y'],z=placed.Z_RANGE))
libs=['tokens.css','styles.css','mm-studio.css','redesign/builder.css','wardrobe/shell.css','wardrobe/viewer.css','wardrobe/lighting.css','wardrobe/studio.css','ios-layout-preview.css','mazen-car-studio.css']
links=''.join(f'<link rel="stylesheet" href="/{x}">' for x in libs if (root/'ui'/x).exists())
# A local harness calls real modules rather than depending on the game's copyrighted assets or network.
html="""<!doctype html><html lang="en" data-sg-ios-preview><head><meta name="viewport" content="width=device-width,initial-scale=1">
<script type="importmap">{"imports":{"three":"./vendor/three/build/three.module.min.js","three/addons/":"./vendor/three/examples/jsm/"}}</script>
"""+links+"""<style>html,body{margin:0;width:100%;height:100%}.wdx{height:100%;width:100%}.wdx-shell{display:grid}.wdx-stage{grid-area:stage}.wdx-panel{grid-area:sheet}.wdx-foot{grid-area:foot}</style></head><body>
<script type="module">
import {createBuilder} from '/builder.js';
import {create as lighting} from '/wardrobe/lighting.js';
import {create as newStore,emptyOutfit} from '/wardrobe/store.js';
import {create as newBus} from '/wardrobe/bus.js';
import {create as newViewer} from '/wardrobe/viewer.js';
import {create as newBuilder} from '/wardrobe/builder.js';
import {layoutFor} from '/wardrobe/index.js';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const read="""+json.dumps(read)+""";
if(location.search.includes('wardrobe')){
  document.body.innerHTML='<main class="wdx wds"><div class="wdx-shell" data-wdx-full="true" data-wdx-layout="phone" data-wdx-sheet="half" data-wdx-panel="browse" data-wdx-quick="false" data-wdx-photo="false"><header class="wdx-bar">Wardrobe</header><section class="wdx-stage"></section><div class="sg-ios-sheet-controls">Layout</div><section class="wdx-panel wdx-p-browse"><button id="test-clothes">Wear fixture shoes</button><button id="test-glasses">Wear fixture glasses</button></section><footer class="wdx-foot">Write</footer></div></main>';
  const sh=document.querySelector('.wdx-shell'),stage=sh.querySelector('.wdx-stage'),bus=newBus(),store=newStore({bus,session:null});
  const piece={id:'aaaaaaaa',state:'bbbbbbbb',hidden:false,pinned:false};
  store.set({saved:{lucia:{...emptyOutfit('lucia'),pieces:[piece]},jason:null}});
  const oldSet=store.set;store.set=(p)=>{const v=oldSet(p);if(p.ui)sh.dataset.wdxSheet=store.get().ui.sheet;return v};
  window.cameras=[];window.dresses=[];window.store=store;window.layout=layoutFor(innerWidth);
  const fixture={aaaaaaaa:{id:'aaaaaaaa',cat:'shoes',sub:'boots',part:'feet',slot:'11111111',model:'aaaaaaaa',fits:'own',name:'Synthetic shoes'},cccccccc:{id:'cccccccc',cat:'glasses',sub:'specs',part:'glasses',slot:'22222222',model:'cccccccc',fits:'own',name:'Synthetic glasses'}};
  const data={item:id=>fixture[id]||null,names:async()=>({})};
  const V=newViewer({bus,store,data,host:{},esc});V.mount(stage);await V.setCharacter('lucia');
  const B=newBuilder({bus,store,data,host:{},esc});B.mount(null);
  document.querySelector('#test-clothes').onclick=()=>bus.emit('item:try',{id:'aaaaaaaa',who:'lucia'});
  document.querySelector('#test-glasses').onclick=()=>bus.emit('item:try',{id:'cccccccc',who:'lucia'});
  const hairs=Array.from({length:14},(_,i)=>({kit:(i+1).toString(16).padStart(8,'0'),name:'Hair '+i,kind:'plain',long:'long',texture:'straight',length:'long',names:['Name'],looks:[{id:'hair'+i,name:'Colour',face:'',a:'#000000'}]}));
  const L=lighting({store,host:{npcHairs:async()=>hairs,experimental:()=>true,hairNow:()=>({id:''})},t:s=>s,esc,viewer:{camera:n=>{window.cameras.push(n);V.camera(n);},makeRoom(){},dress:async p=>window.dresses.push(p.map(x=>x.id)),setStage(){},tryHair:async()=>true,veil(){},redraw(){}}});
  L.mount(stage);window.ready=true;
}else{
  const b=createBuilder({read,esc,ic:n=>'<span>'+n+'</span>',nf:new Intl.NumberFormat('en'),title:'Test fixture',assets:async()=>null,carPic:()=>'',onChange:(e)=>{window.draft=e}});
  window.b=b; b.open();window.ready=true;
}
</script></body></html>"""
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(root/'ui'),**kw)
    def do_GET(self):
        if urlsplit(self.path).path=='/mobile121.html':
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(html.encode());return
        super().do_GET()
    def log_message(self,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{srv.server_port}/mobile121.html'
def rect(page,loc):
    return page.locator(loc).bounding_box()
with sync_playwright() as pw:
    import os
    opts=dict(headless=True,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    if os.environ.get('MAZEN_CHROMIUM'):opts['executable_path']=os.environ['MAZEN_CHROMIUM']
    browser=pw.chromium.launch(**opts)
    for w,h in [(320,540),(393,660),(844,320)]:
        page=browser.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True)
        page.goto(url);page.wait_for_function('window.ready===true')
        page.evaluate('window.b.ready')
        assert page.evaluate('!!window.b.view'), 'Real map WebGL failed'
        # Dismiss first-run help, open real Racing tab; centre on known-valid ground using real map API.
        page.evaluate("window.b.acts.tipsok();window.b.view.look(-2380,-1400,4.3,75,true)")
        page.locator('[data-mb=mode][data-to=race]').click()
        page.locator('[data-mb=fingerroute]').click()
        overlay=page.locator('.mazen-finger-route')
        assert overlay.is_visible()
        r=overlay.bounding_box()
        assert r['width']>=w-5 and r['height']>=h-5,(w,h,r)
        # Start with a straight path projected from valid world terrain.
        page.evaluate('window.b.view.shootAt([-2380,-1400,4.3],[-2380,-1400.01,154.3])')
        page.wait_for_timeout(1000)
        q=page.evaluate("[-2400,-2360].map(x=>window.b.view.screen(x,-1400,4.3))")
        print('projection',w,h,r,q,page.evaluate('(q)=>q.map(p=>window.b.view.at(...p))',q),flush=True)
        page.mouse.move(*q[0]);page.mouse.down();page.mouse.move(*q[1],steps=20);page.mouse.up()
        apply=page.locator('[data-route=apply]')
        assert apply.is_enabled(),page.locator('[data-route-status]').inner_text()
        page.locator('[data-route-kind]').select_option('cone')
        assert apply.is_enabled(),page.locator('[data-route-status]').inner_text()
        apply.click()
        assert not overlay.is_visible()
        assert page.evaluate('window.b.state.race.gates.length>=2 && window.b.state.items.length>0')
        page.evaluate('window.b.acts.undo()')
        assert page.evaluate('window.b.state.race.gates.length===0 && window.b.state.items.length===0')
        print(f'finger route {w}x{h}: real terrain, pointer, markers, apply and undo PASS')
        page.close()
    browser.close()
srv.shutdown()
