"""Source integration smoke checks, not physical PS5/iOS tests."""
import sys
from pathlib import Path
root=Path(sys.argv[1]); app=root/'App'; source=(app/'GarlicTransferApp.swift').read_text()
assert 'PRODUCT_BUNDLE_IDENTIFIER: dev.mazenst.ios.unifiedpreview\n' in (root/'project.yml').read_text()
assert 'kSecAttrService as String:"GarlicTransfer.iOS"' in source
assert 'kSecAttrAccessibleWhenUnlockedThisDeviceOnly' in source
assert 'restoreContinuation();refreshAccountSoon();resumeIfInterrupted()' in source
assert 'func startAuthenticatedUpload' in source and 'self?.startAuthenticatedUpload' in source
assert 'func deleteAuthenticatedLocalSaves' in source and 'self?.deleteAuthenticatedLocalSaves' in source
assert 'model.protectAction {Task{await library.eraseDeleted(archive)}}' in (app/'UnifiedGarage.swift').read_text()
assert 'PrivacyText.redactCredentials(value,known:known)' in source
assert 'options:[.atomic,.completeFileProtection]' in source
assert 'NWPathMonitor()' in (app/'MazenTransferGuide.swift').read_text()
assert 'NSFaceIDUsageDescription:' in (root/'project.yml').read_text()
assert 'transferOutcome="uploadStopped"' in source
assert 'transferOutcome="downloadStopped"' in source
print("12 transfer source integration checks passed")
