from pathlib import Path

def patch_preview4(root: Path):
    app=root/'App/GarlicTransferApp.swift'
    s=app.read_text()
    def rep(a,b):
        nonlocal s
        if s.count(a)!=1: raise RuntimeError('Preview4 missing anchor: '+a[:100])
        s=s.replace(a,b,1)
    rep('@Published var operation: GarlicCore.Operation = .decrypt','''@Published var operation: GarlicCore.Operation = GarlicCore.Operation(rawValue:UserDefaults.standard.string(forKey:"mazen.last.operation") ?? "") ?? .decrypt {
        didSet{UserDefaults.standard.set(operation.rawValue,forKey:"mazen.last.operation")}
    }''')
    rep('    private let workLease=WorkExecutionLease()','''    @Published private(set) var backgroundExecutionStatus="Not requested yet"
    @Published private(set) var transferNotifications=UserDefaults.standard.bool(forKey:MazenTransferNotices.key)
    @Published private(set) var notificationSettingStatus=""
    @Published private(set) var notificationPermissionPending=false
    @Published private(set) var transferRecoveryNote=""
    private var selectedDownloadEntries=Set<UInt32>()
    private var finishedDownloadEntries=Set<UInt32>()
    private func transferNotice(_ ar:String,_ en:String) {
        let arabic=uiLocale.language.languageCode?.identifier=="ar"
        MazenTransferNotices.post(arabic ? ar:en,arabic:arabic)
    }
    func setTransferNotifications(_ enabled:Bool) {
        guard !notificationPermissionPending else{return}
        transferNotifications=false
        UserDefaults.standard.set(false,forKey:MazenTransferNotices.key)
        guard enabled else{notificationSettingStatus="";return}
        notificationPermissionPending=true
        Task {
            defer {notificationPermissionPending=false}
            let granted=await MazenTransferNotices.request()
            transferNotifications=granted
            UserDefaults.standard.set(granted,forKey:MazenTransferNotices.key)
            notificationSettingStatus=granted ? "" : "Notifications are not authorized by iOS."
        }
    }
    private func markTransfer(_ stage:String) {
        transferRecoveryNote=""
        UserDefaults.standard.set(stage,forKey:"mazen.interrupted.transfer")
    }
    private func clearTransfer() {UserDefaults.standard.removeObject(forKey:"mazen.interrupted.transfer")}
    private let workLease=WorkExecutionLease()''')
    rep('        chosenEntries=ids\n        downloadPhase="receiving"','''        chosenEntries=ids
        selectedDownloadEntries=Set(ids);finishedDownloadEntries=[]
        workLease.progress(done:0,total:ids.count,subtitle:"Receiving selected PS5 saves")
        downloadPhase="receiving"''')
    rep('        downloadEntries=entries;downloadProfiles=profiles;chosenEntries=nil;downloadPhase="select"','''        downloadEntries=entries;downloadProfiles=profiles;chosenEntries=nil;downloadPhase="select"
        transferNotice("تحتاج تختار التخزينات من PS5.","Choose which PS5 saves to download.")''')
    rep('        downloadPhase="finish"\n        let deadline=','''        downloadPhase="finish"
        transferNotice("اكتمل تنزيل الملفات المختارة. ارجع للتطبيق لإنهاء جلسة PS5.","Selected downloads are saved. Return to finish the PS5 session.")
        let deadline=''')
    rep('            downloading=true;downloadPhase="connecting";downloadEntries=[];downloadProfiles=[];chosenEntries=nil;finishDownload=nil\n            defer{downloading=false;downloadPhase="idle";downloadEntries=[];downloadProfiles=[]}','''            downloading=true;downloadPhase="connecting";downloadEntries=[];downloadProfiles=[];chosenEntries=nil;finishDownload=nil
            markTransfer("download")
            selectedDownloadEntries=[];finishedDownloadEntries=[]
            defer{downloading=false;downloadPhase="idle";downloadEntries=[];downloadProfiles=[];clearTransfer()}''')
    rep('                status=downloadStatus\n            } catch {','''                status=downloadStatus
                transferNotice("انتهت جلسة تنزيل PS5. الملفات المكتملة محفوظة.","PS5 download session finished. Completed originals are saved.")
            } catch {''')
    rep('                throw error\n            }\n        }\n    }\n    @Published private(set) var lastUploadSelection','''                transferNotice("توقف اتصال التنزيل. افتح التطبيق للمراجعة.","PS5 download stopped. Open MAZEN-ST to review.")
                throw error
            }
        }
    }
    @Published private(set) var lastUploadSelection''')
    rep('            uploading=true;uploadStatus="Preparing and validating selected saves…"','''            uploading=true;uploadStatus="Preparing and validating selected saves…"
            markTransfer("upload")
            workLease.progress(done:0,total:2,subtitle:"Preparing validated PS5 upload")''')
    rep('            defer{uploading=false;uploadNeedsPower=false;uploadPowerConfirmed=false}','            defer{uploading=false;uploadNeedsPower=false;uploadPowerConfirmed=false;clearTransfer()}')
    rep('                try await NativeUpload.run(package:package,','''                workLease.progress(done:1,total:2,subtitle:"Waiting for PS5 transfer completion")
                try await NativeUpload.run(package:package,''')
    rep('                status=uploadStatus\n            } catch {','''                status=uploadStatus
                workLease.progress(done:2,total:2,subtitle:"PS5 transfer session completed")
                transferNotice("انتهت جلسة الرفع إلى PS5. تحقق من التخزينات على الجهاز.","PS5 upload session ended. Verify the saves on the console.")
            } catch {''')
    rep('                recordLog("Upload",uploadStatus);throw error','''                recordLog("Upload",uploadStatus)
                transferNotice("توقفت عملية رفع PS5. تحقق من الجهاز قبل إعادة المحاولة.","PS5 upload stopped. Check the console before retrying.")
                throw error''')
    rep('        downloadedFiles.append(contentsOf:files)\n        workLease.subtitle','''        downloadedFiles.append(contentsOf:files)
        finishedDownloadEntries.formUnion(files.map(\\.entryID).filter{selectedDownloadEntries.contains($0)})
        if !selectedDownloadEntries.isEmpty {
            workLease.progress(done:finishedDownloadEntries.count,total:selectedDownloadEntries.count,subtitle:"Verified downloads saved")
        }
        workLease.subtitle''')
    rep('        restoreDownloadedFiles()\n        let defaults=UserDefaults.standard','''        restoreDownloadedFiles()
        let defaults=UserDefaults.standard
        if let interrupted=defaults.string(forKey:"mazen.interrupted.transfer") {
            transferRecoveryNote=interrupted=="upload" ? "A previous PS5 upload was interrupted. Check the console before restarting; no upload will restart automatically." : "A previous PS5 download was interrupted. Completed original saves are preserved; reconnect explicitly for remaining saves."
        }''')
    rep('        if backgroundWork && !localImport {\n            workLease.start(onStatus:{[weak self] message in\n                self?.recordLog("Background",message)','''        backgroundExecutionStatus=localImport ? "Local file operation" : (backgroundWork ? "Requesting iOS background execution" : "Background work disabled")
        if backgroundWork && !localImport {
            workLease.start(onStatus:{[weak self] message in
                self?.backgroundExecutionStatus=message
                self?.recordLog("Background",message)''')
    rep('                self.expiredWork=true\n                // A continued-task','''                self.expiredWork=true
                self.backgroundExecutionStatus="iOS ended background execution"
                self.transferNotice("توقفت مهلة العمل بالخلفية. ارجع للتطبيق للمراجعة.","iOS ended background execution. Return to review the operation.")
                // A continued-task''')
    rep('                self.workLease.finish(success:success)\n                UIApplication.shared.isIdleTimerDisabled=false','''                self.workLease.finish(success:success)
                if !self.expiredWork {self.backgroundExecutionStatus=success ? "Operation ended" : "Operation paused or failed"}
                UIApplication.shared.isIdleTimerDisabled=false''')
    rep('            if !localImport && !localHelperControl {await self.finishLocalWork()}','''            if !localImport && !localHelperControl {await self.finishLocalWork()}''')
    # Queued worker operations: notify only after the existing queue returns success.
    rep('if useLocalWorker {try await runLocalQueue(op);return}', 'if useLocalWorker {try await runLocalQueue(op);transferNotice("انتهت معالجة التخزينات المحلية.","Local save processing finished.");return}')
    rep('            recordLog("Queue","\\(op.rawValue.capitalized) batch completed, \\(total) results. Results copied to Files where supported.")\n            status="Ready"', """            recordLog("Queue","\\(op.rawValue.capitalized) batch completed, \\(total) results. Results copied to Files where supported.")
            status="Ready"
            transferNotice(op == .encrypt ? "اكتمل طابور التشفير." : "اكتملت معالجة التخزينات.",op == .encrypt ? "Encryption queue completed." : "Save processing completed.")""")
    # Preserve navigation, but never restart an unconfirmed submission or PS5 session.
    rep('private enum MobileTab: Hashable { case home, saves, smart, activity, settings }','private enum MobileTab: String, Hashable { case home, saves, smart, activity, settings }')
    rep('private var tab: MobileTab = (ProcessInfo.processInfo.arguments.contains("--mazen-unified-smoke") || ProcessInfo.processInfo.arguments.contains("--mazen-import-ui-test")) ? .smart : .home','private var tab: MobileTab = (ProcessInfo.processInfo.arguments.contains("--mazen-unified-smoke") || ProcessInfo.processInfo.arguments.contains("--mazen-import-ui-test") || ProcessInfo.processInfo.arguments.contains("--mazen-handoff-smoke")) ? .smart : (MobileTab(rawValue:UserDefaults.standard.string(forKey:"mazen.last.tab") ?? "") ?? .home)')
    rep('.onChange(of:tab){_,value in if value == .settings {Task{await model.refreshAccountStatus()}}}', '''.onChange(of:tab){_,value in
            UserDefaults.standard.set(value.rawValue,forKey:"mazen.last.tab")
            if value == .settings {Task{await model.refreshAccountStatus()}}
        }''')
    rep('            Section("Save operations") {','''            Section("Save operations") {
                if !model.transferRecoveryNote.isEmpty {
                    Text(model.localized(model.transferRecoveryNote)).font(.caption).foregroundStyle(.orange)
                }''')
    rep('                if model.busy { Button("Pause",role:.cancel) {model.cancel()} }','''                if model.busy {
                    Text(model.localized(model.backgroundExecutionStatus)).font(.caption).foregroundStyle(.secondary)
                    Button("Pause",role:.cancel) {model.cancel()}
                }''')
    rep('                Toggle("Continue work in background",isOn:Binding(get:{model.backgroundWork},set:{model.setBackgroundWork($0)})).disabled(model.busy)','''                Toggle("Continue work in background",isOn:Binding(get:{model.backgroundWork},set:{model.setBackgroundWork($0)})).disabled(model.busy)
                Toggle("Transfer completion notifications",isOn:Binding(get:{model.transferNotifications},set:{model.setTransferNotifications($0)})).disabled(model.notificationPermissionPending)
                if !model.notificationSettingStatus.isEmpty {Text(model.localized(model.notificationSettingStatus)).font(.caption).foregroundStyle(.orange)}
                Text(model.localized(model.backgroundExecutionStatus)).font(.caption).foregroundStyle(.secondary)''')
    rep('            if model.downloading && model.downloadPhase != "select" && model.downloadPhase != "finish" {','''            if model.downloading {
                Text(model.localized(model.backgroundExecutionStatus)).font(.caption).foregroundStyle(.secondary)
            }
            if !model.transferRecoveryNote.isEmpty {Text(model.localized(model.transferRecoveryNote)).font(.caption).foregroundStyle(.orange)}
            if model.downloading && model.downloadPhase != "select" && model.downloadPhase != "finish" {''')
    app.write_text(s)
    p=root/'App/RegionView.swift'
    s=p.read_text()
    a='                    if !model.uploading {\n                        Text((privacyMode ? "Hidden in Privacy mode" : model.uploadStatus))'
    assert s.count(a)==1
    s=s.replace(a,'''                    if model.uploading {
                        Text(model.localized(model.backgroundExecutionStatus)).font(.caption).foregroundStyle(.secondary)
                    }
                    if !model.transferRecoveryNote.isEmpty {Text(model.localized(model.transferRecoveryNote)).font(.caption).foregroundStyle(.orange)}
                    if !model.uploading {
                        Text((privacyMode ? "Hidden in Privacy mode" : model.uploadStatus))''')
    p.write_text(s)
    p=root/'App/WorkExecutionLease.swift'
    s=p.read_text().replace('GarlicTransfer active work','MAZEN-ST active work').replace('title:"GarlicTransfer"','title:"MAZEN-ST"').replace('active.updateTitle("GarlicTransfer"','active.updateTitle("MAZEN-ST"')
    p.write_text(s)
    p=root/'project.yml'
    s=p.read_text()
    a='BGTaskSchedulerPermittedIdentifiers: ["dev.mazenst.ios.work.*"]'
    assert s.count(a)==1
    p.write_text(s.replace(a,'BGTaskSchedulerPermittedIdentifiers: ["dev.mazenst.ios.unifiedpreview.work.*"]'))
    translations={
        "Transfer completion notifications":"إشعارات اكتمال النقل",
        "Notifications are not authorized by iOS.":"لم يسمح iOS بالإشعارات. راجع إعدادات الإشعارات.",
        "Not requested yet":"لم يُطلب العمل بالخلفية بعد",
        "Requesting iOS background execution":"جاري طلب تصريح العمل بالخلفية من iOS",
        "Local file operation":"عملية ملفات محلية",
        "Background work disabled":"العمل بالخلفية متوقف",
        "Requested additional background execution time":"تم طلب وقت إضافي للعمل بالخلفية",
        "Extra background time unavailable":"الوقت الإضافي للعمل بالخلفية غير متاح",
        "iOS continued processing active":"iOS سمح باستمرار العملية بالخلفية",
        "Continued processing registration unavailable":"تعذّر تسجيل العمل المستمر؛ أبقِ التطبيق مفتوحًا",
        "Continued processing unavailable for this signing identifier, using standard background time.":"العمل المستمر غير متاح لهوية التوقيع الحالية. وقت الخلفية محدود.",
        "iOS ended background execution":"أنهى iOS وقت العمل بالخلفية",
        "Operation ended":"انتهت العملية",
        "Operation paused or failed":"توقفت العملية أو فشلت",
        "A previous PS5 upload was interrupted. Check the console before restarting; no upload will restart automatically.":"انقطع رفع سابق. تحقق من PS5 قبل إعادة المحاولة؛ لن يعاد الرفع تلقائيًا.",
        "A previous PS5 download was interrupted. Completed original saves are preserved; reconnect explicitly for remaining saves.":"انقطع تنزيل سابق. الملفات المكتملة محفوظة؛ اتصل مجددًا لتنزيل المتبقي."
    }
    p=root/'App/Resources/ar.lproj/Localizable.strings'
    with p.open('a') as out:
        for en,ar in translations.items():out.write(f'\n"{en}" = "{ar}";')
