"""Stage official Save Garage 1.70.0 plus the pinned MAZEN iOS overlays.
The transfer app remains the only console/encryption path; no worker install.
"""
from pathlib import Path
import shutil, subprocess, sys
official, fork = (Path(x).resolve() for x in sys.argv[1:3])
base = Path(__file__).resolve().parents[1]
pins = [(official, '322b478444895c471fb9e559d1b7aa5b8788d4ab'),
        (fork, '8a2a1e0692a3a74361514d9a7a75c70cbfb0db4f')]
for repo, expected in pins:
    actual = subprocess.check_output(['git','rev-parse','HEAD'], cwd=repo, text=True).strip()
    if actual != expected:
        raise SystemExit(f'Unexpected source version: {repo.name} {actual}')
# The only fork files carried forward are the original iOS port and the user-owned
# Smart Outfit implementation, not old copies of the upstream engine.
shutil.copytree(fork/'ios_port', official/'ios_port', ignore=shutil.ignore_patterns('upstream','__pycache__'), dirs_exist_ok=True)
for path in ('engine/smartoutfit.py','engine/smartoutfit_jobs.py','ui/smart-outfit.js','ui/smart-outfit.css','tests/test_smart_outfit.py'):
    shutil.copy2(fork/path, official/path)
for directory in ('engine','ui'):
    shutil.copytree(base/'smart'/directory, official/directory, dirs_exist_ok=True)
for src,dst in ((fork/'ios_port/tools/ios-layout-preview.css','ios-layout-preview.css'),
                (base/'garage/mazen-car-studio.css','mazen-car-studio.css'),
                (base/'garage170/ios-startup.html','ios-startup.html')):
    shutil.copy2(src,official/'ui'/dst)
patch=base/'garage170/mazen-ios-overlay.patch'
subprocess.run(['git','apply','--check',str(patch)],cwd=official,check=True)
subprocess.run(['git','apply',str(patch)],cwd=official,check=True)
subprocess.run([sys.executable,str(base/'garage121/apply_mobile_fixes.py'),str(official)],check=True)
subprocess.run([sys.executable,str(base/'garage122/apply_wardrobe.py'),str(official)],check=True)
subprocess.run([sys.executable,str(base/'garage122/apply_extras.py'),str(official)],check=True)
for script in ('garage/apply.py','wardrobe/apply_wardrobe123.py','map/apply_map.py'):
    subprocess.run([sys.executable,str(base/'expansion123'/script),str(official)],check=True)
subprocess.run([sys.executable,str(base/'garage126/apply.py'),str(official)],check=True)
subprocess.run([sys.executable,str(base/'garage-checkpoint/apply.py'),str(official)],check=True)
project=official/'ios_port/pyproject.toml'
s=project.read_text(); project.write_text(s.replace('version = "1.67.4"','version = "1.70.0"',1))
# This old end-to-end test used the old opt-in toggle. The new official
# wardrobe has a button and is available directly from the saved slot.
browser=official/'ios_port/tests/smart_outfit_browser.py'
s=browser.read_text()
s=s.replace("                    pg.locator('.nw3-switch').scroll_into_view_if_needed()\n", "")
s=s.replace("pg.locator('.nw3-switch label').click(timeout=30000)", "pg.locator('[data-act=\"nw-open\"]').click(timeout=30000)")
s=s.replace("                        pg.locator('[data-act=\"save\"]:visible').last.click(timeout=30000)", "                        pg.locator('[data-wdx-full-off]:visible, [data-wds-done]:visible').last.click(timeout=30000)\n                        pg.locator('[data-act=\"save\"]:visible').last.click(timeout=30000)")
browser.write_text(s)
target=official/'ios_port/src/garagemobile/upstream'
target.mkdir(parents=True,exist_ok=True)
for name in ('engine','ui','vendor','assets'):
    shutil.copytree(official/name,target/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
for name in ('LICENSE','NOTICE','CREDITS.md'):
    shutil.copy2(official/name,target/name)
shutil.copy2(base/'garage/unified.py',target.parent/'unified.py')
subprocess.run([sys.executable,str(base/'tools/stage_copy_feature.py'),'bridge',str(target.parent)],check=True)
print('Staged Save Garage 1.70.0 with preserved Smart Outfit, Smart Garage, Smart Max, native copy and balanced iOS layout.')

