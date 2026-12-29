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
import {create as newBrowse} from '/wardrobe/browse.js';
import * as THREE from 'three';
import {presetView} from '/wardrobe/viewer-camera.js';
import '/mazen-smart-tools.js';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const read="""+json.dumps(read)+""";
if(location.search.includes('wardrobe')){
  document.body.innerHTML='<main class="wdx wds"><div class="wdx-shell" data-wdx-full="true" data-wdx-layout="phone" data-wdx-sheet="half" data-wdx-panel="browse" data-wdx-quick="false" data-wdx-photo="false"><header class="wdx-bar">Wardrobe</header><section class="wdx-stage"></section><div class="sg-ios-sheet-controls">Layout</div><section class="wdx-panel wdx-p-browse"><button id="test-clothes">Wear fixture shoes</button><button id="test-glasses">Wear fixture glasses</button></section><footer class="wdx-foot">Write</footer></div></main>';
  const sh=document.querySelector('.wdx-shell'),stage=sh.querySelector('.wdx-stage'),bus=newBus(),store=newStore({bus,session:null});
  const piece={id:'aaaaaaaa',state:'bbbbbbbb',hidden:false,pinned:false};
  store.set({saved:{lucia:{...emptyOutfit('lucia'),pieces:[piece]},jason:null}});
  const oldSet=store.set;store.set=(p)=>{const v=oldSet(p);if(p.ui)sh.dataset.wdxSheet=store.get().ui.sheet;return v};
  window.cameras=[];window.dresses=[];window.store=store;window.layout=layoutFor(innerWidth);
  window.camBounds=()=>{const box=new THREE.Box3(new THREE.Vector3(-.5,0,-.2),new THREE.Vector3(.5,1.8,.2));
    return ['face','feet','upper','full'].map(n=>{const p=presetView(THREE,n,{at:()=>null,box,aspect:.9});return {name:n,target:p.target.y,dist:p.dist};});};
  window.MazenSmartTools.bind({current:()=>({file:'SARC0007',selectionId:'fixture',dirty:false,busy:false}),state:()=>({})});
  const fixture={aaaaaaaa:{id:'aaaaaaaa',cat:'shoes',sub:'boots',part:'feet',slot:'11111111',model:'aaaaaaaa',fits:'own',name:'Synthetic shoes'},cccccccc:{id:'cccccccc',cat:'glasses',sub:'specs',part:'glasses',slot:'22222222',model:'cccccccc',fits:'own',name:'Synthetic glasses'}};
  const data={item:id=>fixture[id]||null,names:async()=>({})};
  const V=newViewer({bus,store,data,host:{},esc});V.mount(stage);await V.setCharacter('lucia');
  const B=newBuilder({bus,store,data,host:{},esc});B.mount(null);
  const hiddenBrowse=document.createElement('div');hiddenBrowse.style.display='none';document.body.append(hiddenBrowse);
  const browse=newBrowse({bus,store,data:{...data,query:()=>({ids:[],total:0,counts:{}}),categories:()=>[],ready:()=>true},host:{},esc,viewer:V});
  browse.mount(hiddenBrowse);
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
        page.locator('.mb-map').first.wait_for(state='visible')
        v,l=rect(page,'.mbs .st-view'),rect(page,'.mbs .mb-list')
        assert v and v['height']>55 and l and l['height']>50,(w,h,v,l)
        assert v['x']+v['width']<=w+1 and l['x']+l['width']<=w+1,(w,h,v,l)
        assert page.locator('[data-mazen-map-check]').inner_text().startswith('Local check passed')
        page.evaluate("window.b.addThing('container_long',{x:-2264,y:-1250,z:5})")
        assert page.evaluate('window.b.state.items.length')==1
        page.locator('[data-mb="side"][data-to="panel"]').click()
        page.locator('[data-mb-sec="share"]').click()
        page.locator('[data-mb-favname]').fill('Test ramp')
        page.locator('[data-mb="favsave"]').click()
        page.wait_for_function("document.querySelector('[data-mb-favs]').options.length===1")
        page.evaluate('window.b.acts.empty()')
        page.locator('[data-mb="favload"]').click()
        page.wait_for_function('window.b.state.items.length===1')
        page.evaluate('window.b.acts.undo()')
        assert page.evaluate('window.b.state.items.length')==0
        # Wait for actual terrain boot; fallback must show an explanation instead of blank.
        page.evaluate('window.b.ready')
        assert page.locator('[data-mb-view] canvas').count() or page.locator('[data-mb-view] .mb-wait').count()
        print(f"map {w}x{h}: cards, viewport, validation, favourites and undo pass; canvas={page.locator('[data-mb-view] canvas').count()}")
        page.close()
        page=browser.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True)
        page.goto(url+'?wardrobe'); page.wait_for_function('window.ready===true')
        page.locator('[data-mazen-preview-tools]').click()
        assert page.locator('.wdx-stage').get_attribute('data-mazen-wardrobe-clean')=='true'
        assert page.locator('[data-mazen-preview-tools] path').get_attribute('d')=='M15 5 8 12 15 19'
        assert not page.locator('[data-wdx-lt-main]').is_visible()
        assert page.locator('[data-mazen-compare]').count()==0
        assert page.locator('dialog.mazen-tools').count()==0
        assert page.locator('.mazen-wardrobe-actions button').all_text_contents()==['Match a piece','Matching duo']
        bounds=page.evaluate('window.camBounds()')
        assert bounds[0]['target']>bounds[2]['target']>bounds[1]['target']
        assert bounds[0]['dist']<bounds[3]['dist'] and bounds[1]['dist']<bounds[3]['dist']
        page.locator('#test-clothes').click()
        assert page.evaluate("window.store.outfit('lucia').pieces.some(p=>p.id==='aaaaaaaa')")
        assert page.evaluate("window.store.get().camera.preset")=='feet'
        page.locator('#test-glasses').click()
        assert page.evaluate("window.store.outfit('lucia').pieces.some(p=>p.id==='cccccccc')")
        assert page.evaluate("window.store.get().camera.preset")=='face'
        assert page.evaluate("window.layout")=='phone'
        page.locator('.wdx-cams [data-wdx-reset]').click()
        assert page.evaluate("window.store.get().camera.preset")=='full'
        page.locator('[data-mazen-preview-tools]').click()
        assert page.locator('.wdx-stage').get_attribute('data-mazen-wardrobe-clean')=='false'
        assert page.locator('[data-mazen-preview-tools] path').get_attribute('d')=='M5 15 12 8 19 15'
        assert page.locator('[data-wdx-lt-main]').is_visible()
        assert page.locator('dialog.mazen-tools').count()==0
        page.locator('[data-wdx-lt-own="hair"]').click()
        page.locator('[data-wdx-hs]').first.wait_for(state='visible')
        assert page.locator('.wdx-stage').get_attribute('data-mazen-face')=='true'
        assert page.locator('.wdx-shell').get_attribute('data-wdx-sheet')=='peek'
        panel,stage=rect(page,'[data-wdx-lt-pop]'),rect(page,'.wdx-stage')
        assert panel and panel['height']>50 and panel['x']+panel['width']<=w+1,(w,h,panel,stage)
        page.locator('[data-wdx-hs-f="long"]').select_option('long')
        page.locator('[data-wdx-lt-own="hair"]').click()
        assert page.locator('.wdx-shell').get_attribute('data-wdx-sheet')=='half'
        assert page.evaluate("window.cameras.includes('face') && window.cameras.at(-1)==='three-quarter'")
        print(f'wardrobe {w}x{h}: toolbar only, clothing draft changed, shoe/face focus, full reset, hair controls pass')
        page.close()
    browser.close()
srv.shutdown()
