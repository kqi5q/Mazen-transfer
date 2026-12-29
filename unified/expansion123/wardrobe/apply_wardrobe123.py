#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]); here=Path(__file__).resolve().parent; ui=root/'ui'
def change(p,a,b):
    dest=ui/p; s=dest.read_text()
    assert s.count(a)==1,(p,a[:80],s.count(a))
    dest.write_text(s.replace(a,b))
change('app.js','      lastCheck: () => OE.check[file()] || null,',(here/'host-fragment.js').read_text()+'      lastCheck: () => OE.check[file()] || null,')
change('wardrobe/index.js',"    const mx=t.closest?.('[data-mazen-extra]');","    const m123=t.closest?.('[data-mazen-wardrobe123]');\n    if(m123){import('./mazen-batch-taste.js'+v).then(m=>{if(current===me)m.openWardrobe123(ctx,m123.dataset.mazenWardrobe123,()=>current===me);}).catch(err=>ctx.announce(String(err)));return;}\n    const mx=t.closest?.('[data-mazen-extra]');")
change('wardrobe/browse.js','        <button type="button" class="btn small" data-mazen-extra="photo">','        <button type="button" class="btn small" data-mazen-wardrobe123="batch">${lang()===\'ar\'?\'تعبئة الأطقم\':\'Fill outfits\'}</button>\n        <button type="button" class="btn small" data-mazen-wardrobe123="taste">${lang()===\'ar\'?\'ذوقي الشخصي\':\'My taste\'}</button>\n        <button type="button" class="btn small" data-mazen-extra="photo">')
(ui/'wardrobe/mazen-batch-taste.js').write_text((here/'mazen-batch-taste.js').read_text())
change('smart-outfit.js','        snapshot();st.variants=next;st.selected=0;st.share=\'\';st.q=\'\';st.ack=false;',"""        await globalThis.MazenWardrobeTaste?.ready();
        next=globalThis.MazenWardrobeTaste?.rank(next)||next;
        snapshot();st.variants=next;st.selected=0;st.share='';st.q='';st.ack=false;""")
change('smart-outfit.js','        await host.stage(st.who,st.slot,got.target,!!got.allowUntested,true,[...st.locks]);','        await host.stage(st.who,st.slot,got.target,!!got.allowUntested,true,[...st.locks]);\n        globalThis.MazenWardrobeTaste?.learn(got);')
change('smart-outfit.js',"if(!put(KEY,st.favorites))st.err=t('Storage unavailable. Export instead.','التخزين غير متاح. صدّر الطقم بدلًا من ذلك.');st.showFav=true;", "if(!put(KEY,st.favorites))st.err=t('Storage unavailable. Export instead.','التخزين غير متاح. صدّر الطقم بدلًا من ذلك.');else globalThis.MazenWardrobeTaste?.learn(v);st.showFav=true;")
p=ui/'smart-outfit.js';p.write_text((here/'taste.js').read_text()+'\n'+p.read_text())
engine=root/'engine'
app=engine/'app.py'
s=app.read_text()
def once(a,b):
    global s
    assert s.count(a)==1,(a[:80],s.count(a))
    s=s.replace(a,b)
once("        if path == '/api/smart-outfit/status':", """        if path == '/api/local-wardrobe-taste':
            import wardrobe_taste
            try:
                return self._send(200, wardrobe_taste.read(DATA), headers={'Cache-Control': 'no-store'})
            except wardrobe_taste.ProfileError as e:
                return self._send(409, {'error': str(e)}, headers={'Cache-Control': 'no-store'})
        if path == '/api/smart-outfit/status':""")
once("            if urlsplit(self.path).path == '/api/outfit-art':", """            if urlsplit(self.path).path == '/api/local-wardrobe-taste':
                import wardrobe_taste
                if not 0 < n <= wardrobe_taste.MAX_BYTES:
                    raise Fail('bad_request')
                try:
                    return self._send(200, wardrobe_taste.mutate(DATA, self._json_body(n)), headers={'Cache-Control': 'no-store'})
                except wardrobe_taste.ProfileError as e:
                    return self._send(409, {'error': str(e)}, headers={'Cache-Control': 'no-store'})
            if urlsplit(self.path).path == '/api/outfit-art':""")
app.write_text(s)
(engine/'wardrobe_taste.py').write_text((here/'wardrobe_taste.py').read_text())
