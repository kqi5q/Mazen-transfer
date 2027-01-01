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
with zipfile.ZipFile(root/'XenoFixture.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('sdimg_SAVEDATASARC0007/SARC0007',raw)
    z.writestr('companions/untouched.bin',b'Xeno companion must stay byte-for-byte unchanged')
with zipfile.ZipFile(root/'XenoFixture.zip') as z:
    assert len(z.infolist())==2 and z.testzip() is None
# Structurally valid synthetic ownership metadata (NOT a real account or save).
# Actual encryption is intentionally not sent to any service in CI.
import struct
sfo=struct.pack('<4sIIII',b'\0PSF',0x101,36,48,1)+struct.pack('<HHIII',0,4,8,8,0)+b'ACCOUNT_ID\0\0'+bytes(range(1,9))
with zipfile.ZipFile(root/'EncryptFixture.zip','w',zipfile.ZIP_DEFLATED) as z:
    names=['SARC0004','SARC0005','SARC0006','Player','SettingsProfileSettings','memory.dat']
    for i,n in enumerate(names):
        folder='sdimg_SAVEDATA'+n
        z.writestr(f'{folder}/{n}',raw if n.startswith('SARC') else b'synthetic companion')
        z.writestr(f'{folder}/sce_sys/param.sfo',sfo)
        z.writestr(f'{folder}/sce_sys/keystone',bytes([i+1])*96)
        z.writestr(f'{folder}/chives.json',b'{}')
        z.writestr(f'{folder}/companion.dat',b'\0')
        if i<3:z.writestr(f'{folder}/sce_sys/icon0.png',b'synthetic example')
with zipfile.ZipFile(root/'EncryptFixture.zip') as z:
    assert len(z.infolist())==33 and z.testzip() is None
