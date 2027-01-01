from pathlib import Path
import subprocess,sys

root=Path(sys.argv[1]).resolve()
patch=Path(__file__).with_name('experimental.patch')
subprocess.run(['patch','--batch','--forward','-d',str(root),'-p1','-i',str(patch)],check=True)
print('Experimental MAZEN layer applied: swipe-to-delete only; Studio companions remain in their own layer.')
