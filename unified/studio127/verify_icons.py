from pathlib import Path
import plistlib,sys
app=Path(sys.argv[1])
data=plistlib.loads((app/'Info.plist').read_bytes())
version=(data['CFBundleShortVersionString'],data['CFBundleVersion'])
assert version in {('0.5.13','127'),('0.5.14','128')},version
expected={'StudioIcon'+str(n) for n in [1,4,7,8,9,10,11,12,13,14,15,16]}
actual=set(data.get('CFBundleIcons',{}).get('CFBundleAlternateIcons',{}))
assert expected<=actual,(expected,actual)
assert (app/'Assets.car').stat().st_size>0
print('Verified packaged iOS alternate icon metadata:',sorted(actual))
