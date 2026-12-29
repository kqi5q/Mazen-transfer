import SwiftUI
import GarlicCore
import Foundation

@MainActor final class ArchiveLabels123: ObservableObject {
    @Published private(set) var aliases: [String:String] = UserDefaults.standard.dictionary(forKey:"mazen.archive.labels.v1") as? [String:String] ?? [:]
    @Published private(set) var favorites: Set<String> = Set(UserDefaults.standard.stringArray(forKey:"mazen.archive.favorites.v1") ?? [])
    func nickname(_ archive: SmartSaveArchive) -> String { aliases[archive.id.uuidString] ?? "" }
    func title(_ archive: SmartSaveArchive) -> String { let name=nickname(archive); return name.isEmpty ? archive.name : name }
    func favorite(_ archive: SmartSaveArchive) -> Bool { favorites.contains(archive.id.uuidString) }
    func rename(_ archive: SmartSaveArchive, _ value: String) {
        let name=String(value.trimmingCharacters(in:.whitespacesAndNewlines).prefix(80))
        if name.isEmpty { aliases.removeValue(forKey:archive.id.uuidString) } else { aliases[archive.id.uuidString]=name }
        UserDefaults.standard.set(aliases,forKey:"mazen.archive.labels.v1")
    }
    func toggle(_ archive: SmartSaveArchive) {
        if !favorites.insert(archive.id.uuidString).inserted { favorites.remove(archive.id.uuidString) }
        UserDefaults.standard.set(Array(favorites).sorted(),forKey:"mazen.archive.favorites.v1")
    }
    func matches(_ archive: SmartSaveArchive,_ query:String) -> Bool {
        query.isEmpty || title(archive).localizedCaseInsensitiveContains(query) || archive.name.localizedCaseInsensitiveContains(query) ||
        archive.slots.contains { $0.relativePath.localizedCaseInsensitiveContains(query) }
    }
}

@MainActor struct LibraryTools123: View {
    @ObservedObject var library: UnifiedLibraryModel
    @ObservedObject var labels: ArchiveLabels123
    let archive: SmartSaveArchive
    @Environment(\.dismiss) private var dismiss
    @Environment(\.locale) private var locale
    @State private var nickname=""
    @State private var revisions:[SmartSaveRevision]=[]
    @State private var records:[SmartSaveManager.ConsoleObservation]=[]
    @State private var revision=0
    @State private var lastWorked:Int?
    @State private var compareID:UUID?
    @State private var pairs:[SmartSaveManager.SlotComparison]=[]
    @State private var semantic:SmartCopyComparison?
    @State private var semanticPath=""
    @State private var status=""
    @State private var working=false
    @State private var confirmRestore=false
    @State private var ready=false
    private func l(_ ar:String,_ en:String)->String{locale.language.languageCode?.identifier=="ar" ? ar:en}
    private func outcome(_ value:SmartSaveManager.ConsoleObservation.Outcome)->String {
        switch value { case .worked:return l("اشتغلت","Worked");case .missing:return l("لم تظهر","Not shown");case .crashed:return l("تعطلت اللعبة","Crashed") }
    }
    private func run(_ block: @escaping @MainActor () async throws -> Void) {
        guard !working else{return};working=true;status=""
        Task { defer{working=false};do{try await block()}catch{status=error.localizedDescription} }
    }
    private func refresh() async throws {
        revisions=try await library.library123History(archive)
        records=try await library.library123Results(archive)
        lastWorked=try await library.library123LastWorked(archive)
        ready=true
    }
    var body:some View {
        NavigationStack {
            Form {
                Section(l("اسم ومفضلة","Nickname and favorite")) {
                    Text(archive.name).font(.caption).foregroundStyle(.secondary)
                    TextField(l("اسم اختياري","Optional nickname"),text:$nickname)
                    Button(l("حفظ الاسم","Save nickname")){labels.rename(archive,nickname)}
                    Button { labels.toggle(archive) } label:{Label(l("المفضلة","Favorite"),systemImage:labels.favorite(archive) ? "star.fill":"star")}
                }
                Section(l("نتيجة PS5 اليدوية","Manual PS5 result")) {
                    Text(l("اختر النسخة التي اختبرتها فعلياً. التسجيل يدوي وليس إثباتاً من PS5.","Select the revision you actually tested. This is manual, not PS5 telemetry.")).font(.caption)
                    Picker(l("النسخة","Revision"),selection:$revision){ForEach(revisions){r in Text("r\(r.revision) • "+r.date.formatted()).tag(r.revision)}}
                    ForEach(SmartSaveManager.ConsoleObservation.Outcome.allCases,id:\.self){result in
                        Button(outcome(result)){run{try await library.library123Record(archive,revision:revision,outcome:result);try await refresh()}}
                    }.disabled(!ready)
                    ForEach(records.reversed()){entry in Text("r\(entry.revision) • "+outcome(entry.outcome)+" • "+entry.date.formatted()).font(.caption)}
                    if let lastWorked {
                        Button(l("استرجاع آخر نسخة ناجحة","Restore last successful revision")+" r\(lastWorked)"){confirmRestore=true}
                    }
                }
                Section(l("مقارنة بعد إعادة التنزيل","Compare after re-download")) {
                    Text(l("اختر نسخة الرفع أعلاه، ثم التخزينة المستوردة بعد التنزيل. لا يجري أي نقل تلقائي.","Choose the sent revision above, then the separate archive imported after downloading. No transfer is performed.")).font(.caption)
                    Picker(l("التنزيل الجديد","New download"),selection:$compareID){
                        Text(l("اختر","Choose")).tag(Optional<UUID>.none)
                        ForEach(library.archives.filter{$0.id != archive.id}){other in Text(labels.title(other)+" r\(other.revision)").tag(Optional(other.id))}
                    }
                    Button(l("تحقق من الحساب والمسارات","Verify account and slot paths")){
                        run{pairs=[];semantic=nil;guard let target=library.archives.first(where:{$0.id==compareID}) else{return};pairs=try await library.library123Compare(archive,revision:revision,after:target)}
                    }.disabled(!ready || compareID==nil)
                    ForEach(pairs){pair in
                        VStack(alignment:.leading){
                            Text(pair.path).font(.caption)
                            Text(pair.before.sha256==pair.after.sha256 ? l("متطابق بتطابق SHA-256","Identical SHA-256"):l("تغيّرت البيانات","Bytes differ")).font(.caption)
                            Button(l("مقارنة المال والملابس والسيارات","Compare money, outfits and vehicles")){run{semantic=nil;semanticPath=pair.path;semantic=try await library.library123Semantic(pair)}}
                        }
                    }
                    if let semantic {
                        Text(semanticPath).font(.headline)
                        Text(semantic.scope).font(.caption)
                        ForEach(Array(semantic.rows.enumerated()),id:\.offset){item in
                            VStack(alignment:.leading){Text(item.element.label);Text(item.element.before+" → "+item.element.after).font(.caption)}
                        }
                        if !semantic.unavailable.isEmpty {Text(l("غير متاح: ","Unavailable: ")+semantic.unavailable.joined(separator:", ")).font(.caption)}
                    }
                }
                if working {ProgressView()}
                if !status.isEmpty {Text(status).textSelection(.enabled).foregroundStyle(.secondary)}
            }.disabled(working)
            .navigationTitle(l("إدارة التخزينة","Manage save"))
            .toolbar{ToolbarItem(placement:.cancellationAction){Button(l("تم","Done")){dismiss()}}}
            .task{nickname=labels.nickname(archive);revision=archive.revision;run{try await refresh()}}
            .onChange(of:revision){_,_ in pairs=[];semantic=nil}
            .onChange(of:compareID){_,_ in pairs=[];semantic=nil}
            .confirmationDialog(l("استرجاع نسخة كنسخة جديدة؟","Restore as a new revision?"),isPresented:$confirmRestore,titleVisibility:.visible){
                Button(l("استرجاع محلي فقط","Restore locally only")){
                    if let lastWorked { Task {await library.restore(archive,revision:lastWorked);dismiss()} }
                }
                Button(l("إلغاء","Cancel"),role:.cancel){}
            } message:{Text(l("النسخة الحالية والأصل محفوظان. لا يرفع التطبيق أي شيء إلى PS5.","Current and original revisions remain. Nothing is uploaded to PS5."))}
        }
    }
}
