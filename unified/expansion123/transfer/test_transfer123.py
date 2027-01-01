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
project=(root/'project.yml').read_text()
activity=(app/'MazenLiveActivityManager.swift').read_text()
widget=(root/'LiveActivityExtension/MazenTransferLiveActivityWidget.swift').read_text()
extension_info=(root/'LiveActivityExtension/Info.plist').read_text()
assert 'NSSupportsLiveActivities: true' in project
assert 'target: MazenLiveActivity' in project and 'com.apple.widgetkit-extension' in project
assert 'Activity.request(' in activity and 'activity.update(' in activity and 'activity.end(' in activity
assert 'String(value.prefix(80))' not in activity and 'Transfer in progress' in activity
assert 'func finish(success: Bool, progress:' in activity
assert 'ActivityConfiguration(for: MazenTransferAttributes.self)' in widget and 'DynamicIsland {' in widget
assert 'com.apple.widgetkit-extension' in extension_info
worker_tests=(root/'Tests/GarlicCoreTests/WorkerTests.swift').read_text()
assert 'XCTAssertEqual(initBody["filename"] as? String,"save.zip")' in worker_tests
print("21 transfer source integration checks passed, including ZIP suffix, privacy-safe ActivityKit and its extension plist")
