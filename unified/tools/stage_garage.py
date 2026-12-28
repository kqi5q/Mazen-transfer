from pathlib import Path
import sys,shutil,subprocess
garage=Path(sys.argv[1]).resolve()
base=Path(__file__).resolve().parents[1]
for patch in sorted((base/'upstream').glob('save-garage-*.patch')):
 subprocess.run(['git','apply','--check',str(patch)],cwd=garage,check=True)
 subprocess.run(['git','apply',str(patch)],cwd=garage,check=True)
subprocess.run(['git','apply','--check','ios_port/tools/smart-outfit.patch'],cwd=garage,check=True)
subprocess.run(['git','apply','ios_port/tools/smart-outfit.patch'],cwd=garage,check=True)
target=garage/'ios_port/src/garagemobile/upstream'
target.mkdir(parents=True,exist_ok=True)
for name in ('engine','ui','vendor','assets'):
 shutil.copytree(garage/name,target/name,dirs_exist_ok=True)
for name in ('LICENSE','NOTICE','CREDITS.md'):
 shutil.copy2(garage/name,target/name)
subprocess.run([sys.executable,str(garage/'ios_port/tools/patch_ui.py'),str(target/'ui/app.js')],check=True)
shutil.copy2(base/'garage/unified.py',target.parent/'unified.py')
smart=base/'smart'
if smart.exists():
 for path in smart.rglob('*'):
  if path.is_file() and path.name!='patch_smart_tools.py' and not path.name.startswith('test_'):
   dest=target/path.relative_to(smart);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
 subprocess.run([sys.executable,str(smart/'patch_smart_tools.py'),str(target)],check=True)
subprocess.run([sys.executable,str(base/'tools/stage_copy_feature.py'),'bridge',str(target.parent)],check=True)
subprocess.run([sys.executable,str(base/'garage/patch_car_studio.py'),str(target)],check=True)
