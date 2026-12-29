import SwiftUI
import UniformTypeIdentifiers
import UIKit
import Foundation

@MainActor struct MazenOfficialUpdatesView: View {
    let arabic:Bool
    @State private var releases:[String:MazenOfficialUpstream.Release] = [:]
    @State private var failed:Set<String> = []
    @State private var loading=false
    @State private var lastChecked:Date?
    private func tr(_ en:String,_ ar:String)->String {arabic ? ar : en}
    var body:some View {
        List {
            Section(tr("This installation","النسخة المثبتة")) {
                LabeledContent("MAZEN-ST"){Text((Bundle.main.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "—")+" ("+(Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "—")+")")}
                Text(tr("Upstream versions below are embedded in this build. Checking does not install anything.","الإصدارات المدمجة تظهر أدناه. الفحص لا يثبّت أو يغيّر أي شيء.")).font(.footnote).foregroundStyle(.secondary)
            }
            ForEach(MazenOfficialUpstream.all){ source in
                Section(source.name) {
                    LabeledContent(tr("Embedded","المدمج"),value:source.installed)
                    if let release=releases[source.id] {
                        LabeledContent(tr("Latest official stable","أحدث إصدار مستقر رسمي"),value:release.tag_name)
                        if let date=release.published_at,let published=ISO8601DateFormatter().date(from:date) {LabeledContent(tr("Published","صدر")){Text(published,style:.date)}}
                        if source.newer(release.tag_name)==true {Label(tr("New upstream version","يوجد تحديث للمصدر"),systemImage:"arrow.up.circle").foregroundStyle(.orange)}
                        else if source.newer(release.tag_name)==false {Label(tr("No newer stable version","لا يوجد إصدار مستقر أحدث"),systemImage:"checkmark.circle")}
                        if let link=source.releaseURL(release.tag_name) {Link(tr("Official release details","تفاصيل الإصدار الرسمي"),destination:link)}
                    } else if failed.contains(source.id) {Text(tr("Could not verify this source. Try again later.","تعذر التحقق من المصدر. حاول لاحقاً.")).foregroundStyle(.secondary)}
                    else {Text(tr("Not checked","لم يتم الفحص")).foregroundStyle(.secondary)}
                    Link(tr("Official releases","الإصدارات الرسمية"),destination:source.releasesURL)
                }
            }
            Section {
                Button { Task { await check() } } label:{if loading {ProgressView()} else {Label(tr("Check official sources now","افحص المصادر الرسمية الآن"),systemImage:"arrow.clockwise")}}.disabled(loading)
                if let lastChecked { LabeledContent(tr("Last attempt","آخر محاولة")){Text(lastChecked,style:.time)} }
            }
        }.navigationTitle(tr("Upstream update center","مركز تحديثات المصادر"))
    }
    private func check() async {
        guard !loading else{return}
        loading=true;failed=[];releases=[:]
        defer {loading=false;lastChecked=Date()}
        let config=URLSessionConfiguration.ephemeral
        config.timeoutIntervalForRequest=15;config.timeoutIntervalForResource=20
        config.urlCache=nil;config.httpShouldSetCookies=false;config.httpCookieStorage=nil;config.urlCredentialStorage=nil
        let session=URLSession(configuration:config,delegate:MazenNoRedirect(),delegateQueue:nil)
        defer {session.finishTasksAndInvalidate()}
        for source in MazenOfficialUpstream.all {
            do {
                var request=URLRequest(url:source.apiURL)
                request.setValue("application/vnd.github+json",forHTTPHeaderField:"Accept")
                request.setValue("MAZEN-ST",forHTTPHeaderField:"User-Agent")
                let (bytes,response)=try await session.bytes(for:request)
                guard let http=response as? HTTPURLResponse,http.statusCode==200,http.url==source.apiURL else {throw MazenExtrasError.invalidRelease}
                var data=Data()
                for try await byte in bytes {
                    guard data.count < 2_000_000 else{throw MazenExtrasError.tooLarge}
                    data.append(byte)
                }
                releases[source.id]=try source.validatedRelease(data)
            } catch {failed.insert(source.id)}
        }
    }
}

struct MazenSettingsDocument: FileDocument {
    static var readableContentTypes:[UTType] {[.json]}
    var data:Data
    init(data:Data){self.data=data}
    init(configuration:ReadConfiguration)throws {
        guard let content=configuration.file.regularFileContents,content.count <= MazenPortableSettings.maxBytes else {throw MazenExtrasError.tooLarge}
        data=content
    }
    func fileWrapper(configuration:WriteConfiguration)throws -> FileWrapper {FileWrapper(regularFileWithContents:data)}
}

@MainActor struct MazenPortableSettingsView: View {
    @ObservedObject var model:Model
    let arabic:Bool
    @AppStorage("downloadGameCovers") private var gameCovers=true
    @State private var document:MazenSettingsDocument?
    @State private var exporting=false
    @State private var importing=false
    @State private var candidate:MazenPortableSettings?
    @State private var status=""
    private func tr(_ en:String,_ ar:String)->String {arabic ? ar : en}
    var body:some View {
        List {
            Section {
                Text(tr("Only appearance, language, theme, accent and cover-display preferences. Credentials, pairing, PSN accounts, IDs, saves and keys are never included.","يتضمن فقط المظهر واللغة والثيم ولون الواجهة وصور الأغلفة. لا يشمل بيانات الدخول أو الاقتران أو الحسابات أو المعرفات أو التخزينات أو المفاتيح.")).font(.subheadline).foregroundStyle(.secondary)
                Button(tr("Export preferences JSON","تصدير إعدادات الواجهة JSON")) { exportPreferences() }
                Button(tr("Preview preferences JSON","معاينة ملف إعدادات الواجهة")) { importing=true }
            }
            if let value=candidate {
                Section(tr("Review before applying","راجع قبل التطبيق")){
                    LabeledContent(tr("Language","اللغة"),value:value.language)
                    LabeledContent(tr("Appearance","المظهر"),value:value.appearance)
                    LabeledContent(tr("Theme","الثيم"),value:value.theme)
                    LabeledContent(tr("Accent","اللون"),value:value.accent.map{ String(format:"#%06X",$0) } ?? tr("Default","افتراضي"))
                    LabeledContent(tr("Game covers","أغلفة الألعاب"),value:value.gameCovers ? tr("Enabled","مفعلة") : tr("Disabled","معطلة"))
                    Button(tr("Apply these preferences","تطبيق هذه الإعدادات")) {apply(value)}.disabled(model.busy || model.activeSkin != nil)
                    Button(tr("Cancel","إلغاء"),role:.cancel){candidate=nil}
                    if model.activeSkin != nil {Text(tr("Select a built-in theme first; imported skins are not migrated.","اختر ثيماً أساسياً أولاً، لا يتم نقل الثيمات المخصصة.")).font(.caption).foregroundStyle(.secondary)}
                }
            }
            if !status.isEmpty {Text(status).foregroundStyle(.secondary)}
        }.navigationTitle(tr("Portable settings","نقل إعدادات الواجهة"))
        .fileExporter(isPresented:$exporting,document:document,contentType:.json,defaultFilename:"MAZEN-UI-settings"){result in
            switch result {case .success:status=tr("Settings exported.","تم تصدير الإعدادات.");case .failure:status=tr("Export did not complete.","لم يكتمل التصدير.")}
        }
        .fileImporter(isPresented:$importing,allowedContentTypes:[.json]){result in
            candidate=nil
            do {
                let url=try result.get()
                let scoped=url.startAccessingSecurityScopedResource()
                defer{if scoped{url.stopAccessingSecurityScopedResource()}}
                let values=try url.resourceValues(forKeys:[.fileSizeKey,.isRegularFileKey])
                guard values.isRegularFile==true,let size=values.fileSize,size<=MazenPortableSettings.maxBytes else {throw MazenExtrasError.tooLarge}
                let handle=try FileHandle(forReadingFrom:url)
                defer{try? handle.close()}
                let data=try handle.read(upToCount:MazenPortableSettings.maxBytes+1) ?? Data()
                candidate=try MazenPortableSettings.decode(data);status=""
            }catch{status=tr("Invalid or unsupported preference file. Nothing changed.","ملف إعدادات غير صالح أو غير مدعوم. لم يتغير شيء.")}
        }
    }
    private func exportPreferences(){
        let value=MazenPortableSettings(format:MazenPortableSettings.formatID,language:model.uiLanguage,appearance:model.appearanceMode.rawValue,theme:model.theme.rawValue,accent:model.customAccentHex,gameCovers:gameCovers)
        do {document=MazenSettingsDocument(data:try value.encoded());exporting=true}
        catch{status=tr("Could not export settings.","تعذر تصدير الإعدادات.")}
    }
    private func apply(_ value:MazenPortableSettings){
        guard !model.busy,model.activeSkin==nil,let theme=MobileTheme(rawValue:value.theme),let appearance=AppearanceMode(rawValue:value.appearance) else{return}
        model.setTheme(theme)
        model.setAppearanceMode(appearance)
        if let hex=value.accent {model.setCustomAccent(Color(red:Double((hex>>16)&255)/255,green:Double((hex>>8)&255)/255,blue:Double(hex&255)/255))}
        else {model.resetCustomAccent()}
        gameCovers=value.gameCovers
        model.setUILanguage(value.language)
        candidate=nil;status=tr("Settings applied.","تم تطبيق الإعدادات.")
    }
}

struct MazenGlobalSearchView:View {
    let arabic:Bool
    let onSelect:(String)->Void
    @Environment(\.dismiss) private var dismiss
    @State private var query=""
    var body:some View {
        NavigationStack {
            List(MazenSearchDestination.all.filter{$0.matches(query)}) { item in
                Button {dismiss();onSelect(item.id)} label: {
                    VStack(alignment:.leading,spacing:4) {
                        Label(arabic ? item.ar:item.en,systemImage:item.symbol)
                        if item.id == "smart" {
                            Text(arabic ? "اختر التخزينة أولاً، ثم افتح المحرر والقسم المطلوب." : "Choose a save first, then open the editor and desired section.")
                                .font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
            }.overlay {if !query.isEmpty && !MazenSearchDestination.all.contains(where:{$0.matches(query)}) {ContentUnavailableView(arabic ? "لا توجد نتائج":"No results",systemImage:"magnifyingglass")}}
            .searchable(text:$query,prompt:arabic ? "ابحث في أقسام التطبيق":"Search app sections")
            .navigationTitle(arabic ? "بحث التطبيق":"App search")
            .toolbar {ToolbarItem(placement:.cancellationAction){Button(arabic ? "إغلاق":"Close"){dismiss()}}}
        }
    }
}
