import SwiftUI
import WebKit
import UniformTypeIdentifiers
import GarlicCore

private struct UnifiedFailure: LocalizedError {
    let message: String
    var errorDescription: String? { message }
}
@MainActor final class GarageRuntime: ObservableObject {
    static let shared = GarageRuntime()
    @Published private(set) var base: URL?
    @Published private(set) var issue: String?
    private var started = false
    private let token = UUID().uuidString + UUID().uuidString
    private let http = URLSession(configuration: .ephemeral)
    let folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("MAZEN-Garage", isDirectory: true)

    func start() async throws {
        if base != nil { return }
        if !started {
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            let marker = folder.appendingPathComponent("ready.json")
            if FileManager.default.fileExists(atPath: marker.path) { try FileManager.default.removeItem(at: marker) }
            started = true
            let dir = folder.path, key = token
            DispatchQueue.global(qos: .userInitiated).async { MazenGarageRun(dir, key) }
        }
        for _ in 0..<180 {
            try Task.checkCancellation()
            if let data = try? Data(contentsOf: folder.appendingPathComponent("ready.json")),
               let value = try? JSONDecoder().decode(Ready.self, from: data),
               (1024...65535).contains(value.port),
               let url = URL(string: "http://127.0.0.1:\(value.port)") {
                base = url; issue = nil; return
            }
            try await Task.sleep(for: .milliseconds(500))
        }
        issue = "تعذّر تشغيل المحرر المحلي. أعد فتح التطبيق. لم تتغير التخزينات."
        throw UnifiedFailure(message: issue!)
    }
    private struct Ready: Decodable { let port: Int }
    func bootstrap() throws -> URL {
        guard let base else { throw UnifiedFailure(message: "Editor not ready") }
        var url = URLComponents(url: base, resolvingAgainstBaseURL: false)!
        url.path = "/"; url.queryItems = [.init(name: "sg_token", value: token)]
        return url.url!
    }
    func request(_ path: String, query: [URLQueryItem] = [], body: Data? = nil, contentType: String = "application/octet-stream") async throws -> Data {
        try await start()
        guard let base else { throw UnifiedFailure(message: "Editor not ready") }
        var components = URLComponents(url: base, resolvingAgainstBaseURL: false)!
        components.path = path; components.queryItems = query.isEmpty ? nil : query
        var request = URLRequest(url: components.url!)
        request.timeoutInterval = 25
        request.setValue(token, forHTTPHeaderField: "X-SaveGarage-Token")
        if let body {
            request.httpMethod = "POST"; request.httpBody = body
            request.setValue(contentType, forHTTPHeaderField: "Content-Type")
        }
        let (data, response) = try await http.data(for: request)
        guard let response = response as? HTTPURLResponse, response.statusCode == 200 else {
            let message = (try? JSONDecoder().decode(APIError.self, from: data))?.error ?? "request_failed"
            throw UnifiedFailure(message: message)
        }
        return data
    }
    private struct APIError: Decodable { let error: String }
    func close() async throws { _ = try await request("/api/mazen/close", body: Data("{}".utf8)) }
    func open(name: String, id: UUID, bytes: Data) async throws {
        _ = try await request("/api/mazen/open", query: [.init(name:"name",value:name),.init(name:"binding",value:id.uuidString)], body: bytes)
    }
    func export(id: UUID) async throws -> Data {
        try await request("/api/mazen/export",query:[.init(name:"binding",value:id.uuidString)])
    }
}

private struct EmbeddedGarageWeb: UIViewRepresentable {
    let url: URL
    let onExport: (String) -> Void
    let onError: (String) -> Void
    func makeCoordinator() -> Coordinator { Coordinator(self) }
    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .default()
        config.userContentController.add(context.coordinator, name:"saveGarageLocalFileExport")
        let web = WKWebView(frame:.zero,configuration:config)
        web.navigationDelegate = context.coordinator
        web.scrollView.bounces = false
        web.scrollView.minimumZoomScale=1; web.scrollView.maximumZoomScale=1
        web.scrollView.pinchGestureRecognizer?.isEnabled=false
        web.load(URLRequest(url:url))
        return web
    }
    func updateUIView(_ web: WKWebView, context: Context) { context.coordinator.owner = self }
    static func dismantleUIView(_ web: WKWebView, coordinator: Coordinator) {
        web.configuration.userContentController.removeScriptMessageHandler(forName:"saveGarageLocalFileExport")
        web.stopLoading()
    }
    final class Coordinator: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
        var owner: EmbeddedGarageWeb
        init(_ owner: EmbeddedGarageWeb) { self.owner=owner }
        func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
            guard message.frameInfo.isMainFrame, message.frameInfo.request.url?.host == "127.0.0.1",
                  let selection=message.body as? String, selection.range(of:#"^[a-f0-9]{24}$"#,options:.regularExpression) != nil else {return}
            owner.onExport(selection)
        }
        func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy)->Void) {
            if let target=navigationAction.request.url, target.host == "127.0.0.1", target.port == owner.url.port {decisionHandler(.allow)}
            else {
                if navigationAction.navigationType == .linkActivated, let target=navigationAction.request.url, target.scheme=="https" {
                    UIApplication.shared.open(target)
                }
                decisionHandler(.cancel)
            }
        }
        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { owner.onError("WebView: \(error.localizedDescription)") }
        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { owner.onError("WebView: \(error.localizedDescription)") }
        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.load(URLRequest(url:owner.url)) }
    }
}
private struct UnifiedExport: Identifiable { let url: URL; var id: URL {url} }
private struct ActiveGarage: Codable {
    let id: UUID
    let archive: UUID
    let path: String
    var acceptedSHA: String
}
@MainActor final class UnifiedLibraryModel: ObservableObject {
    @Published var archives: [SmartSaveArchive] = []
    @Published var message = ""
    @Published var importNotice: String?
    @Published var busy = false
    @Published var editorURL: URL?
    @Published var showEditor=false
    @Published var exportURL: URL?
    @Published var histories: [SmartSaveRevision] = []
    @Published var historyArchive: SmartSaveArchive?
    @Published private var active: ActiveGarage?
    private var manager: SmartSaveManager?
    private var syncBusy = false
    private let runtime = GarageRuntime.shared
    private let root = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0].appendingPathComponent("MAZEN-Smart-Saves",isDirectory:true)
    private var bindingURL: URL { root.appendingPathComponent("active.json") }
    private var sources: [String:String] {
        get { UserDefaults.standard.dictionary(forKey:"mazen.smart.source.v1") as? [String:String] ?? [:] }
        set { UserDefaults.standard.set(newValue,forKey:"mazen.smart.source.v1") }
    }
    var hasActive: Bool {active != nil}
    private func getManager() throws -> SmartSaveManager {
        if let manager { return manager }
        let new = try SmartSaveManager(root:root.appendingPathComponent("Archives",isDirectory:true))
        manager = new
        active = (try? Data(contentsOf:bindingURL)).flatMap { try? JSONDecoder().decode(ActiveGarage.self,from:$0) }
        return new
    }
    private func persist(_ value: ActiveGarage?) throws {
        if let value {
            try JSONEncoder().encode(value).write(to:bindingURL,options:.atomic)
        } else if FileManager.default.fileExists(atPath:bindingURL.path) {
            try FileManager.default.removeItem(at:bindingURL)
        }
        active = value
    }
    func reload() async {
        do { archives = try await getManager().archives() }
        catch {message = error.localizedDescription}
    }
    func importURLs(_ urls: [URL], source: UUID? = nil) async {
        guard !busy else {importNotice="هناك عملية جارية، جرب بعد انتهائها.";return}
        guard !urls.isEmpty else {importNotice="لم يتم اختيار أي ملف.";return}
        busy=true; defer {busy=false}
        message="جاري قراءة \(urls.count) ملف/مجلد…"
        do {
            if let source, sources.values.contains(source.uuidString) { message="هذه النتيجة موجودة في تخزيناتي.";importNotice=message;return }
            let imported = try await getManager().importFiles(urls)
            if let source, imported.count==1 {sources[imported[0].id.uuidString]=source.uuidString}
            // Publish the results returned by the transaction immediately, even
            // if a separate, older archive prevents a complete list refresh.
            let ids=Set(imported.map(\.id))
            archives=imported+archives.filter{!ids.contains($0.id)}
            let files=imported.reduce(0){$0+$1.fileCount}
            let slots=imported.flatMap(\.slots).filter{$0.supported && $0.name.hasPrefix("SARC")}.count
            message="تم استيراد \(imported.count) ملف/مجلد • \(files) ملف داخلي • \(slots) تخزينة SARC. الأصول محفوظة."
            if slots==0 {message += " لا توجد تخزينة SARC مفكوكة مدعومة؛ تحقق من صيغة الملف."}
            importNotice=message
            await reload()
        } catch {
            message="تعذّر الاستيراد: "+error.localizedDescription
            importNotice=message
        }
    }
    func isImported(_ source: UUID) -> Bool {sources.values.contains(source.uuidString)}
    func sourceID(_ archive: SmartSaveArchive) -> UUID? {sources[archive.id.uuidString].flatMap(UUID.init(uuidString:))}
    private func syncInternal(showStatus: Bool) async throws {
        guard !syncBusy else {throw UnifiedFailure(message:"busy")}
        guard var binding=active else {return}
        syncBusy=true; defer{syncBusy=false}
        let manager = try getManager()
        let data = try await runtime.export(id:binding.id)
        guard !data.isEmpty else {return}
        let digest=SmartSaveManager.sha256(data)
        if digest==binding.acceptedSHA {return}
        guard let current=try await manager.slots(in:binding.archive).first(where:{$0.relativePath==binding.path}) else {throw UnifiedFailure(message:"Save identity changed")}
        if digest==current.sha256 {
            // A crash between the atomic manager commit and binding update.
            binding.acceptedSHA=digest; try persist(binding);return
        }
        guard current.sha256==binding.acceptedSHA else {throw UnifiedFailure(message:"Archive revision changed; original preserved.")}
        _ = try await manager.replace(current,data:data)
        binding.acceptedSHA=digest; try persist(binding)
        if showStatus {message="تم التحقق والحفظ في نفس المسار. بقية الملفات لم تتغير."}
        await reload()
    }
    func sync(showStatus: Bool = true) async {
        guard active != nil, !busy, !syncBusy else {return}
        do { try await syncInternal(showStatus:showStatus) }
        catch { if error.localizedDescription != "busy" {message=error.localizedDescription} }
    }
    func edit(_ slot: SmartSaveSlot) async {
        guard !busy,slot.supported,slot.name.hasPrefix("SARC") else{return}
        busy=true;defer{busy=false}
        do {
            let manager=try getManager()
            if let value=active, value.archive==slot.archiveID,value.path==slot.relativePath {
                try await runtime.start();editorURL=try runtime.bootstrap();showEditor=true;return
            }
            if active != nil {
                try await syncInternal(showStatus:true)
            }
            try await runtime.close()
            try persist(nil)
            let file=try await manager.workingFile(for:slot)
            let bytes=try await Task.detached(priority:.utility){try Data(contentsOf:file)}.value
            try await manager.discardWorkingFile(file)
            let id=UUID()
            // Source identity is recorded before opening. A failure never touches the managed archive.
            try persist(ActiveGarage(id:id,archive:slot.archiveID,path:slot.relativePath,acceptedSHA:slot.sha256))
            do {try await runtime.open(name:String(slot.name.prefix(8)),id:id,bytes:bytes)}
            catch {try persist(nil);throw error}
            editorURL=try runtime.bootstrap();showEditor=true;message=""
        } catch {message=error.localizedDescription}
    }
    func standalone() async {
        guard !busy else{return};busy=true;defer{busy=false}
        do {
            _ = try getManager()
            if active != nil {try await syncInternal(showStatus:true);try await runtime.close();try persist(nil)}
            try await runtime.start();editorURL=try runtime.bootstrap();showEditor=true
        } catch {message=error.localizedDescription}
    }
    func resumeEditor() async {
        guard !busy else{return};busy=true;defer{busy=false}
        do { _ = try getManager(); try await runtime.start();editorURL=try runtime.bootstrap();showEditor=true }
        catch {message=error.localizedDescription}
    }
    func closeEditor() async {
        guard !busy,!syncBusy else{return};busy=true;defer{busy=false}
        do {
            if active != nil {
                do {try await syncInternal(showStatus:true)}
                catch where error.localizedDescription=="selection_changed" {
                    // The web editor closed/switched independently. Never write its result to the old archive.
                    message="أُغلق الربط السابق؛ بقيت نسخة التخزين الأصلية محفوظة."
                }
            }
            try await runtime.close();try persist(nil)
            showEditor=false
        } catch {message=error.localizedDescription}
    }
    func exportLocal(selection:String) async {
        do {
            let data=try await runtime.request("/api/local-file",query:[.init(name:"selectionId",value:selection)])
            try SmartSaveManager.validateJSAV(data)
            let directory=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
            try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:true)
            let state=try await runtime.request("/api/state")
            let obj=try JSONSerialization.jsonObject(with:state) as? [String:Any]
            let slots=obj?["slots"] as? [[String:Any]]
            let name=(slots?.first?["inner"] as? String ?? "SARC-export")
            guard name.range(of:#"^SARC[0-9]{4}$|^memory\.dat$"#,options:.regularExpression) != nil else {throw UnifiedFailure(message:"Invalid export name")}
            let output=directory.appendingPathComponent(name)
            try data.write(to:output,options:.atomic);exportURL=output
        } catch {message=error.localizedDescription}
    }
    func package(_ archive: SmartSaveArchive, encrypt: Bool) async -> URL? {
        guard !busy else{return nil};busy=true;defer{busy=false}
        do {
            _ = try getManager()
            if active?.archive==archive.id {try await syncInternal(showStatus:true)}
            let dir=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
            try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)
            let file=dir.appendingPathComponent("MAZEN-\(archive.id.uuidString.prefix(8)).zip")
            let result=try await getManager().exportArchive(archive.id,to:file,forEncryption:encrypt)
            message="تم فحص SHA-256 وإعادة تجميع الملفات."
            await reload();return result
        } catch {message=error.localizedDescription;return nil}
    }
    #if targetEnvironment(simulator)
    func simulatorSmoke() async {
        guard ProcessInfo.processInfo.arguments.contains("--mazen-unified-smoke"),
              let fixture=Bundle.main.resourceURL?.appendingPathComponent("SARC0007"),
              FileManager.default.fileExists(atPath:fixture.path) else{return}
        let marker=root.appendingPathComponent("unified-smoke.txt")
        do {
            await importURLs([fixture])
            importNotice=nil
            guard let archive=archives.last(where:{$0.name=="SARC0007"}), let slot=archive.slots.first else {throw UnifiedFailure(message:"no imported fixture")}
            await edit(slot)
            guard showEditor else {throw UnifiedFailure(message:"editor open failed: "+message)}
            let before=try await runtime.request("/api/state")
            guard let state=try JSONSerialization.jsonObject(with:before) as? [String:Any],
                  let selection=state["selectionId"] as? String,
                  let slots=state["slots"] as? [[String:Any]],let item=slots.first,
                  let file=item["file"] as? String,
                  let rows=item["items"] as? [[String:Any]],
                  let cash=rows.first(where:{$0["kind"] as? String=="cash"}),
                  let inv=cash["inv"],let idx=cash["idx"] else{throw UnifiedFailure(message:"fixture state missing")}
            let payload:[String:Any]=["slot":file,"selectionId":selection,"money":[["inv":inv,"idx":idx,"value":500,"newValue":750]]]
            let req=try JSONSerialization.data(withJSONObject:payload)
            _ = try await runtime.request("/api/patch",body:req,contentType:"application/json")
            for _ in 0..<160 {
                try await Task.sleep(for:.milliseconds(250))
                let response=try await runtime.request("/api/state")
                if let obj=try JSONSerialization.jsonObject(with:response) as? [String:Any],
                   let job=obj["job"] as? [String:Any],let status=job["status"] as? String,status != "running" {
                    guard status=="done" else{throw UnifiedFailure(message:"fixture patch failed")}
                    break
                }
            }
            // The WebView task may have already synchronized the same result.
            for _ in 0..<30 {
                await sync()
                if archives.first(where:{$0.id==archive.id})?.changedPaths==["SARC0007"] {break}
                try await Task.sleep(for:.milliseconds(300))
            }
            guard let edited=archives.first(where:{$0.id==archive.id}),edited.changedPaths==["SARC0007"],
                  edited.slots.first?.sha256 != slot.sha256 else {throw UnifiedFailure(message:"manager commit not visible")}
            try Data("PASS: native import, editor HTTP, actual patch, automatic manager commit".utf8).write(to:marker,options:.atomic)
        } catch {
            try? Data(("FAIL: "+error.localizedDescription).utf8).write(to:marker,options:.atomic)
        }
    }
    #endif
    func history(_ archive: SmartSaveArchive) async {
        do {histories=try await getManager().backups(archive.id);historyArchive=archive}
        catch {message=error.localizedDescription}
    }
    func exportBackup(_ archive:SmartSaveArchive,revision:Int) async {
        do {
            let directory=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
            try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:true)
            exportURL=try await getManager().exportBackup(archive.id,revision:revision,to:directory.appendingPathComponent("MAZEN-backup-r\(revision).zip"))
        } catch {message=error.localizedDescription}
    }
    func restore(_ archive: SmartSaveArchive, revision:Int) async {
        guard !busy else{return};busy=true;defer{busy=false}
        do {
            if active?.archive==archive.id {throw UnifiedFailure(message:"أغلق التخزينة في المحرر أولًا.")}
            _ = try await getManager().restore(archive.id,revision:revision)
            historyArchive=nil;message="تم استرجاع النسخة، والنسخ الأخرى محفوظة.";await reload()
        } catch {message=error.localizedDescription}
    }
}

private enum UnifiedImportMode:String,Identifiable {
    case file,folder,local
    var id:String {rawValue}
}
private struct UnifiedDocumentPicker:UIViewControllerRepresentable {
    let folder:Bool
    let selected:([URL])->Void
    let canceled:()->Void
    func makeCoordinator()->Coordinator {Coordinator(self)}
    func makeUIViewController(context:Context)->UIDocumentPickerViewController {
        let picker=UIDocumentPickerViewController(forOpeningContentTypes:folder ? [.folder] : [.zip,.data],asCopy:!folder)
        // The multi-select Open/Add confirmation path can stall inside iOS/LiveContainer.
        // One provider URL at a time, copied by the system; local batch selection is separate.
        picker.allowsMultipleSelection=false
        picker.delegate=context.coordinator
        let imports=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0].appendingPathComponent("Imports",isDirectory:true)
        try? FileManager.default.createDirectory(at:imports,withIntermediateDirectories:true)
        picker.directoryURL=imports
        return picker
    }
    func updateUIViewController(_ controller:UIDocumentPickerViewController,context:Context) {context.coordinator.owner=self}
    final class Coordinator:NSObject,UIDocumentPickerDelegate {
        var owner:UnifiedDocumentPicker
        private var finished=false
        init(_ owner:UnifiedDocumentPicker){self.owner=owner}
        func documentPicker(_ controller:UIDocumentPickerViewController,didPickDocumentsAt urls:[URL]) {
            guard !finished else{return};finished=true
            if urls.isEmpty {owner.canceled()} else {owner.selected(urls)}
        }
        func documentPickerWasCancelled(_ controller:UIDocumentPickerViewController) {
            guard !finished else{return};finished=true;owner.canceled()
        }
    }
}
@MainActor struct UnifiedLibraryView: View {
    @ObservedObject var model: Model
    @StateObject private var library=UnifiedLibraryModel()
    @State private var picker:UnifiedImportMode?
    private struct PendingImport {let urls:[URL];let scoped:[URL]}
    @State private var pendingImport:PendingImport?
    @State private var share: UnifiedExport?
    @State private var chosen: Set<UUID> = []
    @Environment(\.locale) private var locale
    private func l(_ ar:String,_ en:String)->String {locale.language.languageCode?.identifier=="ar" ? ar : en}
    private func finishPick(_ urls:[URL]) {
        guard pendingImport == nil else{return}
        let scoped=urls.filter{$0.startAccessingSecurityScopedResource()}
        pendingImport=PendingImport(urls:urls,scoped:scoped)
        picker=nil
    }
    private func importAfterDismissal() {
        guard let pending=pendingImport else{return}
        pendingImport=nil
        Task {
            defer{pending.scoped.forEach{$0.stopAccessingSecurityScopedResource()}}
            // Keep provider access through dismissal, then run import after
            // the picker actually closes so progress/result can present.
            await library.importURLs(pending.urls)
        }
    }

    var body: some View {
        List {
            Section(l("مدير التخزينات الذكي","Smart Save Manager")) {
                Button {picker = .file} label:{Label(l("استيراد ZIP أو تخزينات","Import ZIP or saves"),systemImage:"doc.badge.plus")}
                    .accessibilityIdentifier("unified-import-file")
                Button {picker = .folder} label:{Label(l("استيراد مجلد","Import folder"),systemImage:"folder.badge.plus")}
                    .accessibilityIdentifier("unified-import-folder")
                Button {picker = .local} label:{Label(l("اختيار ZIP من مجلد التطبيق (دفعة واحدة)","Import local ZIPs (batch)"),systemImage:"archivebox")}
                    .accessibilityIdentifier("unified-import-local")
                Text(l("إذا لم يستجب اختيار الملفات، ضع ZIP في Files ← على الـiPhone ← MAZEN-ST ← Imports، ثم استخدم اختيار ZIP المحلي.","If Files does not respond, copy ZIPs to Files → On My iPhone → MAZEN-ST → Imports and use local ZIP import.")).font(.caption).foregroundStyle(.secondary)
                Button {Task{await library.standalone()}} label:{Label(l("فتح Save Garage بشكل مستقل","Open standalone Save Garage"),systemImage:"gamecontroller")}
                if library.hasActive {Button {Task{await library.resumeEditor()}} label:{Label(l("متابعة التخزينة الحالية","Resume current save"),systemImage:"arrow.uturn.forward")}}
                if !chosen.isEmpty {
                    Button {
                        Task {
                            do {
                                let target=try model.importTarget(for:.encrypt)
                                var urls=[URL](), origins=[URL:UUID]()
                                let selected=library.archives.filter{chosen.contains($0.id)}
                                for archive in selected {
                                    guard let url=await library.package(archive,encrypt:true) else{return}
                                    urls.append(url)
                                    if let id=library.sourceID(archive) {origins[url]=id}
                                }
                                model.importFiles(urls,operation:.encrypt,target:target,smartSourceIDs:origins)
                                chosen.removeAll()
                            } catch {library.message=error.localizedDescription}
                        }
                    } label:{Label(l("تجهيز المحدد للتشفير (\(chosen.count))","Queue selected (\(chosen.count))"),systemImage:"lock.shield")}
                    .disabled(model.busy)
                }
                if library.busy {ProgressView(l("جاري العمل…","Working…"))}
                if !library.message.isEmpty {Text(library.message).font(.caption).foregroundStyle(.secondary).textSelection(.enabled)}
            }
            Section(l("نتائج فك التشفير","Decrypted results")) {
                let results=model.items.filter{$0.operation == .decrypt && $0.phase=="done"}
                if results.isEmpty {Text(l("ستظهر النتائج هنا بعد فك التشفير.","Results appear after decryption.")).foregroundStyle(.secondary)}
                ForEach(results) {item in
                    Button {
                        Task {
                            do {
                                let url=try await model.smartWorkspaceExport(item.id)
                                await library.importURLs([url],source:item.id)
                            } catch {library.message=error.localizedDescription}
                        }
                    } label:{Label(item.filename,systemImage:library.isImported(item.id) ? "checkmark.circle" : "arrow.down.doc")}
                    .disabled(library.isImported(item.id))
                }
            }
            ForEach(library.archives) {archive in
                Section {
                    Text("\(archive.fileCount) files • r\(archive.revision) • \(archive.changedPaths.count) changed").font(.caption).foregroundStyle(.secondary)
                    ForEach(archive.slots) {slot in
                        Button {Task{await library.edit(slot)}} label:{
                            VStack(alignment:.leading,spacing:5) {
                                Label(slot.name,systemImage:slot.changed ? "checkmark.seal.fill" : "doc.text")
                                    .font(.headline)
                                Text(slot.relativePath).font(.caption).foregroundStyle(.secondary)
                                Text(ByteCountFormatter.string(fromByteCount:Int64(slot.byteSize),countStyle:.file)+" • "+slot.modifiedAt.formatted(date:.abbreviated,time:.shortened)).font(.caption2)
                            }
                        }.disabled(!slot.supported || !slot.name.hasPrefix("SARC"))
                          .accessibilityIdentifier("unified-slot-"+slot.name)
                    }
                    if !archive.changedPaths.isEmpty {
                        DisclosureGroup(l("الملفات المعدلة","Changed files")) {
                            ForEach(archive.changedPaths,id:\.self) {Text($0).font(.caption)}
                        }
                    }
                    Button {Task{await library.history(archive)}} label:{Label(l("النسخ الاحتياطية","Backups"),systemImage:"clock.arrow.circlepath")}
                    Button {Task{if let file=await library.package(archive,encrypt:false){share=UnifiedExport(url:file)}}} label:{Label(l("تصدير ZIP","Export ZIP"),systemImage:"square.and.arrow.up")}
                    Button {
                        Task {
                            do {
                                let target=try model.importTarget(for:.encrypt)
                                if let file=await library.package(archive,encrypt:true) {
                                    model.importFiles([file],operation:.encrypt,target:target,smartSourceID:library.sourceID(archive))
                                }
                            } catch {library.message=error.localizedDescription}
                        }
                    } label:{Label(l("فحص وتجهيز إعادة التشفير","Validate & queue encryption"),systemImage:"lock.shield")}.disabled(model.busy)
                } header:{
                    Button {
                        if chosen.contains(archive.id) {chosen.remove(archive.id)} else {chosen.insert(archive.id)}
                    } label:{Label(archive.name,systemImage:chosen.contains(archive.id) ? "checkmark.circle.fill" : "circle")}
                }
            }
        }
        .navigationTitle(l("تخزيناتي","My saves"))
        .sheet(item:$picker,onDismiss:importAfterDismissal) { mode in
            if mode == .local {
                LocalSaveZIPPicker(operation:.encrypt,onPick:{urls in finishPick(urls)},onCancel:{picker=nil})
            } else {
                UnifiedDocumentPicker(folder:mode == .folder,selected:{urls in finishPick(urls)},canceled:{picker=nil})
            }
        }
        .alert(l("نتيجة الاستيراد","Import result"),isPresented:Binding(get:{library.importNotice != nil},set:{if !$0 {library.importNotice=nil}})) {
            Button(l("تم","OK"),role:.cancel){library.importNotice=nil}
        } message:{Text(library.importNotice ?? "")}
        .disabled(library.busy)
        .task {
            await library.reload()
            #if targetEnvironment(simulator)
            if ProcessInfo.processInfo.arguments.contains("--mazen-import-ui-test") {
                if let fixture=Bundle.main.resourceURL?.appendingPathComponent("ImportFixture.zip"),FileManager.default.fileExists(atPath:fixture.path) {
                    let folder=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0].appendingPathComponent("Imports",isDirectory:true)
                    try? FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
                    let target=folder.appendingPathComponent("ImportFixture.zip")
                    if !FileManager.default.fileExists(atPath:target.path) {try? FileManager.default.copyItem(at:fixture,to:target)}
                }
            } else {await library.simulatorSmoke()}
            #endif
        }
        .refreshable {await library.reload()}
        .sheet(item:$share) {item in UnifiedShare(url:item.url)}
        .sheet(item:$library.historyArchive) {archive in
            NavigationStack {List(library.histories) {revision in
                VStack(alignment:.leading) {
                    Text("r\(revision.revision) • \(revision.reason)")
                    Text(revision.date.formatted()).font(.caption)
                    HStack {
                        Button(l("استرجاع","Restore")) {Task{await library.restore(archive,revision:revision.revision)}}.buttonStyle(.bordered)
                        Button(l("تصدير","Export")) {Task{await library.exportBackup(archive,revision:revision.revision)}}.buttonStyle(.bordered)
                    }
                }
            }.navigationTitle(l("استرجاع النسخ","Restore backups"))
              .toolbar {ToolbarItem(placement:.cancellationAction){Button(l("إغلاق","Close")){library.historyArchive=nil}}}
              .sheet(isPresented:Binding(get:{library.exportURL != nil},set:{if !$0 {library.exportURL=nil}})) {
                  if let url=library.exportURL {UnifiedShare(url:url)}
              }
            }
        }
        .fullScreenCover(isPresented:$library.showEditor) {
            VStack(spacing:0) {
                HStack {
                    Button {library.showEditor=false} label:{Image(systemName:"chevron.backward").padding(8)}.accessibilityLabel(l("الرجوع دون الإغلاق","Back without closing"))
                    Spacer()
                    Text("Save Garage").font(.headline)
                    Spacer()
                    Button {Task{await library.closeEditor()}} label:{Image(systemName:"xmark.circle").padding(8)}.accessibilityLabel(l("إغلاق التخزينة","Close save"))
                }.padding(.horizontal,8)
                if let url=library.editorURL {
                    EmbeddedGarageWeb(url:url,onExport:{id in Task{await library.exportLocal(selection:id)}},onError:{library.message=$0})
                }
                if !library.message.isEmpty {Text(library.message).font(.caption2).lineLimit(3).padding(5)}
                if library.hasActive {
                    Button {Task{await library.sync()}} label:{Label(l("حفظ في تخزيناتي","Sync to my saves"),systemImage:"checkmark.shield")}
                        .buttonStyle(.borderedProminent).padding(6)
                }
            }
            .interactiveDismissDisabled()
            .sheet(isPresented:Binding(get:{library.exportURL != nil},set:{if !$0 {library.exportURL=nil}})) {
                if let url=library.exportURL {UnifiedShare(url:url)}
            }
            .task {
                while !Task.isCancelled {
                    await library.sync(showStatus:true)
                    try? await Task.sleep(for:.seconds(2))
                }
            }
        }
    }
}
private struct UnifiedShare: UIViewControllerRepresentable {
    let url: URL
    func makeUIViewController(context:Context)->UIActivityViewController {UIActivityViewController(activityItems:[url],applicationActivities:nil)}
    func updateUIViewController(_ vc:UIActivityViewController,context:Context){}
}
