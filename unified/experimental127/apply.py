from pathlib import Path
import subprocess,sys
root=Path(sys.argv[1]).resolve()
patch=Path(__file__).with_name('experimental.patch')
subprocess.run(['patch','--batch','--forward','-d',str(root),'-p1','-i',str(patch)],check=True)
print('Experimental 127 swipe delete, living companion and icon export applied.')
