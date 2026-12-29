#!/usr/bin/env python3
import pathlib, shutil, sys
ROOT=pathlib.Path(sys.argv[1]); here=pathlib.Path(__file__).parent
p=ROOT/'ui/builder.js'; s=p.read_text()
if 'import {planFingerRoute}' in s: raise SystemExit('Already applied')
def sub(a,b):
 global s
 if s.count(a)!=1: raise SystemExit(f'Unexpected upstream anchor ({s.count(a)}): {a[:100]}')
 s=s.replace(a,b,1)
sub("import {MAPS, placeMap}", "import {planFingerRoute} from './mazen-route.js';\nimport {MAPS, placeMap}")
sub("let nextId = 1, V3 = null, view = null, D = null, gone = false;", "let nextId = 1, V3 = null, view = null, D = null, gone = false, routeGround = null;")
sub("  const acts = {", (here/'route-integration.txt').read_text()+"\n  const acts = {\n    fingerroute() { beginFingerRoute(); },")
sub("  function setMode(m) {", "  function setMode(m) {\n    exitFingerRoute();")
sub("    const racing = S.mode === 'race';", "    exitFingerRoute();\n    const racing = S.mode === 'race';")
sub('      <p class="st-note">Lay checkpoints', '      <button type="button" class="btn small primary" data-mb="fingerroute" data-no-i18n>'+chr(36)+"{mt('Draw track with finger · Experimental','ارسم الحلبة بإصبعك · تجريبي')}</button>\n      <p class=\"st-note\">Lay checkpoints")
sub("      D = await dataP; V3 = await m3;", "      D = await dataP; V3 = await m3; routeGround = (x,y) => tm.groundAt(D.ground,x,y,'street');")
sub("    stopDrive(true);\n    el.remove();", "    exitFingerRoute();\n    stopDrive(true);\n    el.remove();")
p.write_text(s)
shutil.copy2(here/'mazen-route.js',ROOT/'ui/mazen-route.js')
css=ROOT/'ui/redesign/builder.css'
css.write_text(css.read_text()+(here/'route.css').read_text())
# Upstream Node tests copy a fixed list of ES modules into isolated temporary
# directories. Include the real new dependency rather than stub or skip it.
for fixture, old, new in (
    ('test_mapbuilder_race_170.py', "'builder-race.js', 'teleport-map.js')", "'builder-race.js', 'teleport-map.js', 'mazen-route.js')"),
    ('test_mapbuilder_ui_170.py', "'builder-race.js'):", "'builder-race.js', 'mazen-route.js'):"),
):
    test = ROOT / 'tests' / fixture
    source = test.read_text()
    if source.count(old) != 1:
        raise SystemExit(f'Unexpected test dependency anchor: {fixture}')
    test.write_text(source.replace(old, new, 1))
print('MAZEN finger route applied')
