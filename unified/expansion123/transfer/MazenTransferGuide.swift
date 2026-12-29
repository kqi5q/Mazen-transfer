import SwiftUI
import UIKit
import LocalAuthentication
import Network

enum MazenActionProtection {
    @MainActor static var available:Bool {var error:NSError?;return LAContext().canEvaluatePolicy(.deviceOwnerAuthentication,error:&error)}
    @MainActor static func evaluate() async -> Bool {
        let context=LAContext()
        var error:NSError?
        guard context.canEvaluatePolicy(.deviceOwnerAuthentication,error:&error) else{return false}
        do {
            return try await context.evaluatePolicy(.deviceOwnerAuthentication,localizedReason:"MAZEN-ST: confirm this sensitive operation / تأكيد العملية الحساسة")
        } catch {return false}
    }
}

@MainActor struct MazenTransferGuide: View {
    @ObservedObject var model:Model
    let onDownload:()->Void
    let onUpload:()->Void
    @Environment(\.dismiss) private var dismiss
    @State private var network:String="pending"
    @State private var report:String?
    @State private var upload=false
    @State private var pathMonitor:NWPathMonitor?
    private var arabic:Bool {model.uiLocale.language.languageCode?.identifier=="ar"}
    private func l(_ ar:String,_ en:String)->String {arabic ? ar : en}
    private var localOK:Bool {network=="wifi" || network=="ethernet"}
    private var active:Bool {model.downloading || model.uploading}
    private var ready:Bool {localOK && model.selectedIsPaired && model.canDownload && (model.useLocalWorker || model.transferAccountConfirmed)}
    private func row(_ title:String,_ description:String,_ ok:Bool,_ warning:Bool=false)->some View {
        HStack(alignment:.top,spacing:11){
            Image(systemName:ok ? "checkmark.circle.fill" : warning ? "exclamationmark.triangle.fill" : "circle.dotted").foregroundStyle(ok ? Color.green : warning ? Color.orange : Color.secondary).font(.title3)
            VStack(alignment:.leading,spacing:4){Text(title).font(.headline);Text(description).font(.subheadline).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)}
            Spacer(minLength:0)
        }.padding(.vertical,5)
    }
    private var routeCard:some View {
        VStack(spacing:14) {
            HStack(spacing:20){
                VStack{
                    Image(systemName:"iphone").font(.system(size:48,weight:.light))
                    Text("MAZEN-ST").font(.caption.bold())
                }.frame(maxWidth:.infinity)
                VStack(spacing:4){
                    Image(systemName:active ? "arrow.left.arrow.right.circle.fill" : "wifi").font(.system(size:28)).foregroundStyle(localOK ? Color.green : Color.orange)
                    Text(l("الشبكة المحلية","Local network")).font(.caption2)
                    if active {ProgressView().controlSize(.small)}
                }
                VStack{
                    ZStack {
                        RoundedRectangle(cornerRadius:9).fill(.white).frame(width:41,height:64).overlay{RoundedRectangle(cornerRadius:5).fill(.black).frame(width:20,height:60)}
                        RoundedRectangle(cornerRadius:2).fill(.cyan).frame(width:4,height:48).offset(x:-12)
                        Image(systemName:"gamecontroller.fill").font(.system(size:23)).foregroundStyle(.white).padding(6).background(.black,in:RoundedRectangle(cornerRadius:8)).offset(x:15,y:24)
                    }
                    Text("PS5").font(.caption.bold())
                }.frame(maxWidth:.infinity)
            }.padding(.vertical,18).accessibilityHidden(true)
            Text(active ? l("جلسة نقل نشطة","Transfer active") : l("اتصل بجهازك أولاً","Connect your console first")).font(.title3.bold())
            if active {
                Text(model.supportSafeTransferStage).font(.headline)
                let steps:[(String,String)] = model.downloading ? [
                    ("connecting",l("اتصال","Connect")),("select",l("اختيار","Select")),("receiving",l("استلام","Receive")),("finish",l("مراجعة","Review")),("closing",l("إنهاء","Finish"))
                ] : [("power",l("تأكيد الطاقة","Power")),("upload",l("رفع","Upload"))]
                let current=steps.firstIndex(where:{$0.0==model.transferStage})
                HStack(spacing:5) {
                    ForEach(Array(steps.enumerated()),id:\.offset) { item in
                        VStack(spacing:4) {
                            Capsule().fill(current.map{item.offset <= $0} == true ? Color.accentColor : Color.secondary.opacity(0.2)).frame(height:6)
                            Text(item.element.1).font(.caption2).lineLimit(1).minimumScaleFactor(0.7)
                        }.frame(maxWidth:.infinity)
                    }
                }.accessibilityLabel(l("مرحلة النقل الحالية","Current transfer stage")+": "+model.supportSafeTransferStage)
                Text(l("المراحل حسب حالة الاتصال الفعلية، وليست نسبة البايتات.","Steps reflect the real connection state, not a byte percentage.")).font(.caption2).foregroundStyle(.secondary)
            }
            if model.transferOutcome != nil && !active {
                Text(model.transferOutcome=="uploadEnded" ? l("انتهت جلسة الرفع. تحقق من ظهور التخزينة داخل PS5.","Upload session ended. Verify the save on PS5.") : model.transferOutcome=="downloadEnded" ? l("انتهت جلسة التنزيل. الملفات المكتملة محفوظة.","Download session ended; completed files retained.") : l("توقفت الجلسة؛ تحقق من PS5 قبل إعادة المحاولة.","Transfer stopped; check PS5 before retrying.")).font(.subheadline)
            }
            Text(model.safeTransferProgress).font(.caption).foregroundStyle(.secondary).lineLimit(4)
        }.padding().frame(maxWidth:.infinity).background(.thinMaterial,in:RoundedRectangle(cornerRadius:22))
    }
    var body:some View {
        NavigationStack {
            ScrollView {
                VStack(alignment:.leading,spacing:14){
                    routeCard
                    Picker(l("العملية","Operation"),selection:$upload){
                        Text(l("تنزيل PS5","Download")).tag(false)
                        Text(l("رفع إلى PS5","Upload")).tag(true)
                    }.pickerStyle(.segmented)
                    Text(l("فحص الجاهزية","Readiness checks")).font(.title2.bold())
                    row(l("الشبكة","Network"),localOK ? l("مسار Wi-Fi أو Ethernet متاح؛ لا يعني نجاح اتصال PS5.","Wi-Fi or Ethernet path available; PS5 link is not yet proven.") : l("لا يوجد مسار محلي مؤكد.","No confirmed local network path."),localOK,network != "pending")
                    row(l("اكتشاف PS5","Console discovery"),model.selectedConsole != nil ? l("جهاز PS5 محدد من الاكتشاف.","PS5 selected from discovery.") : l("ابحث عن الجهاز وحدده.","Locate and select your console."),model.selectedConsole != nil)
                    row(l("الاقتران","Pairing"),model.selectedIsPaired ? l("موافقة الاقتران المحلية موجودة؛ جلسة النقل تختبرها.","Local approval exists; the transfer handshake verifies it.") : model.pairingRetained ? l("الاقتران السابق محفوظ؛ اكتشف جهازك.","Previous pairing retained; locate console.") : l("اربط PS5 من الشاشة الرئيسية.","Pair from Home."),model.selectedIsPaired)
                    row(l("الحساب","Account"),model.useLocalWorker ? l("عامل محلي محدد؛ لا توجد مصادقة GarlicSaves.","Local worker selected; no GarlicSaves authentication.") : model.transferAccountConfirmed ? l("تم التحقق من حالة الحساب عبر الخادم.","Account status returned by server.") : l("الحساب غير مؤكد حتى الآن. تحقق من الاتصال وسجّل الدخول عند الحاجة.","Account status not confirmed. Check server access and sign in if needed."),model.useLocalWorker ? model.backendReady : model.transferAccountConfirmed)
                    if model.transferMembershipExpired {
                        Text(l("الخادم يظهر انتهاء أولوية الاشتراك، وليس بالضرورة انتهاء تفويض الحساب. تحقق من لوحة GarlicSaves.","Server reports expired priority membership, not necessarily invalid account authorization. Check your GarlicSaves dashboard.")).font(.caption).foregroundStyle(.orange)
                    }
                    if upload {
                        row(l("ملفات مشفرة","Encrypted results"),l("النتائج المكتملة والقابلة للقراءة: \(model.readyEncryptedCount). سيتم التحقق الكامل قبل النقل.","Readable completed results: \(model.readyEncryptedCount). Full validation runs before transfer."),model.readyEncryptedCount>0)
                        row(l("معرّف PSN","PSN profile"),l("الرفع يستخدم معرّف الحساب الموجود في نتيجة التشفير؛ تأكد أنه حسابك.","Upload uses the account ID stored with the encrypted result; verify its ownership."),model.hasManualAccount || model.psnAccounts.selected != nil)
                    }
                    HStack {
                        Button{model.discover();Task{await model.refreshAccountStatus(force:true)}} label:{Label(l("إعادة الفحص","Check again"),systemImage:"arrow.clockwise")}.buttonStyle(.bordered).disabled(model.busy || model.searching)
                        Button{if upload {onUpload()} else {onDownload()}} label:{Text(upload ? l("مراجعة الرفع","Review upload") : l("فتح التنزيل","Open download")).frame(maxWidth:.infinity)}.buttonStyle(.borderedProminent).disabled(!ready || (upload && model.readyEncryptedCount==0))
                    }
                    Text(l("قبل بدء النقل","Before transferring")).font(.headline)
                    row(l("1. جهّز PS5","1. Prepare PS5"),l("شغّل الجهاز واتصل بنفس الشبكة. افتح إعدادات النظام > نقل البيانات واتبع تعليمات PS5.","Turn on your console and connect to the same network. Open System Settings > Data Transfer and follow PS5 instructions."),false)
                    row(l("2. راجع العملية","2. Review"),upload ? l("حدد النتائج، راجع الحساب والعنوان، ثم ابدأ الرفع بعد التأكد.","Select the results, verify target account and title, then start upload.") : l("اتصل ثم حدد التخزينات المراد تنزيلها.","Connect, then select the saves to download."),false)
                    row(l("3. تابع الحالة","3. Monitor"),l("اترك التطبيق مفتوحًا إن طلب منك تأكيدًا. لا تعد النقل تلقائيًا إذا توقف الرفع. تحقق من PS5 أولًا.","Keep the app open for prompts. Interrupted uploads never restart automatically; check PS5 first."),false)
                    Divider()
                    Text(l("استمرارية الحساب والاقتران","Account and pairing continuity")).font(.title2.bold())
                    row(l("مساحة التثبيت","Installation storage"),model.continuationStorageSeen ? l("وجدت بيانات تثبيت محلية سابقة.","Previous local installation data detected.") : l("هذه المساحة جديدة أو لا تحتوي سجلات سابقة معروفة.","This storage is new or no earlier records were detected."),model.continuationStorageSeen)
                    row(l("حساب PSN محفوظ","PSN ID saved"),l("تستمر البيانات في مساحة التطبيق نفسها عند التحديث.","Data survives only within the same app container."),model.hasManualAccount || !model.psnAccounts.accounts.isEmpty)
                    if model.hasManualAccount {Button(l("مسح معرّف PSN اليدوي المحفوظ","Forget saved manual PSN ID"),role:.destructive){model.protectAction{model.clearStoredManualAccount()}}.font(.caption).disabled(model.busy)}
                    Text(l("في LiveContainer، استبدل التطبيق داخل الحاوية نفسها ولا تحذفها. لا يمكن نقل مفاتيح المصادقة أو استعادة جلسة منتهية. إذا رفض GarlicSaves المفتاح، استخدم التفويض الرسمي.","In LiveContainer, replace the app in the same container without deleting it. Authentication keys cannot be exported; expired or revoked sessions require official authorization.")).font(.caption).foregroundStyle(.secondary)
                    Divider()
                    Toggle(l("طلب تحقق الجهاز قبل الرفع والحذف النهائي","Authenticate before upload and permanent deletion"),isOn:Binding(get:{model.protectedActions},set:{model.setTransferProtection($0)})).disabled(!MazenActionProtection.available)
                    if !MazenActionProtection.available {
                        Text(l("تحقق الجهاز غير متاح الآن. إذا كانت الحماية مفعلة، استخدم تثبيتًا يدعم تحقق الجهاز أو فعّل رمز المرور ثم أعد المحاولة. لا يسمح التطبيق بالرفع أو الحذف تلقائيًا.","Device authentication unavailable. If enabled, use an installation that supports device authentication or enable your device passcode, then retry. Protected actions remain blocked.")).font(.caption).foregroundStyle(.orange)
                    }
                    Text(l("اختياري: يستخدم تحقق الجهاز (Face ID أو رمز المرور عند توفره). قد لا يعمل في LiveContainer؛ إذا فشل التحقق لا تبدأ العملية. لا يحمي ملفات التطبيق بعد فكها.","Optional device authentication (Face ID or passcode where supported). LiveContainer may not support it; failed authentication stops the operation. This does not encrypt unpacked app data.")).font(.caption).foregroundStyle(.secondary)
                    Button{report=model.supportPreview} label:{Label(l("معاينة تقرير دعم منقّح","Preview redacted support report"),systemImage:"doc.text.magnifyingglass")}.buttonStyle(.bordered)
                    if let report {
                        Text(l("راجع التقرير قبل نسخه أو مشاركته.","Review this report before copying or sharing.")).font(.caption)
                        Text(report).font(.system(.caption2,design:.monospaced)).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading).padding().background(.thinMaterial,in:RoundedRectangle(cornerRadius:12))
                        Button{UIPasteboard.general.string=report} label:{Label(l("نسخ التقرير","Copy report"),systemImage:"doc.on.doc")}.buttonStyle(.bordered)
                    }
                }.padding()
            }.navigationTitle(l("مرشد النقل الذكي","Smart Transfer Guide"))
            .toolbar{ToolbarItem(placement:.cancellationAction){Button(l("إغلاق","Close")){dismiss()}}}
            .alert(l("حماية العملية","Action protection"),isPresented:Binding(get:{model.transferProtectionMessage != nil},set:{if !$0 {model.transferProtectionMessage=nil}})) {Button("OK"){model.transferProtectionMessage=nil}} message:{Text(model.transferProtectionMessage ?? "")}
            .onAppear{
                let monitor=NWPathMonitor()
                monitor.pathUpdateHandler={path in
                    let current=path.status == .satisfied ? (path.usesInterfaceType(.wifi) ? "wifi" : path.usesInterfaceType(.wiredEthernet) ? "ethernet" : "other") : "unavailable"
                    Task{@MainActor in network=current}
                }
                monitor.start(queue:DispatchQueue(label:"mazen.guide.path"));pathMonitor=monitor
                Task{await model.refreshAccountStatus()}
            }.onDisappear{pathMonitor?.cancel();pathMonitor=nil}
        }
    }
}
extension Model {
    var supportSafeTransferStage:String {
        switch transferStage {
        case "connecting":return localized("Connecting")
        case "select":return localized("Select saves")
        case "receiving":return localized("Receiving selected saves")
        case "finish":return localized("Waiting for session completion")
        case "closing":return localized("Closing PS5 session")
        case "power":return localized("Waiting for power confirmation")
        case "upload":return localized("Uploading")
        case "discover":return localized("Searching…")
        case "pair":return localized("Pairing…")
        default:return localized("Work in progress")
        }
    }
}
