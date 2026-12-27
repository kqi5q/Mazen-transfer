"""Create two synthetic provider/local ZIPs with real synthetic JSAV and companion paths."""
from pathlib import Path
import sys,zipfile
root=Path(sys.argv[1]);raw=Path(sys.argv[2]).read_bytes()
for filename,slot in [('ImportFixture.zip','SARC0008'),('ProviderFixture.zip','SARC0009')]:
    with zipfile.ZipFile(root/filename,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr(f'sdimg_SAVEDATA{slot}/{slot}',raw)
        for i in range(32):
            z.writestr(f'companions/file{i:02}.bin',bytes([i])*64)
    with zipfile.ZipFile(root/filename) as z:
        assert len(z.infolist())==33 and z.testzip() is None
