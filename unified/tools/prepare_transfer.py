from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]).resolve()
overlay=Path(__file__).resolve().parents[1]/'overlay/ios'
shutil.copytree(overlay,root,dirs_exist_ok=True)
p=root/'App/GarlicTransferApp.swift'
s=p.read_text()
def rep(a,b):
 global s
 if s.count(a)!=1: raise SystemExit('Missing unique integration anchor: '+a[:70])
 s=s.replace(a,b,1)
rep('func importFiles(_ urls:[URL],operation op:GarlicCore.Operation,target:String) {','func importFiles(_ urls:[URL],operation op:GarlicCore.Operation,target:String,smartSourceID:UUID?=nil,smartSourceIDs:[URL:UUID]=[:],smartArchiveIDs:[URL:UUID]=[:],smartCompletion:((Result<Int,Error>)->Void)?=nil) {')
rep('    var targetTitleID: String?\n}','    var targetTitleID: String?\n    var smartArchiveID: UUID?\n}')
rep('guard !busy,queueAvailable,!urls.isEmpty else {reportImportEvent("No files imported, finish active work or select files again.");return}','guard !busy,queueAvailable,!urls.isEmpty else {\n            let issue=WorkerError.invalid("No files imported, finish active work or select files again.")\n            reportImportEvent(issue.localizedDescription);smartCompletion?(.failure(issue));return\n        }')
rep('reportImportEvent("Import target validation failed after file selection. Choose a saved account again.");return','let issue=WorkerError.invalid("Choose a valid target account before encryption.");reportImportEvent(issue.localizedDescription);smartCompletion?(.failure(issue));return')
rep('                status="Imported \\(added) save(s) for \\(op.rawValue). Tap Start / resume queue."\n                recordLog("Import",status)','                status="Imported \\(added) save(s) for \\(op.rawValue). Tap Start / resume queue."\n                recordLog("Import",status)\n                smartCompletion?(.success(added))')
rep('                if added>0 {recordLog("Import","Imported \\(added) saves before import stopped.")}\n                throw error','                if added>0 {recordLog("Import","Imported \\(added) saves before import stopped.")}\n                smartCompletion?(.failure(error))\n                throw error')
rep('                    for entry in entries {\n                        try Task.checkCancellation()\n                        let name=entry.name','                    for entry in entries {\n                        try Task.checkCancellation()\n                        let name=entry.name\n                        if let archiveID=smartArchiveIDs[url],op == .encrypt,\n                           items.contains(where:{item in item.smartArchiveID==archiveID && item.operation==op && item.account==target && item.filename==name && item.phase != "failed" &&\n                               (try? Data(contentsOf:directory.appendingPathComponent(item.localPath),options:.mappedIfSafe))==entry.bytes}) {\n                            continue\n                        }')
rep('appendToQueue(Item(id:id,filename:name,localPath:"\\(id.uuidString)/\\(name)",operation:op,account:target))','''var imported = Item(id:id,filename:name,localPath:"\\(id.uuidString)/\\(name)",operation:op,account:target)
                            if op == .encrypt, entries.count == 1, let sourceID = smartSourceIDs[url] ?? smartSourceID,
                               items.contains(where:{$0.id==sourceID && $0.operation == .decrypt && $0.phase=="done"}) {
                                imported.sourceResultID = sourceID
                            }
                            imported.smartArchiveID=smartArchiveIDs[url]
                            appendToQueue(imported)''')
rep('    func importTarget(for op:GarlicCore.Operation)throws->String {','''    func smartWorkspaceExport(_ id:UUID) async throws -> URL {
        guard let source=items.first(where:{$0.id==id && $0.operation == .decrypt && $0.phase=="done"}),
              let result=resultURL(source) else {throw WorkerError.invalid("Decrypted result unavailable")}
        let bytes:Data
        do {bytes=try await publicLibrary.workspaceArchive(id)}
        catch {
            // The original completed result remains safe. If the public workspace
            // was moved, require importing that folder explicitly rather than silently using stale bytes.
            if FileManager.default.fileExists(atPath:result.path) {
                throw WorkerError.invalid("Editable workspace unavailable; import its current folder or ZIP from Files.")
            }
            throw error
        }
        let dir=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)
        let target=dir.appendingPathComponent("decrypted-"+String(id.uuidString.prefix(8))+".zip")
        try bytes.write(to:target,options:.atomic)
        return target
    }
    func importTarget(for op:GarlicCore.Operation)throws->String {''')
rep('Label("\\(pendingCount) save(s) queued",systemImage:"tray.full").font(.caption).foregroundStyle(accent)','Label("\\(pendingCount) save(s) queued",systemImage:"tray.full").font(.caption).foregroundStyle(accent).accessibilityElement(children:.ignore).accessibilityLabel("Queued saves").accessibilityValue(Text(verbatim:String(pendingCount))).accessibilityIdentifier("native-queue-count")')
rep('case home, saves, activity, settings','case home, saves, smart, activity, settings')
rep('private var tab: MobileTab = .home','private var tab: MobileTab = (ProcessInfo.processInfo.arguments.contains("--mazen-unified-smoke") || ProcessInfo.processInfo.arguments.contains("--mazen-import-ui-test")) ? .smart : .home')
rep('            NavigationStack { saves }.tabItem { Label("Saves",systemImage:"folder") }.tag(MobileTab.saves)','''            NavigationStack { saves }.tabItem { Label("Saves",systemImage:"folder") }.tag(MobileTab.saves)
            NavigationStack { UnifiedLibraryView(model:model,onEncryptionQueued:{model.operation = .encrypt;tab = .saves}) }.tabItem { Label(model.uiLocale.language.languageCode?.identifier=="ar" ? "تخزيناتي" : "My saves",systemImage:"gamecontroller") }.tag(MobileTab.smart)''')
rep('    func pairConsole() {','''    var selectedIsPaired:Bool {
        selectedConsole.map{ConsoleApprovalStore.exists($0.info.hostID)} ?? false
    }
    func forgetSelectedPairing() {
        guard !busy,!searching,!pairing,let selected=selectedConsole else{return}
        do {
            try ConsoleApprovalStore.forget(selected.info.hostID)
            if UserDefaults.standard.string(forKey:"lastPairedPS5HostID")?.lowercased()==selected.info.hostID.lowercased() {
                UserDefaults.standard.removeObject(forKey:"lastPairedPS5HostID")
            }
            console=selected.info.name+" · Discovered, not paired"
            pairingStatus="Pairing forgotten on this iPhone. Pair PS5 again before transfer."
        } catch {pairingStatus=error.localizedDescription}
    }
    func pairConsole() {''')
rep('    @State private var showDownload=false','    @State private var confirmForgetPairing=false\n    @State private var showDownload=false')
rep('Label(LocalizedStringKey(model.pairing ? "Pairing…" : "Pair PS5"),systemImage:"link")','Label(LocalizedStringKey(model.pairing ? "Pairing…" : (model.selectedIsPaired ? "Re-Pair PS5" : "Pair PS5")),systemImage:"link")')
rep('                    if !model.pairingStatus.isEmpty { Text(model.localized(privacyMode ? "Hidden in Privacy mode" : model.pairingStatus)).font(.caption).textSelection(.enabled) }','''                    if model.selectedIsPaired {
                        Button(role:.destructive) {confirmForgetPairing=true} label:{Label("Forget Pairing",systemImage:"link.badge.minus")}
                            .disabled(model.busy || model.searching || model.pairing)
                            .confirmationDialog("Forget the selected PS5 pairing on this iPhone?",isPresented:$confirmForgetPairing,titleVisibility:.visible) {
                                Button("Forget Pairing",role:.destructive){model.forgetSelectedPairing()}
                                Button("Cancel",role:.cancel){}
                            }
                    }
                    if !model.pairingStatus.isEmpty { Text(model.localized(privacyMode ? "Hidden in Privacy mode" : model.pairingStatus)).font(.caption).textSelection(.enabled) }''')
p.write_text(s)
p=root/'App/NativePairing.swift'
n=p.read_text();anchor='    static func exists(_ host:String)->Bool {load(host) != nil}'
assert n.count(anchor)==1
p.write_text(n.replace(anchor,anchor+''' 
    static func forget(_ host:String) throws {
        let result=SecItemDelete(query(host) as CFDictionary)
        guard result==errSecSuccess || result==errSecItemNotFound else{throw WorkerError.invalid("Unable to forget console approval")}
    }'''))
p=root/'App/Resources/ar.lproj/Localizable.strings'
with p.open('a') as f:
 f.write('\n"Re-Pair PS5" = "إعادة اقتران PS5";\n"Forget Pairing" = "نسيان الاقتران";\n"Forget the selected PS5 pairing on this iPhone?" = "نسيان اقتران جهاز PS5 المحدد على هذا الآيفون؟";\n"Pairing forgotten on this iPhone. Pair PS5 again before transfer." = "تم نسيان الاقتران على هذا الآيفون. أعد الاقتران قبل النقل.";\n')
p=root/'App/LocalSaveZIPPicker.swift'
n=p.read_text()
a='.accessibilityAddTraits(selection.contains(entry.url) ? .isSelected : [])'
assert n.count(a)==1
n=n.replace(a,a+'.accessibilityIdentifier("local-zip-"+entry.url.lastPathComponent)')
a='}.disabled(selection.isEmpty || finished)'
assert n.count(a)==1
n=n.replace(a,a+'.accessibilityIdentifier("local-zip-confirm")')
p.write_text(n)
p=root/'project.yml'
s=p.read_text().replace('        CFBundleDisplayName: MAZEN ST','        CFBundleDisplayName: MAZEN-ST').replace('        INFOPLIST_KEY_CFBundleDisplayName: MAZEN ST','        INFOPLIST_KEY_CFBundleDisplayName: MAZEN-ST').replace('PRODUCT_BUNDLE_IDENTIFIER: dev.mazenst.ios','PRODUCT_BUNDLE_IDENTIFIER: dev.mazenst.ios.unifiedpreview').replace('MARKETING_VERSION: 0.4.100','MARKETING_VERSION: 0.5.13').replace('CURRENT_PROJECT_VERSION: 113','CURRENT_PROJECT_VERSION: 127').replace('        UILaunchScreen: {}','''        UILaunchScreen: {}
        NSAppTransportSecurity:
          NSAllowsLocalNetworking: true
          NSExceptionDomains:
            "127.0.0.1":
              NSExceptionAllowsInsecureHTTPLoads: true''').replace('      - package: GarlicCore\n        product: GarlicCore','''      - package: GarlicCore
        product: GarlicCore
      - framework: EmbeddedPython/Python.xcframework
        embed: true''').replace("        SWIFT_VERSION: '5.0'","""        SWIFT_VERSION: '5.0'
        SWIFT_OBJC_BRIDGING_HEADER: App/MazenGarageBridge.h
        HEADER_SEARCH_PATHS: "$(BUILT_PRODUCTS_DIR)/Python.framework/Headers $(inherited)"
        LD_RUNPATH_SEARCH_PATHS: "$(inherited) @executable_path/Frameworks" """)
p.write_text(s)
# Test target is not included in the device IPA.
assert s.count("schemes:")==1
s=s.replace("schemes:", """  UnifiedImportUITests:
    type: bundle.ui-testing
    platform: iOS
    sources: [UITests]
    dependencies:
      - target: GarlicTransferIOS
    settings:
      base:
        PRODUCT_BUNDLE_IDENTIFIER: dev.mazenst.ios.unifiedpreview.uitests
        GENERATE_INFOPLIST_FILE: YES
        SWIFT_VERSION: '5.0'
schemes:""")
s += """
    test:
      targets:
        - UnifiedImportUITests
"""
p.write_text(s)
from patch_preview4 import patch_preview4
patch_preview4(root)
import subprocess
subprocess.run([sys.executable,str(Path(__file__).with_name('stage_copy_feature.py')),'native',str(root)],check=True)
subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'garlic-upstream-v0432/patch_garlic_upstream.py'),str(root)],check=True)


# Version-specific features apply only after existing pinned native overlays.
for script in ('library/apply_library123.py','transfer/patch_transfer123.py','extras/apply_extras123.py'):
    subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'expansion123'/script),str(root)],check=True)

subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'garlic-upstream-v0433/apply_hotfix.py'),str(root)],check=True)

subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'garlic-upstream-v0435/apply_limits.py'),str(root)],check=True)

# MAZEN-ST beta-only ActivityKit / WidgetKit integration. Keep the extension
# bundled with this preview app; it is not a separate installable application.
project=root/'project.yml'
spec=project.read_text()
def project_rep(old,new):
    global spec
    if spec.count(old)!=1: raise SystemExit('Missing unique Live Activity project anchor: '+old[:90])
    spec=spec.replace(old,new,1)
project_rep('        UIBackgroundModes: [processing]', '        UIBackgroundModes: [processing]\n        NSSupportsLiveActivities: true')
project_rep('      - framework: EmbeddedPython/Python.xcframework\n        embed: true', '      - framework: EmbeddedPython/Python.xcframework\n        embed: true\n      - target: MazenLiveActivity\n        embed: true\n        link: false')
project_rep('  UnifiedImportUITests:\n    type: bundle.ui-testing', '''  MazenLiveActivity:
    type: app-extension
    platform: iOS
    sources:
      - path: LiveActivityExtension
      - path: App/MazenTransferAttributes.swift
    info:
      path: LiveActivityExtension/Info.plist
      properties:
        NSExtension:
          NSExtensionPointIdentifier: com.apple.widgetkit-extension
    settings:
      base:
        PRODUCT_BUNDLE_IDENTIFIER: dev.mazenst.ios.unifiedpreview.liveactivity
        PRODUCT_NAME: MazenLiveActivity
        SWIFT_VERSION: '5.0'
        APPLICATION_EXTENSION_API_ONLY: YES
        GENERATE_INFOPLIST_FILE: NO
        TARGETED_DEVICE_FAMILY: '1,2'
        SKIP_INSTALL: YES
        CODE_SIGNING_ALLOWED: NO
  UnifiedImportUITests:
    type: bundle.ui-testing'''.replace('\n+','\n'))
spec=spec.replace('MARKETING_VERSION: 0.5.13','MARKETING_VERSION: 0.5.14').replace('CURRENT_PROJECT_VERSION: 127','CURRENT_PROJECT_VERSION: 128')
project.write_text(spec)

subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'studio127/apply.py'),str(root)],check=True)
subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'experimental127/apply.py'),str(root)],check=True)
