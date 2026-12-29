from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]); app=root/'App'; p=app/'GarlicTransferApp.swift'
s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1, (a,s.count(a))
 s=s.replace(a,b,1)
rep('@Published var account = ""','''@Published var account = "" {
        didSet {
            guard AccountID.valid(account.trimmingCharacters(in:.whitespacesAndNewlines).lowercased()), UIApplication.shared.isProtectedDataAvailable else{return}
            try? Data(account.trimmingCharacters(in:.whitespacesAndNewlines).lowercased().utf8).write(to:manualAccountFile,options:[.atomic,.completeFileProtection])
        }
    }
    private var manualAccountFile:URL {directory.appendingPathComponent("manual-psn-target.txt")}
    @Published private(set) var continuationStorageSeen=false
    @Published private(set) var protectedActions=UserDefaults.standard.bool(forKey:"mazen.protected.actions")
    @Published var transferProtectionMessage:String?
    @Published private(set) var transferOutcome:String? 
    private var gatePending=false
    func clearStoredManualAccount() {
        guard !busy else{return}
        do {if FileManager.default.fileExists(atPath:manualAccountFile.path) {try FileManager.default.removeItem(at:manualAccountFile)};account=""} catch {transferProtectionMessage=uiLocale.language.languageCode?.identifier=="ar" ? "لم يتم حذف معرّف الحساب المحلي." : "Local saved account ID could not be removed."}
    }
    var pairingRetained:Bool {preferredHost.map{ConsoleApprovalStore.exists($0)} ?? false}
    var hasManualAccount:Bool {AccountID.valid(account.trimmingCharacters(in:.whitespacesAndNewlines).lowercased())}
    var readyEncryptedCount:Int {items.filter{$0.phase=="done" && $0.operation != .decrypt && AccountID.valid($0.account) && resultURL($0).map{FileManager.default.isReadableFile(atPath:$0.path)}==true}.count}
    var transferAccountConfirmed:Bool {garlicSavesAccount != nil}
    var transferMembershipExpired:Bool {
        GarlicSavesAccount.date(garlicSavesAccount?.supporter_until).map{$0<=Date()} == true
    }
    var transferStage:String {downloading ? downloadPhase : uploading ? (uploadNeedsPower ? "power" : "upload") : pairing ? "pair" : searching ? "discover" : "idle"}
    var transferProgressLabel:String {downloading ? downloadStatus : uploading ? uploadStatus : pairing ? pairingStatus : status}
    private func safeTransferReportText(_ value:String)->String {
        var known=[credentials?.worker_key ?? "",credentials?.installation_id ?? "",credentials?.username ?? "",authorization?.user_code ?? "",authorization?.device_code ?? "",account]
        known.append(contentsOf:psnAccounts.accounts.map{$0.accountID})
        known.append(contentsOf:items.flatMap{[$0.account,$0.ownerID ?? "",$0.job?.job_token ?? ""]})
        var names=psnAccounts.accounts.map{$0.name}
        names.append(contentsOf:located.map{$0.info.name})
        names.append(contentsOf:downloadedFiles.map{$0.ownerName ?? ""})
        names.append(contentsOf:downloadedFiles.map{$0.name})
        names.append(contentsOf:items.map{$0.filename})
        names.append(credentials?.username ?? "")
        return PrivacyText.redact(PrivacyText.redactCredentials(value,known:known),names:names)
    }
    var safeTransferProgress:String {safeTransferReportText(transferProgressLabel)}
    var supportPreview:String {
        let lines=(logs+uploadHistory).sorted{$0.date<$1.date}.suffix(30).map{safeTransferReportText($0.localizedText(language:uiLanguage))}
        return (["MAZEN-ST \\(AppBuild.display)","iOS \\(UIDevice.current.systemVersion)","PSN profile present: \\(!psnAccounts.accounts.isEmpty || hasManualAccount)","Pairing record present: \\(pairingRetained)","Worker key present: \\(credentials != nil)","Account status verified: \\(transferAccountConfirmed)","Completed readable encrypted results: \\(readyEncryptedCount)"]+lines).joined(separator:"\\n")
    }
    func setTransferProtection(_ enabled:Bool) {
        guard !gatePending else{return}
        gatePending=true
        Task { @MainActor in
            defer{gatePending=false}
            let result=await MazenActionProtection.evaluate()
            if result {
                protectedActions=enabled
                UserDefaults.standard.set(enabled,forKey:"mazen.protected.actions")
            } else {transferProtectionMessage=uiLocale.language.languageCode?.identifier=="ar" ? "لم ينجح تحقق الجهاز. لم يتغير الإعداد. قد لا يدعم LiveContainer المصادقة." : "Device authentication did not succeed. Setting unchanged. LiveContainer may not support authentication."}
        }
    }
    func protectAction(_ perform:@escaping @MainActor ()->Void) {
        guard !gatePending else{return}
        guard protectedActions else{perform();return}
        gatePending=true
        Task { @MainActor in
            defer{gatePending=false}
            guard await MazenActionProtection.evaluate() else {
                transferProtectionMessage=uiLocale.language.languageCode?.identifier=="ar" ? "لم يتم تنفيذ العملية؛ تحقق الجهاز غير متاح أو ألغي. استخدم تثبيتًا يدعم تحقق الجهاز." : "Action not performed; device authentication was unavailable or cancelled."
                return
            }
            perform()
        }
    }
    private func restoreContinuation() {
        guard UIApplication.shared.isProtectedDataAvailable else{return}
        if credentials==nil {credentials=Keychain.load(origin:workerOrigin)}
        if account.isEmpty,let data=try? Data(contentsOf:manualAccountFile),let value=String(data:data,encoding:.utf8),AccountID.valid(value) {account=value}
        if !accountsAvailable,let data=try? Data(contentsOf:accountsFile),let restored=try? JSONDecoder().decode(PSNAccounts.self,from:data) {
            psnAccounts=restored;accountsAvailable=true;accountsError=nil
        }
    }''')
rep('if active {refreshAccountSoon();resumeIfInterrupted()}','if active {restoreContinuation();refreshAccountSoon();resumeIfInterrupted()}')
rep('recordLog("App","Opened")','''continuationStorageSeen=defaults.bool(forKey:"mazen.continuity.marker") || !psnAccounts.accounts.isEmpty || credentials != nil || pairingRetained
        defaults.set(true,forKey:"mazen.continuity.marker")
        restoreContinuation()
        recordLog("App","Opened")''')
rep('secrets.append(contentsOf:[credentials?.worker_key ?? "",authorization?.user_code ?? "",authorization?.device_code ?? ""])','secrets.append(contentsOf:[credentials?.worker_key ?? "",credentials?.installation_id ?? "",authorization?.user_code ?? "",authorization?.device_code ?? "",account])')
rep('safe=ReportLine.redact(safe)','safe=PrivacyText.redactCredentials(ReportLine.redact(safe),known:secrets)')
rep('func startUpload(_ ids:Set<UUID>,destinationTitle:String="") {','''func startUpload(_ ids:Set<UUID>,destinationTitle:String="") {
        protectAction { [weak self] in self?.startAuthenticatedUpload(ids,destinationTitle:destinationTitle) }
    }
    private func startAuthenticatedUpload(_ ids:Set<UUID>,destinationTitle:String) {''')
rep('func deleteLocalSaves(_ ids:Set<UUID>) {','''func deleteLocalSaves(_ ids:Set<UUID>) {
        protectAction { [weak self] in self?.deleteAuthenticatedLocalSaves(ids) }
    }
    private func deleteAuthenticatedLocalSaves(_ ids:Set<UUID>) {''')
rep('downloading=true;downloadPhase="connecting"','transferOutcome=nil;downloading=true;downloadPhase="connecting"')
rep('status=downloadStatus\n                transferNotice','transferOutcome="downloadEnded";status=downloadStatus\n                transferNotice')
rep('downloadStatus=error is CancellationError','transferOutcome="downloadStopped";downloadStatus=error is CancellationError')
rep('uploading=true;uploadStatus="Preparing','transferOutcome=nil;uploading=true;uploadStatus="Preparing')
rep('status=uploadStatus\n                workLease','transferOutcome="uploadEnded";status=uploadStatus\n                workLease')
rep('uploadStatus=error is CancellationError','transferOutcome="uploadStopped";uploadStatus=error is CancellationError')
rep('if ids.isEmpty {reasons.append("Select at least one encrypted or resigned save.")}', '''if ids.isEmpty {reasons.append("Select at least one encrypted or resigned save.")}
        let selected=items.filter{ids.contains($0.id)}
        if !ids.isEmpty && (selected.count != ids.count || selected.contains{ $0.phase != "done" || $0.operation == .decrypt || !AccountID.valid($0.account) || resultURL($0).map{FileManager.default.isReadableFile(atPath:$0.path)} != true }) {reasons.append("Selected result is incomplete, missing, or has an invalid account.")}''')
rep('@State private var showUpload=false','@State private var showUpload=false\n    @State private var showTransferGuide=false\n    @State private var transferGuideDestination:String?')
rep('.sheet(isPresented:$showUpload) {UploadReviewView(model:model)}','''.sheet(isPresented:$showUpload) {UploadReviewView(model:model)}
        .sheet(isPresented:$showTransferGuide,onDismiss:{
            let route=transferGuideDestination
            transferGuideDestination=nil
            if route=="download" {showDownload=true}
            if route=="upload" {showUpload=true}
        }) {MazenTransferGuide(model:model,onDownload:{transferGuideDestination="download";showTransferGuide=false},onUpload:{transferGuideDestination="upload";showTransferGuide=false})}
        .alert(model.uiLocale.language.languageCode?.identifier=="ar" ? "حماية العملية" : "Action protection",isPresented:Binding(get:{model.transferProtectionMessage != nil},set:{if !$0 {model.transferProtectionMessage=nil}})) {
            Button("OK"){model.transferProtectionMessage=nil}
        } message:{Text(model.transferProtectionMessage ?? "")}''')
rep('if usesEBT { EBTSectionTitle(kicker:"02 / QUICK ACCESS"', '''Button {showTransferGuide=true} label:{ Label(model.uiLocale.language.languageCode?.identifier=="ar" ? "مرشد النقل الذكي" : "Smart Transfer Guide",systemImage:"point.3.connected.trianglepath.dotted").frame(maxWidth:.infinity) }.buttonStyle(.borderedProminent)
                if usesEBT { EBTSectionTitle(kicker:"02 / QUICK ACCESS"''')
p.write_text(s)
# narrow UI anchor; preserve other agents' changes
sp=app/'UnifiedGarage.swift'; source=sp.read_text()
old='Task{await library.eraseDeleted(archive)};erasing=nil'
assert source.count(old)==1
sp.write_text(source.replace(old,'model.protectAction {Task{await library.eraseDeleted(archive)}};erasing=nil'))
# XcodeGen property; plist automatically generated
p=root/'project.yml'; y=p.read_text()
needle='        NSLocalNetworkUsageDescription: Connect to your PS5 on your local network.'
assert y.count(needle)==1
p.write_text(y.replace(needle,needle+'\n        NSFaceIDUsageDescription: Confirm sensitive transfer and deletion operations when you enable device authentication.'))
shutil.copy2(Path(__file__).with_name('MazenTransferGuide.swift'),app/'MazenTransferGuide.swift')
