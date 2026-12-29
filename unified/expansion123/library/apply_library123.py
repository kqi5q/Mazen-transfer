from pathlib import Path
import sys
base=Path(sys.argv[1]); here=Path(__file__).resolve().parent
core=base/'Sources/GarlicCore/SmartSaveManager.swift'; app=base/'App/UnifiedGarage.swift'
def replace(s, old, new):
    if s.count(old)!=1: raise RuntimeError('expected one anchor: '+old[:100])
    return s.replace(old,new,1)
c=core.read_text(); a=app.read_text()
c=replace(c,'    public func archives() throws -> [SmartSaveArchive]',(here/'core_insert.swift').read_text()+'    public func archives() throws -> [SmartSaveArchive]')
a=replace(a,'    func history(_ archive: SmartSaveArchive) async {',(here/'model_insert.swift').read_text()+'    func history(_ archive: SmartSaveArchive) async {')
a=replace(a,'    @StateObject private var library=UnifiedLibraryModel()','''    @StateObject private var library=UnifiedLibraryModel()
    @StateObject private var archiveLabels123=ArchiveLabels123()
    @State private var archiveQuery123=""
    @State private var onlyFavorites123=false
    @State private var managedArchive123:SmartSaveArchive?
    @State private var inventory123:SmartSaveManager.LibraryInventory?
    @State private var inventoryError123:String?
''')
a=replace(a,'            Section(l("مدير التخزينات الذكي","Smart Save Manager")) {','''            Section(l("مدير التخزينات الذكي","Smart Save Manager")) {
                TextField(l("ابحث عن تخزينة أو مسار","Find save or path"),text:$archiveQuery123)
                Toggle(l("المفضلة فقط","Favorites only"),isOn:$onlyFavorites123)
                Button {
                    Task {
                        do {inventory123=try await library.library123Inventory();inventoryError123=nil}
                        catch {inventoryError123=error.localizedDescription}
                    }
                } label:{Label(l("فحص المساحة والتكرار","Storage and duplicate check"),systemImage:"internaldrive")}
                if let inventory123 {
                    Text(l("حجم منطقي عبر جميع المراجعات: ","Logical bytes across all revisions: ")+ByteCountFormatter.string(fromByteCount:inventory123.referencedBytes,countStyle:.file))
                    Text(l("محتوى فريد حسب البصمة: ","Unique content by hash: ")+ByteCountFormatter.string(fromByteCount:inventory123.uniqueBytes,countStyle:.file))
                    Text(l("بصمات مكررة: ","Repeated hashes: ")+String(inventory123.duplicatedHashes))
                    Text(l("ملفات ZIP الأصلية: ","Original ZIP files: ")+ByteCountFormatter.string(fromByteCount:inventory123.originalZIPBytes,countStyle:.file))
                    Text(l("القيم منطقية وليست حجم القرص الفعلي؛ لا حذف تلقائي. استخدم سلة المحذوفات بعد مراجعة الملفات.","Logical values, not actual disk usage; no automatic deletion. Review trash controls before removing files.")).font(.caption)
                }
                if let inventoryError123 {Text(inventoryError123).font(.caption)}
''')
a=replace(a,'\n            ForEach(library.archives) {archive in','\n            ForEach(library.archives.filter{archiveLabels123.matches($0,archiveQuery123) && (!onlyFavorites123 || archiveLabels123.favorite($0))}) {archive in')
# The other match uses different indentation, replace helper counts substring twice. This is addressed below.
a=replace(a,'                    Button {Task{await library.history(archive)}} label:{Label(l("النسخ الاحتياطية","Backups"),systemImage:"clock.arrow.circlepath")}','''                    Button {managedArchive123=archive} label:{Label(l("تسمية، مفضلة، سجل PS5 ومقارنة","Nickname, favorite, PS5 log and compare"),systemImage:"list.clipboard")}
                    Button {Task{await library.history(archive)}} label:{Label(l("النسخ الاحتياطية","Backups"),systemImage:"clock.arrow.circlepath")}''')
a=replace(a,'Label(archive.name,systemImage:chosen.contains(archive.id) ? "checkmark.circle.fill" : "circle")','Label(archiveLabels123.title(archive)+(archiveLabels123.favorite(archive) ? " ★":""),systemImage:chosen.contains(archive.id) ? "checkmark.circle.fill" : "circle")')
a=replace(a,'        .navigationTitle(l("تخزيناتي","My saves"))','''        .navigationTitle(l("تخزيناتي","My saves"))
        .onChange(of:archiveQuery123){_,_ in chosen=[]}
        .onChange(of:onlyFavorites123){_,_ in chosen=[]}
        .sheet(item:$managedArchive123){archive in LibraryTools123(library:library,labels:archiveLabels123,archive:archive)}''')
test=base/'Tests/GarlicCoreTests/SmartSaveManagerTests.swift'
t=replace(test.read_text(),'    func testProviderZIPWithoutFilenameExtension() async throws {',(here/'tests_insert.swift').read_text()+'    func testProviderZIPWithoutFilenameExtension() async throws {')
core.write_text(c);app.write_text(a);test.write_text(t)
(base/'App/LibraryTools123.swift').write_text((here/'LibraryTools123.swift').read_text())
