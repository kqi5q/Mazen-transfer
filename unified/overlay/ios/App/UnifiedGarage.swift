import SwiftUI
import WebKit
import UniformTypeIdentifiers
import GarlicCore

private struct UnifiedFailure: LocalizedError {
    let message: String
    var errorDescription: String? { message }
}
private struct ActiveXeno: Codable {
    let id: UUID
    let archive: UUID
    let path: String
    var revision: Int
    var acceptedSHA: String
}
@MainActor final class GarageRuntime: ObservableObject {
    static let shared = GarageRuntime()
    @Published private(set) var base: URL?
    @Published private(set) var xenoBase: URL?
    @Published private(set) var issue: String?
    private var started = false
    private let token = UUID().uuidString + UUID().uuidString
    private let xenoToken = UUID().uuidString + UUID().uuidString
    private let http = URLSession(configuration: .ephemeral)
    let folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("MAZEN-Garage", isDirectory: true)

    func start() async throws {
        if base != nil { return }
        if !started {
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            let marker = folder.appendingPathComponent("ready.json")
            if FileManager.default.fileExists(atPath: marker.path) { try FileManager.default.removeItem(at: marker) }
            started = true
            let dir = folder.path, key = token, xkey = xenoToken
            DispatchQueue.global(qos: .userInitiated).async { MazenGarageRun(dir, key, xkey) }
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
    func startXeno() async throws {
        try await start()
        if xenoBase != nil {return}
        for _ in 0..<180 {
            try Task.checkCancellation()
            if let data=try? Data(contentsOf:folder.appendingPathComponent("xeno-ready.json")),
               let value=try? JSONDecoder().decode(Ready.self,from:data),
               (1024...65535).contains(value.port),
               let url=URL(string:"http://127.0.0.1:\(value.port)") {xenoBase=url;return}
            try await Task.sleep(for:.milliseconds(500))
        }
        throw UnifiedFailure(message:"تعذّر تشغيل محرر MAZEN. لم تتغير التخزينة؛ اختر Save Garage أو حاول لاحقًا.")
    }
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
    func xenoBootstrap() async throws -> URL {
        try await startXeno()
        guard let xenoBase else {throw UnifiedFailure(message:"محرر MAZEN غير جاهز.")}
        var url=URLComponents(url:xenoBase,resolvingAgainstBaseURL:false)!
        url.path="/";url.queryItems=[.init(name:"mz_token",value:xenoToken)]
        return url.url!
    }
    func xenoRequest(_ path:String,query:[URLQueryItem]=[],body:Data?=nil) async throws -> (Data,HTTPURLResponse) {
        try await startXeno()
        guard let xenoBase else{throw UnifiedFailure(message:"محرر MAZEN غير جاهز.")}
        var components=URLComponents(url:xenoBase,resolvingAgainstBaseURL:false)!
        components.path=path;components.queryItems=query.isEmpty ? nil:query
        var request=URLRequest(url:components.url!);request.timeoutInterval=45
        request.setValue(xenoToken,forHTTPHeaderField:"X-Mazen-Xeno-Token")
        request.setValue("mazen_xeno=\(xenoToken)",forHTTPHeaderField:"Cookie")
        if let body {request.httpMethod="POST";request.httpBody=body;request.setValue("application/octet-stream",forHTTPHeaderField:"Content-Type")}
        let (data,response)=try await http.data(for:request)
        guard let response=response as? HTTPURLResponse else{throw UnifiedFailure(message:"استجابة محرر MAZEN غير صالحة.")}
        guard response.statusCode==200 else {
            let error=(try? JSONDecoder().decode(APIError.self,from:data))?.error ?? "request_failed"
            throw UnifiedFailure(message:error)
        }
        return (data,response)
    }
    fileprivate func xenoOpen(_ binding:ActiveXeno,name:String,bytes:Data) async throws {
        let query=[URLQueryItem(name:"binding",value:binding.id.uuidString),
                   URLQueryItem(name:"archive",value:binding.archive.uuidString),
                   URLQueryItem(name:"path",value:binding.path),
                   URLQueryItem(name:"revision",value:String(binding.revision)),
                   URLQueryItem(name:"sha",value:binding.acceptedSHA),
                   URLQueryItem(name:"name",value:name)]
        _ = try await xenoRequest("/api/mazen-xeno/open",query:query,body:bytes)
    }
    func xenoClose() async throws {_ = try await xenoRequest("/api/mazen-xeno/close",body:Data("{}".utf8))}
    fileprivate func xenoExport(_ binding:ActiveXeno) async throws -> Data {
        let query=[URLQueryItem(name:"id",value:binding.id.uuidString),
                   URLQueryItem(name:"archive",value:binding.archive.uuidString),
                   URLQueryItem(name:"path",value:binding.path),
                   URLQueryItem(name:"revision",value:String(binding.revision)),
                   URLQueryItem(name:"sha",value:binding.acceptedSHA)]
        let (data,response)=try await xenoRequest("/api/mazen-xeno/export",query:query)
        for (key,expected) in [("X-Mazen-Binding",binding.id.uuidString),
                               ("X-Mazen-Archive",binding.archive.uuidString),
                               ("X-Mazen-Relative-Path",binding.path),
                               ("X-Mazen-Revision",String(binding.revision)),
                               ("X-Mazen-Source-SHA256",binding.acceptedSHA)] {
            guard response.value(forHTTPHeaderField:key)==expected else{throw UnifiedFailure(message:"تغيّرت هوية التخزينة؛ لم يتم الحفظ.")}
        }
        return data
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
    @Published var trash:[SmartSaveArchive]=[]
    @Published var message = ""
    @Published var importNotice: String?
    @Published var lastImportedArchiveID: UUID?
    @Published var busy = false
    @Published var editorURL: URL?
    @Published var showEditor=false
    @Published var exportURL: URL?
    @Published var histories: [SmartSaveRevision] = []
    @Published var historyArchive: SmartSaveArchive?
    @Published private var active: ActiveGarage?
    @Published private var activeXeno: ActiveXeno?
    private var manager: SmartSaveManager?
    private var syncBusy = false
    private let runtime = GarageRuntime.shared
    private let root = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0].appendingPathComponent("MAZEN-Smart-Saves",isDirectory:true)
    private var bindingURL: URL { root.appendingPathComponent("active.json") }
    private var xenoBindingURL: URL { root.appendingPathComponent("active-editor.json") }
    private var sources: [String:String] {
        get { UserDefaults.standard.dictionary(forKey:"mazen.smart.source.v1") as? [String:String] ?? [:] }
        set { UserDefaults.standard.set(newValue,forKey:"mazen.smart.source.v1") }
    }
    var hasActive: Bool {active != nil || activeXeno != nil}
    var activeEditorTitle:String {activeXeno == nil ? "Save Garage" : "MAZEN editor"}
    var activeArchive:SmartSaveArchive? {
        let id=activeXeno?.archive ?? active?.archive
        return id.flatMap{archiveID in archives.first{$0.id==archiveID}}
    }
    private func getManager() throws -> SmartSaveManager {
        if let manager { return manager }
        let new = try SmartSaveManager(root:root.appendingPathComponent("Archives",isDirectory:true))
        manager = new
        active = (try? Data(contentsOf:bindingURL)).flatMap { try? JSONDecoder().decode(ActiveGarage.self,from:$0) }
        activeXeno = (try? Data(contentsOf:xenoBindingURL)).flatMap { try? JSONDecoder().decode(ActiveXeno.self,from:$0) }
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
    private func persistXeno(_ value:ActiveXeno?) throws {
        if let value {try JSONEncoder().encode(value).write(to:xenoBindingURL,options:.atomic)}
        else if FileManager.default.fileExists(atPath:xenoBindingURL.path) {try FileManager.default.removeItem(at:xenoBindingURL)}
        activeXeno=value
    }
    func reload() async {
        do { archives = try await getManager().archives();trash=try await getManager().trashedArchives() }
        catch {message = error.localizedDescription}
    }
    func importURLs(_ urls: [URL], source: UUID? = nil) async {
        guard !busy else {importNotice="هناك عملية جارية، جرب بعد انتهائها.";return}
        guard !urls.isEmpty else {importNotice="لم يتم اختيار أي ملف.";return}
        busy=true; defer {busy=false}
        importNotice=nil;lastImportedArchiveID=nil
        message="جاري قراءة \(urls.count) ملف/مجلد…"
        do {
            if let source, sources.values.contains(source.uuidString) { message="هذه النتيجة موجودة في تخزيناتي.";importNotice=message;return }
            let imported = try await getManager().importFiles(urls)
            if let source, imported.count==1 {sources[imported[0].id.uuidString]=source.uuidString}
            // Publish the results returned by the transaction immediately, even
            // if a separate, older archive prevents a complete list refresh.
            let ids=Set(imported.map(\.id))
            archives=imported+archives.filter{!ids.contains($0.id)}
            lastImportedArchiveID=imported.first?.id
            let files=imported.reduce(0){$0+$1.fileCount}
            let slots=imported.flatMap(\.slots).filter{$0.supported && $0.name.hasPrefix("SARC")}.count
            message="تم استيراد \(imported.count) ملف/مجلد • \(files) ملف داخلي • \(slots) تخزينة SARC. الأصول محفوظة."
            if slots==0 {message += " لا توجد تخزينة SARC مفكوكة مدعومة؛ تحقق من صيغة الملف."}
            let status=message
            await reload()
            importNotice=status
        } catch {
            message="تعذّر الاستيراد: "+error.localizedDescription
            importNotice=message
        }
    }
    func inspectDoctor(_ archive:SmartSaveArchive) async throws -> SmartSaveDoctorReport {
        guard !busy else {throw UnifiedFailure(message:"هناك عملية جارية.")}
        return try await getManager().inspectSave(archive.id,expectedRevision:archive.revision)
    }
    func isImported(_ source: UUID) -> Bool {sources.values.contains(source.uuidString)}
    func sourceID(_ archive: SmartSaveArchive) -> UUID? {sources[archive.id.uuidString].flatMap(UUID.init(uuidString:))}
    private func syncInternal(showStatus: Bool) async throws {
        guard !syncBusy else {throw UnifiedFailure(message:"busy")}
        syncBusy=true; defer{syncBusy=false}
        let manager = try getManager()
        if var binding=activeXeno {
            let data=try await runtime.xenoExport(binding)
            guard !data.isEmpty else{return}
            let digest=SmartSaveManager.sha256(data)
            if digest==binding.acceptedSHA {return}
            guard let current=try await manager.slots(in:binding.archive).first(where:{$0.relativePath==binding.path}) else {
                throw UnifiedFailure(message:"تعذّر العثور على مسار التخزينة المحدد.")
            }
            if digest==current.sha256 {
                binding.revision=current.revision;binding.acceptedSHA=digest;try persistXeno(binding);return
            }
            guard current.revision==binding.revision,current.sha256==binding.acceptedSHA else {
                throw UnifiedFailure(message:"تغيّرت مراجعة التخزينة منذ فتح المحرر؛ لم يُستبدل أي ملف.")
            }
            let updated=try await manager.replace(current,data:data)
            guard let newSlot=updated.slots.first(where:{$0.relativePath==binding.path}) else {
                throw UnifiedFailure(message:"تعذّر التحقق من نتيجة المحرر.")
            }
            binding.revision=newSlot.revision;binding.acceptedSHA=digest;try persistXeno(binding)
            if showStatus {message="تم التحقق والحفظ في نفس التخزينة. بقية الملفات محفوظة."}
            await reload();return
        }
        guard var binding=active else {return}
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
        guard (active != nil || activeXeno != nil), !busy, !syncBusy else {return}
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
            if active != nil || activeXeno != nil {
                try await syncInternal(showStatus:true)
            }
            if activeXeno != nil {try await runtime.xenoClose();try persistXeno(nil)}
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
    func editWithMazen(_ slot:SmartSaveSlot) async {
        guard !busy,slot.supported,slot.name.hasPrefix("SARC") else{return}
        busy=true;defer{busy=false}
        do {
            let manager=try getManager()
            if let value=activeXeno,value.archive==slot.archiveID,value.path==slot.relativePath {
                editorURL=try await runtime.xenoBootstrap();showEditor=true;return
            }
            if active != nil || activeXeno != nil {try await syncInternal(showStatus:true)}
            if active != nil {try await runtime.close();try persist(nil)}
            if activeXeno != nil {try await runtime.xenoClose();try persistXeno(nil)}
            let file=try await manager.workingFile(for:slot)
            let bytes=try await Task.detached(priority:.utility){try Data(contentsOf:file)}.value
            try await manager.discardWorkingFile(file)
            let binding=ActiveXeno(id:UUID(),archive:slot.archiveID,path:slot.relativePath,
                                   revision:slot.revision,acceptedSHA:slot.sha256)
            try persistXeno(binding)
            do {try await runtime.xenoOpen(binding,name:slot.name,bytes:bytes)}
            catch {try persistXeno(nil);throw error}
            editorURL=try await runtime.xenoBootstrap();showEditor=true;message=""
        } catch {message=error.localizedDescription}
    }
    func standalone() async {
        guard !busy else{return};busy=true;defer{busy=false}
        do {
            _ = try getManager()
            if active != nil || activeXeno != nil {
                try await syncInternal(showStatus:true)
                if active != nil {try await runtime.close();try persist(nil)}
                if activeXeno != nil {try await runtime.xenoClose();try persistXeno(nil)}
            }
            try await runtime.start();editorURL=try runtime.bootstrap();showEditor=true
        } catch {message=error.localizedDescription}
    }
    func resumeEditor() async {
        guard !busy else{return};busy=true;defer{busy=false}
        do {
            _ = try getManager()
            if activeXeno != nil {editorURL=try await runtime.xenoBootstrap()}
            else {try await runtime.start();editorURL=try runtime.bootstrap()}
            showEditor=true
        }
        catch {message=error.localizedDescription}
    }
    func closeEditor() async {
        guard !busy,!syncBusy else{return};busy=true;defer{busy=false}
        do {
            if active != nil || activeXeno != nil {
                do {try await syncInternal(showStatus:true)}
                catch where error.localizedDescription=="selection_changed" {
                    // The web editor closed/switched independently. Never write its result to the old archive.
                    message="أُغلق الربط السابق؛ بقيت نسخة التخزين الأصلية محفوظة."
                }
            }
            if activeXeno != nil {try await runtime.xenoClose();try persistXeno(nil)}
            else {try await runtime.close();try persist(nil)}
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
    func inspectForEncryption(_ selected:[SmartSaveArchive]) async throws -> UnifiedEncryptionDraft {
        guard !busy else{throw UnifiedFailure(message:"هناك عملية جارية. انتظر انتهاءها.")}
        guard !selected.isEmpty else{throw UnifiedFailure(message:"اختر تخزينة واحدة على الأقل.")}
        busy=true;defer{busy=false}
        _ = try getManager()
        var warning:String?
        if let bindingArchive=activeXeno?.archive ?? active?.archive,selected.contains(where:{$0.id==bindingArchive}) {
            do {try await syncInternal(showStatus:true)}
            catch where error.localizedDescription=="selection_changed" {
                // The editor may have been closed using its own Close file action.
                // Never associate another save with the old archive. Explicitly
                // review the last successfully committed revision before queueing.
                if activeXeno != nil {try persistXeno(nil)} else {try persist(nil)}
                warning="انغلق المحرر أو تغيّر الملف المفتوح. سيتم تجهيز آخر نسخة مؤكدة الحفظ في تخزيناتي فقط. راجع عدد الملفات المعدلة قبل المتابعة."
            }
        }
        let manager=try getManager()
        var count=0, owners=Set<String>()
        let current=try await manager.archives()
        let ids=Set(selected.map(\.id))
        let latest=current.filter{ids.contains($0.id)}
        guard latest.count==ids.count else{throw UnifiedFailure(message:"تعذر العثور على إحدى التخزينات المحددة.")}
        for archive in latest {
            do {
                let info=try await manager.encryptionInfo(archive.id)
                count += info.slotCount;owners.formUnion(info.owners)
            } catch {
                throw UnifiedFailure(message:archive.name+" — "+error.localizedDescription+". تحتاج ملف ZIP الكامل المفكوك؛ لا يكفي ملف SARC وحده.")
            }
        }
        return UnifiedEncryptionDraft(archives:latest,owners:owners.sorted(),slotCount:count,warning:warning)
    }
    func removeFromLibrary(_ archive:SmartSaveArchive) async {
        guard !busy else{return};busy=true;defer{busy=false}
        do {
            if activeXeno?.archive==archive.id || active?.archive==archive.id {
                do {
                    try await syncInternal(showStatus:true)
                    if activeXeno != nil {try await runtime.xenoClose();try persistXeno(nil)}
                    else {try await runtime.close();try persist(nil)}
                }
                catch where error.localizedDescription=="selection_changed" {
                    // Do not close a different independently opened save.
                }
                showEditor=false
            }
            try await getManager().moveToTrash(archive.id)
            message="نُقلت إلى سلة المحذوفات. لم تُحذف الملفات الأصلية أو النسخ الاحتياطية."
            await reload()
        } catch {message=error.localizedDescription;importNotice=message}
    }
    func restoreDeleted(_ archive:SmartSaveArchive) async {
        guard !busy else{return};busy=true;defer{busy=false}
        do {try await getManager().restoreFromTrash(archive.id);message="أُعيدت التخزينة إلى تخزيناتي.";await reload()}
        catch {message=error.localizedDescription;importNotice=message}
    }
    func eraseDeleted(_ archive:SmartSaveArchive) async {
        guard !busy else{return};busy=true;defer{busy=false}
        do {
            try await getManager().permanentlyDeleteTrashed(archive.id)
            sources.removeValue(forKey:archive.id.uuidString)
            message="حُذفت النسخة المحلية فقط. المصدر في الملفات والسوني لم يتغير."
            await reload()
        } catch {message=error.localizedDescription;importNotice=message}
    }
    func package(_ archive: SmartSaveArchive, encrypt: Bool) async -> URL? {
        guard !busy else{return nil};busy=true;defer{busy=false}
        do {
            _ = try getManager()
            if activeXeno?.archive==archive.id || active?.archive==archive.id {try await syncInternal(showStatus:true)}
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
            try await closeEditor()
            guard let xenoFixture=Bundle.main.resourceURL?.appendingPathComponent("XenoFixture.zip"),
                  FileManager.default.fileExists(atPath:xenoFixture.path) else {throw UnifiedFailure(message:"Xeno fixture missing")}
            await importURLs([xenoFixture]);importNotice=nil
            guard let xenoArchive=archives.first(where:{$0.name=="XenoFixture.zip"}),xenoArchive.fileCount==2,
                  let xenoSlot=xenoArchive.slots.first(where:{$0.name=="SARC0007"}) else {throw UnifiedFailure(message:"Xeno archive import failed")}
            await editWithMazen(xenoSlot)
            guard showEditor else {throw UnifiedFailure(message:"MAZEN editor open failed: "+message)}
            let (xenoStateData,_)=try await runtime.xenoRequest("/api/state")
            guard let xenoState=try JSONSerialization.jsonObject(with:xenoStateData) as? [String:Any],
                  let xenoLib=xenoState["libedit"] as? [String:Any],
                  let xenoRows=xenoLib["items"] as? [[String:Any]],
                  let xenoCash=xenoRows.first(where:{$0["kind"] as? String=="cash"}),
                  let xenoInv=xenoCash["inv"],let xenoIdx=xenoCash["idx"],let xenoValue=xenoCash["value"] as? Int else {
                throw UnifiedFailure(message:"MAZEN editor state missing")
            }
            var xenoChange:[String:Any] = ["inv":xenoInv,"idx":xenoIdx,"value":xenoValue,"newValue":xenoValue+1]
            if let src=xenoCash["src"] {xenoChange["src"]=src}
            let xenoPatch=try JSONSerialization.data(withJSONObject:["slot":"LIBRARY","libMode":"overwrite","changes":[xenoChange]])
            _ = try await runtime.xenoRequest("/api/patch",body:xenoPatch)
            var xenoDone=false
            for _ in 0..<240 {
                try await Task.sleep(for:.milliseconds(250))
                let (data,_)=try await runtime.xenoRequest("/api/state")
                if let object=try JSONSerialization.jsonObject(with:data) as? [String:Any],
                   let job=object["job"] as? [String:Any],let status=job["status"] as? String,status != "running" {
                    guard status=="done" else {throw UnifiedFailure(message:"MAZEN editor patch failed")}
                    xenoDone=true;break
                }
            }
            guard xenoDone else {throw UnifiedFailure(message:"MAZEN editor patch timed out")}
            await closeEditor()
            let xenoEdited=try await getManager().validateArchive(xenoArchive.id)
            let xenoResultSHA=xenoEdited.slots.first(where:{$0.relativePath==xenoSlot.relativePath})?.sha256
            guard xenoEdited.fileCount==2,xenoEdited.changedPaths==[xenoSlot.relativePath],
                  xenoResultSHA != xenoSlot.sha256 else {
                throw UnifiedFailure(message:"MAZEN archive check failed: files=\(xenoEdited.fileCount), changed=\(xenoEdited.changedPaths), expected=\(xenoSlot.relativePath), result=\(xenoResultSHA ?? "missing"), source=\(xenoSlot.sha256)")
            }
            try Data("PASS: both editors, isolated SARC0007 patch, matching archive revision and unchanged companion".utf8).write(to:marker,options:.atomic)
        } catch {
            try? Data(("FAIL: "+error.localizedDescription).utf8).write(to:marker,options:.atomic)
        }
    }
    func simulatorHandoffSmoke(model:Model) async {
        guard ProcessInfo.processInfo.arguments.contains("--mazen-handoff-smoke"),
              let fixture=Bundle.main.resourceURL?.appendingPathComponent("EncryptFixture.zip") else{return}
        let marker=root.appendingPathComponent("handoff-smoke.txt")
        do {
            await importURLs([fixture])
            guard let archive=archives.first(where:{$0.name=="EncryptFixture.zip"}),
                  archive.fileCount==33,archive.slots.filter({$0.supported && $0.name.hasPrefix("SARC")}).count==3 else {
                throw UnifiedFailure(message:"33-entry ZIP import failed")
            }
            let report=try await inspectDoctor(archive)
            guard report.canQueueEncryption,report.saveRootCount==6 else {throw UnifiedFailure(message:"Doctor failed complete metadata check")}
            let draft=try await inspectForEncryption([archive])
            guard draft.owners.count==1,draft.slotCount==6 else{throw UnifiedFailure(message:"Encryption review count wrong")}
            guard let zip=await package(archive,encrypt:true) else{throw UnifiedFailure(message:"Validated export failed")}
            defer {try? FileManager.default.removeItem(at:zip.deletingLastPathComponent())}
            let count:Int=try await withCheckedThrowingContinuation { continuation in
                model.importFiles([zip],operation:.encrypt,target:draft.owners[0],smartArchiveIDs:[zip:archive.id],smartCompletion:{result in
                    continuation.resume(with:result)
                })
            }
            guard count==6,model.items.filter({$0.operation == .encrypt && $0.smartArchiveID==archive.id && $0.job==nil}).count==6 else{
                throw UnifiedFailure(message:"Actual native queue did not receive 6 local roots")
            }
            await removeFromLibrary(archive)
            guard trash.contains(where:{$0.id==archive.id}),!archives.contains(where:{$0.id==archive.id}) else{throw UnifiedFailure(message:"Trash move failed")}
            await restoreDeleted(archive)
            guard let restored=archives.first(where:{$0.id==archive.id}),restored.slots.map(\.sha256)==archive.slots.map(\.sha256),!trash.contains(where:{$0.id==archive.id}) else{throw UnifiedFailure(message:"Restore identity or bytes changed")}
            try Data("PASS: 33-file ZIP, Doctor, 6 native local encryption jobs, trash and restore; no server calls".utf8).write(to:marker,options:.atomic)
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

struct UnifiedEncryptionDraft:Identifiable {
    let id=UUID()
    let archives:[SmartSaveArchive]
    let owners:[String]
    let slotCount:Int
    let warning:String?
}
@MainActor private struct UnifiedEncryptionSheet:View {
    @ObservedObject var model:Model
    let draft:UnifiedEncryptionDraft
    let queued:(String)->Void
    @Environment(\.dismiss) private var dismiss
    @Environment(\.locale) private var locale
    @State private var targetChoice:String=""
    @State private var manual=""
    private func l(_ ar:String,_ en:String)->String{locale.language.languageCode?.identifier=="ar" ? ar:en}
    private var target:String {
        if targetChoice=="original" {return draft.owners.count==1 ? draft.owners[0]:""}
        if targetChoice=="manual" {return manual.trimmingCharacters(in:.whitespacesAndNewlines).lowercased()}
        return model.psnAccounts.accounts.first{ $0.id.uuidString==targetChoice }?.accountID ?? ""
    }
    var body:some View {
        NavigationStack {
            Form {
                Section(l("مراجعة التشفير","Encryption review")) {
                    Label(l("عدد ملفات التشفير: \(draft.slotCount)","Encryption jobs: \(draft.slotCount)"),systemImage:"tray.full")
                    ForEach(draft.archives) {archive in
                        VStack(alignment:.leading){
                            Text(archive.name)
                            Text(l("r\(archive.revision) • \(archive.changedPaths.count) ملف معدل","r\(archive.revision) • \(archive.changedPaths.count) changed")).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    if let warning=draft.warning {Text(warning).foregroundStyle(.orange)}
                    if draft.owners.count>1 {Text(l("تنبيه: الملفات لأكثر من حساب. حدد الحساب الصحيح؛ لا يتم اختيار حساب تلقائيًا.","Multiple original owners. Choose the correct account explicitly.")).foregroundStyle(.orange)}
                }
                Section(l("الحساب المستهدف","Target account")) {
                    Picker(l("حساب PSN","PSN account"),selection:$targetChoice) {
                        if draft.owners.count==1 {Text(l("نفس الحساب الأصلي","Keep original account")).tag("original")}
                        ForEach(model.psnAccounts.accounts){a in Text(a.name).tag(a.id.uuidString)}
                        Text(l("إدخال Account ID يدويًا","Enter Account ID manually")).tag("manual")
                    }.accessibilityIdentifier("smart-encryption-account")
                    if targetChoice=="manual" {
                        PrivacyTextField("16-character Account ID",text:$manual).textInputAutocapitalization(.never).autocorrectionDisabled()
                    }
                    if !model.backendReady {Text(l("يمكن تجهيز الطابور الآن، لكن يلزم تسجيل الدخول إلى GarlicSaves قبل بدء التشفير.","You can queue now; authorize GarlicSaves before starting encryption.")).foregroundStyle(.orange)}
                    Text(l("تجهيز الملف لا يرسل شيئًا للسيرفر. بعده تفتح صفحة التشفير وتضغط بدء الطابور.","Queuing does not transmit anything. Start the encryption queue on the next screen.")).font(.caption)
                }
            }.navigationTitle(l("إعادة التشفير","Encrypt with GarlicSaves"))
            .toolbar {
                ToolbarItem(placement:.cancellationAction){Button(l("إلغاء","Cancel")){dismiss()}}
                ToolbarItem(placement:.confirmationAction){
                    Button(l("تجهيز الطابور","Queue encryption")){queued(target)}
                        .accessibilityIdentifier("smart-encryption-confirm")
                        .disabled(!AccountID.valid(target)||model.busy)
                }
            }
            .onAppear {
                if draft.owners.count==1 {targetChoice="original"}
                else {targetChoice="manual"}
            }
        }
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
    let onEncryptionQueued:()->Void
    @StateObject private var library=UnifiedLibraryModel()
    @State private var encryptionDraft:UnifiedEncryptionDraft?
    @State private var pendingEditorEncryption:SmartSaveArchive?
    @State private var deleting:[SmartSaveArchive]=[]
    @State private var erasing:SmartSaveArchive?
    @State private var showTrash=false
    @State private var showQuickTransfer=false
    @State private var quickSelection:Set<UUID>=[]
    @State private var pendingQuickArchives:[SmartSaveArchive]=[]
    @State private var doctorArchive:SmartSaveArchive?
    @State private var doctorReport:SmartSaveDoctorReport?
    @State private var doctorRunning=false
    @State private var doctorError:String?
    @State private var pendingEditorSlot:SmartSaveSlot?
    @State private var picker:UnifiedImportMode?
    private struct PendingImport {let urls:[URL];let scoped:[URL]}
    @State private var pendingImport:PendingImport?
    @State private var share: UnifiedExport?
    @State private var chosen: Set<UUID> = []
    @Environment(\.locale) private var locale
    private func l(_ ar:String,_ en:String)->String {locale.language.languageCode?.identifier=="ar" ? ar : en}
    private func openDoctor(_ archive:SmartSaveArchive) {
        doctorArchive=archive;doctorReport=nil;doctorError=nil;doctorRunning=true
        Task {
            defer {doctorRunning=false}
            do {doctorReport=try await library.inspectDoctor(archive)}
            catch {doctorError=error.localizedDescription}
        }
    }
    private func reviewEncryption(_ archives:[SmartSaveArchive]) {
        Task {
            do {encryptionDraft=try await library.inspectForEncryption(archives)}
            catch {library.message=error.localizedDescription;library.importNotice=library.message}
        }
    }
    private func submitEncryption(_ draft:UnifiedEncryptionDraft,target:String) {
        encryptionDraft=nil
        Task {
            var urls=[URL](),origins=[URL:UUID](),ids=[URL:UUID]()
            for archive in draft.archives {
                guard let file=await library.package(archive,encrypt:true) else{
                    library.importNotice=library.message
                    for url in urls {try? FileManager.default.removeItem(at:url.deletingLastPathComponent())}
                    return
                }
                urls.append(file);ids[file]=archive.id
                if let source=library.sourceID(archive){origins[file]=source}
            }
            model.importFiles(urls,operation:.encrypt,target:target,smartSourceIDs:origins,smartArchiveIDs:ids,smartCompletion:{result in
                // Queue owns validated copies after import, so the handoff temp ZIPs can go.
                for url in urls {try? FileManager.default.removeItem(at:url.deletingLastPathComponent())}
                switch result {
                case .success(let count):
                    library.message="تم تجهيز \(count) ملف جديد للتشفير. افتح الطابور وابدأ التشفير."
                    chosen.removeAll()
                    onEncryptionQueued()
                case .failure(let error):
                    library.message="تعذّر تجهيز طابور التشفير: "+error.localizedDescription
                    library.importNotice=library.message
                }
            })
        }
    }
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
        ScrollViewReader { scroll in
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
                Button {
                    quickSelection=chosen
                    if quickSelection.isEmpty,library.archives.count==1 {quickSelection=Set(library.archives.map(\.id))}
                    showQuickTransfer=true
                } label:{Label(l("النقل السريع","Quick Transfer"),systemImage:"arrow.triangle.2.circlepath")}
                    .disabled(library.archives.isEmpty || model.busy)
                    .accessibilityIdentifier("smart-quick-transfer")
                if !chosen.isEmpty {
                    Button {reviewEncryption(library.archives.filter{chosen.contains($0.id)})} label:{
                        Label(l("تشفير المحدد (\(chosen.count))","Encrypt selected (\(chosen.count))"),systemImage:"lock.shield")
                    }.disabled(model.busy)
                    Button(role:.destructive) {
                        deleting=library.archives.filter{chosen.contains($0.id)}
                    } label:{Label(l("حذف المحدد","Remove selected"),systemImage:"trash")}
                }
                Button {showTrash=true} label:{Label(l("سلة المحذوفات (\(library.trash.count))","Trash (\(library.trash.count))"),systemImage:"trash")}
                    .accessibilityIdentifier("smart-trash")
                if library.busy {ProgressView(l("جاري العمل…","Working…"))}
                if let notice=library.importNotice {
                    VStack(alignment:.leading,spacing:8) {
                        Text(notice).font(.callout).textSelection(.enabled)
                            .accessibilityIdentifier("smart-import-result")
                        HStack {
                            if notice.hasPrefix("تم استيراد"),let id=library.lastImportedArchiveID {
                                Button(l("عرض التخزينات","Show saves")) {
                                    let target=library.archives.first(where:{$0.id==id})?.slots.first(where:{$0.supported && $0.name.hasPrefix("SARC")})?.id
                                    library.importNotice=nil;library.lastImportedArchiveID=nil
                                    if library.message==notice {library.message=""}
                                    Task { @MainActor in
                                        await Task.yield()
                                        withAnimation {
                                            if let target {scroll.scrollTo(target,anchor:.top)}
                                            else {scroll.scrollTo(id,anchor:.top)}
                                        }
                                    }
                                }.buttonStyle(.borderedProminent)
                                .accessibilityIdentifier("smart-show-imported")
                            }
                            Button(l("تم","Done")) {
                                library.importNotice=nil;library.lastImportedArchiveID=nil
                                if library.message==notice {library.message=""}
                            }
                                .buttonStyle(.bordered)
                                .accessibilityIdentifier("smart-dismiss-result")
                        }
                    }
                } else if !library.message.isEmpty {
                    Text(library.message).font(.caption).foregroundStyle(.secondary).textSelection(.enabled)
                }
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
                        Button {pendingEditorSlot=slot} label:{
                            VStack(alignment:.leading,spacing:5) {
                                Label(slot.name,systemImage:slot.changed ? "checkmark.seal.fill" : "doc.text")
                                    .font(.headline)
                                Text(slot.relativePath).font(.caption).foregroundStyle(.secondary)
                                Text(ByteCountFormatter.string(fromByteCount:Int64(slot.byteSize),countStyle:.file)+" • "+slot.modifiedAt.formatted(date:.abbreviated,time:.shortened)).font(.caption2)
                            }
                        }.disabled(!slot.supported || !slot.name.hasPrefix("SARC"))
                          .accessibilityIdentifier("unified-slot-"+slot.name)
                          .id(slot.id)
                    }
                    if !archive.changedPaths.isEmpty {
                        DisclosureGroup(l("الملفات المعدلة","Changed files")) {
                            ForEach(archive.changedPaths,id:\.self) {Text($0).font(.caption)}
                        }
                    }
                    Button {openDoctor(archive)} label:{
                        Label(l("فحص التخزينة الذكي","Smart Save Doctor"),systemImage:"stethoscope")
                    }.accessibilityIdentifier("smart-doctor-"+archive.name)
                    Button {Task{await library.history(archive)}} label:{Label(l("النسخ الاحتياطية","Backups"),systemImage:"clock.arrow.circlepath")}
                    Button {Task{if let file=await library.package(archive,encrypt:false){share=UnifiedExport(url:file)}}} label:{Label(l("تصدير ZIP","Export ZIP"),systemImage:"square.and.arrow.up")}
                    Button {reviewEncryption([archive])} label:{
                        Label(l("إرسال إلى تشفير GarlicSaves","Send to GarlicSaves encryption"),systemImage:"lock.shield")
                    }.disabled(model.busy).accessibilityIdentifier("smart-queue-"+archive.name)
                    Button(role:.destructive){deleting=[archive]} label:{
                        Label(l("حذف من تخزيناتي","Remove from My saves"),systemImage:"trash")
                    }.accessibilityIdentifier("smart-remove-"+archive.name)
                } header:{
                    Button {
                        if chosen.contains(archive.id) {chosen.remove(archive.id)} else {chosen.insert(archive.id)}
                    } label:{Label(archive.name,systemImage:chosen.contains(archive.id) ? "checkmark.circle.fill" : "circle")}
                }.id(archive.id)
            }
        }
        .disabled(library.busy)
        }
        .navigationTitle(l("تخزيناتي","My saves"))
        .confirmationDialog(l("اختر المحرر لهذه التخزينة","Choose an editor for this save"),isPresented:Binding(get:{pendingEditorSlot != nil},set:{if !$0 {pendingEditorSlot=nil}}),titleVisibility:.visible,presenting:pendingEditorSlot) { slot in
            Button("Save Garage") {pendingEditorSlot=nil;Task{await library.edit(slot)}}
            Button(l("محرر MAZEN","MAZEN editor")) {pendingEditorSlot=nil;Task{await library.editWithMazen(slot)}}
            Button(l("إلغاء","Cancel"),role:.cancel) {pendingEditorSlot=nil}
        } message:{slot in Text(slot.name+" • "+slot.relativePath)}
        .sheet(item:$picker,onDismiss:importAfterDismissal) { mode in
            if mode == .local {
                LocalSaveZIPPicker(operation:.encrypt,onPick:{urls in finishPick(urls)},onCancel:{picker=nil})
            } else {
                UnifiedDocumentPicker(folder:mode == .folder,selected:{urls in finishPick(urls)},canceled:{picker=nil})
            }
        }
        .task {
            await library.reload()
            #if targetEnvironment(simulator)
            if ProcessInfo.processInfo.arguments.contains("--mazen-import-ui-test") {
                let folder=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0].appendingPathComponent("Imports",isDirectory:true)
                try? FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
                for filename in ["ImportFixture.zip","ProviderFixture.zip","EncryptFixture.zip"] {
                    if let fixture=Bundle.main.resourceURL?.appendingPathComponent(filename),FileManager.default.fileExists(atPath:fixture.path) {
                        let target=folder.appendingPathComponent(filename)
                        if !FileManager.default.fileExists(atPath:target.path) {try? FileManager.default.copyItem(at:fixture,to:target)}
                    }
                }
            } else if ProcessInfo.processInfo.arguments.contains("--mazen-handoff-smoke") {
                await library.simulatorHandoffSmoke(model:model)
            } else {await library.simulatorSmoke()}
            #endif
        }
        .refreshable {await library.reload()}
        .sheet(isPresented:$showQuickTransfer,onDismiss:{
            let selected=pendingQuickArchives
            pendingQuickArchives=[]
            if !selected.isEmpty {reviewEncryption(selected)}
        }) {
            NavigationStack {
                Form {
                    Section(l("1. اختر التخزينات","1. Choose saves")) {
                        ForEach(library.archives) {archive in
                            Button {
                                if quickSelection.contains(archive.id) {quickSelection.remove(archive.id)}
                                else {quickSelection.insert(archive.id)}
                            } label:{
                                Label(archive.name,systemImage:quickSelection.contains(archive.id) ? "checkmark.circle.fill" : "circle")
                            }.accessibilityIdentifier("quick-select-"+archive.name)
                        }
                    }
                    Section(l("2. الفحص والتجهيز","2. Validate and prepare")) {
                        Text(l("يُحفظ آخر تعديل ويُفحص الملف الكامل قبل تجهيز طابور التشفير.","Your latest saved changes and complete archive are validated before queuing."))
                    }
                    Section(l("3. التشفير ثم PS5","3. Encrypt and upload")) {
                        Text(l("ابدأ التشفير من الطابور الأصلي. بعد اكتماله اختر رفع إلى PS5 وراجع الجهاز والحساب قبل النقل.","Start the existing encryption queue. When it completes, choose Upload to PS5 and review the console and account."))
                        Text(l("لا تُرسل هذه الشاشة أي ملفات ولا تبدأ رفعًا تلقائيًا.","This screen does not submit or upload files automatically.")).font(.caption).foregroundStyle(.secondary)
                    }
                }
                .navigationTitle(l("النقل السريع","Quick Transfer"))
                .toolbar {
                    ToolbarItem(placement:.cancellationAction){Button(l("إلغاء","Cancel")){showQuickTransfer=false}}
                    ToolbarItem(placement:.confirmationAction){
                        Button(l("فحص ومتابعة","Validate & continue")){
                            pendingQuickArchives=library.archives.filter{quickSelection.contains($0.id)}
                            showQuickTransfer=false
                        }.disabled(quickSelection.isEmpty || model.busy)
                        .accessibilityIdentifier("quick-validate")
                    }
                }
            }
        }
        .sheet(item:$doctorArchive) {archive in
            NavigationStack {
                List {
                    Section(archive.name) {
                        if doctorRunning {ProgressView(l("جاري الفحص…","Checking…"))}
                        if let err=doctorError {Text(err).foregroundStyle(.orange)}
                        if let report=doctorReport {
                            Label(report.canQueueEncryption ? l("جاهز للتشفير","Ready to queue encryption") : l("تحتاج مراجعة","Needs review"),
                                  systemImage:report.canQueueEncryption ? "checkmark.shield" : "exclamationmark.triangle")
                            Text(l("الملفات: \(report.fileCount) • تخزينات SARC: \(report.supportedSARCCount) • جذور: \(report.saveRootCount)",
                                   "Files: \(report.fileCount) • SARCs: \(report.supportedSARCCount) • roots: \(report.saveRootCount)"))
                            ForEach(report.checks,id:\.id) {check in
                                VStack(alignment:.leading,spacing:5) {
                                    Label(check.title,systemImage:check.status == .passed ? "checkmark.circle" : (check.status == .blocked ? "xmark.octagon" : "exclamationmark.circle"))
                                    Text(check.detail).font(.caption)
                                    if let action=check.action {Text(action).font(.caption).foregroundStyle(.secondary)}
                                }
                            }
                        }
                    }
                    Section {Text(l("الفحص محلي فقط؛ لا يثبت نجاح GarlicSaves أو ظهور التعديلات داخل اللعبة.","Local checks cannot prove GarlicSaves processing or in-game behavior.")).font(.caption)}
                }.navigationTitle(l("فحص التخزينات","Save Doctor"))
                .toolbar {ToolbarItem(placement:.cancellationAction){Button(l("إغلاق","Close")){doctorArchive=nil}}}
            }
        }
        .sheet(item:$share) {item in UnifiedShare(url:item.url)}
        .sheet(item:$encryptionDraft) {draft in
            UnifiedEncryptionSheet(model:model,draft:draft,queued:{target in submitEncryption(draft,target:target)})
        }
        .confirmationDialog(l("حذف التخزينة من تخزيناتي؟","Move this archive to Trash?"),isPresented:Binding(get:{!deleting.isEmpty},set:{if !$0 {deleting=[]}}),titleVisibility:.visible,presenting:deleting.isEmpty ? nil : deleting) { selected in
            Button(l("نقل إلى سلة المحذوفات","Move to Trash"),role:.destructive) {
                chosen.subtract(selected.map(\.id))
                deleting=[]
                Task{for archive in selected {await library.removeFromLibrary(archive)}}
            }.accessibilityIdentifier("smart-confirm-trash")
            Button(l("إلغاء","Cancel"),role:.cancel){deleting=[]}
        } message:{_ in Text(l("يمكن استرجاعها لاحقًا. الملف الأصلي في الملفات وبيانات PS5 لا تتغير.","Recover it later; original Files and PS5 data remain unchanged."))}
        .sheet(isPresented:$showTrash) {
            NavigationStack {
                List {
                    if library.trash.isEmpty {Text(l("لا توجد تخزينات محذوفة.","Trash is empty."))}
                    ForEach(library.trash) {archive in
                        VStack(alignment:.leading,spacing:8) {
                            Text(archive.name)
                            HStack {
                                Button(l("استرجاع","Restore")){Task{await library.restoreDeleted(archive)}}.buttonStyle(.bordered)
                                    .accessibilityIdentifier("smart-restore-"+archive.name)
                                Button(l("حذف نهائي","Delete permanently"),role:.destructive){erasing=archive}.buttonStyle(.bordered)
                            }
                        }
                    }
                }.navigationTitle(l("سلة المحذوفات","Trash"))
                .toolbar {ToolbarItem(placement:.cancellationAction){Button(l("إغلاق","Close")){showTrash=false}}}
                .confirmationDialog(l("حذف هذه النسخة المحلية نهائيًا؟","Permanently delete this local copy?"),isPresented:Binding(get:{erasing != nil},set:{if !$0 {erasing=nil}}),titleVisibility:.visible,presenting:erasing) { archive in
                    Button(l("حذف نهائي مع النسخ الاحتياطية المحلية","Delete local copy and its backups"),role:.destructive) {
                        Task{await library.eraseDeleted(archive)};erasing=nil
                    }
                    Button(l("إلغاء","Cancel"),role:.cancel){erasing=nil}
                } message:{_ in Text(l("لا يمكن استرجاع نسخ هذا الاستيراد بعد الحذف النهائي. لا يُحذف الملف الخارجي أو أي تخزينة في PS5.","This removes only managed local copies and backups; external Files and PS5 remain untouched."))}
            }
        }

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
        .fullScreenCover(isPresented:$library.showEditor,onDismiss:{
            if let archive=pendingEditorEncryption {
                pendingEditorEncryption=nil
                reviewEncryption([archive])
            }
        }) {
            VStack(spacing:0) {
                HStack {
                    Button {library.showEditor=false} label:{Image(systemName:"chevron.backward").padding(8)}.accessibilityLabel(l("الرجوع دون الإغلاق","Back without closing"))
                    Spacer()
                    Text(library.activeEditorTitle).font(.headline)
                    Spacer()
                    Button {Task{await library.closeEditor()}} label:{Image(systemName:"xmark.circle").padding(8)}.accessibilityLabel(l("إغلاق التخزينة","Close save"))
                }.padding(.horizontal,8)
                if let url=library.editorURL {
                    EmbeddedGarageWeb(url:url,onExport:{id in Task{await library.exportLocal(selection:id)}},onError:{library.message=$0})
                }
                if !library.message.isEmpty {Text(library.message).font(.caption2).lineLimit(3).padding(5)}
                if library.hasActive {
                    HStack {
                        Button {Task{await library.sync()}} label:{Label(l("حفظ في تخزيناتي","Sync to my saves"),systemImage:"checkmark.shield")}
                            .buttonStyle(.borderedProminent)
                        if let archive=library.activeArchive {
                            Button {
                                pendingEditorEncryption=archive
                                library.showEditor=false
                            } label:{Label(l("إلى التشفير","Encrypt"),systemImage:"lock.shield")}.buttonStyle(.bordered)
                        }
                    }.padding(6)
                    Text(l("اضغط Save edits داخل المحرر أولًا، ثم اختر إلى التشفير.","Use Save edits inside the editor first, then Encrypt.")).font(.caption2).foregroundStyle(.secondary)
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
