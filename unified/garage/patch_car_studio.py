"""Patch the staged, embedded Save Garage only; leave upstream untouched."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1])
ui=root/'ui'
index=ui/'index.html'
html=index.read_text(encoding='utf-8')
if html.count('</head>') != 1: raise SystemExit('Car studio: missing head')
index.write_text(html.replace('</head>','<link rel="stylesheet" href="mazen-car-studio.css">\n</head>',1),encoding='utf-8')
shutil.copy2(Path(__file__).with_name('mazen-car-studio.css'),ui/'mazen-car-studio.css')
app=ui/'app.js'
js=app.read_text(encoding='utf-8')
anchor="main.querySelector('.st .st-list')"
# Every one of these seven lookups reads or restores the actual scroll position.
if js.count(anchor)!=7: raise SystemExit('Car studio: scroll hooks changed')
js=js.replace(anchor,"main.querySelector(document.documentElement.hasAttribute('data-sg-ios-preview') && matchMedia('(max-width: 700px), (orientation: landscape) and (max-height: 580px)').matches ? '.st .st-panel' : '.st .st-list')")
# The intro card remains available through the existing info button; do not
# consume the whole parts pane on first opening a phone.
tips="const stTipsOn = () => { if (ST.tips == null) {"
if js.count(tips)!=1: raise SystemExit('Car studio: intro hook changed')
js=js.replace(tips, tips+" if (document.documentElement.hasAttribute('data-sg-ios-preview') && matchMedia('(max-width: 700px), (orientation: landscape) and (max-height: 580px)').matches) { ST.tips=false; return false; }",1)
app.write_text(js,encoding='utf-8')
print('Staged balanced, scrollable iOS Car Editor Studio')
