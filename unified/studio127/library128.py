from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'App/UnifiedGarage.swift'
s=p.read_text()
def rep(a,b):
    global s
    assert s.count(a)==1,(a[:90],s.count(a))
    s=s.replace(a,b,1)
# Don't publish unchanged archive arrays just because the tab/view appeared again.
rep('do { archives = try await getManager().archives();trash=try await getManager().trashedArchives() }','''do {
            let current=try await getManager().archives()
            let removed=try await getManager().trashedArchives()
            if archives != current {archives=current}
            if trash != removed {trash=removed}
        }''')
rep('    @Environment(\\.studioMascot) private var studioMascot','''    @Environment(\\.layoutDirection) private var libraryDirection
    @Environment(\\.studioMascot) private var studioMascot''')
# Reuse exact trash confirmation for every entry point. Physical rightward
# swipe is leading in LTR and trailing in RTL.
rep('    var body: some View {\n        ScrollViewReader { scroll in','''    private var rightSwipeEdge:HorizontalEdge { libraryDirection == .rightToLeft ? .trailing : .leading }
    private func archiveSwipe(_ archive:SmartSaveArchive)->some View {
        Button {
            deleting=[archive]
        } label:{
            Label(l("حذف التخزينة","Move archive to Trash"),systemImage:"trash")
        }.tint(.red).accessibilityIdentifier("smart-swipe-remove-"+archive.id.uuidString)
    }
    private func archiveHeader(_ archive:SmartSaveArchive)->some View {
        HStack(spacing:12) {
            Button {
                if chosen.contains(archive.id) {chosen.remove(archive.id)} else {chosen.insert(archive.id)}
            } label:{
                HStack(alignment:.top,spacing:10) {
                    Image(systemName:chosen.contains(archive.id) ? "checkmark.circle.fill" : "circle")
                        .font(.title3)
                    VStack(alignment:.leading,spacing:4) {
                        Text(archiveLabels123.title(archive)+(archiveLabels123.favorite(archive) ? " ★":""))
                            .font(.headline).foregroundStyle(.primary).lineLimit(2)
                        Text(l("\\(archive.fileCount) ملف • مراجعة \\(archive.revision)","\\(archive.fileCount) files • rev \\(archive.revision)"))
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer(minLength:0)
                }.contentShape(Rectangle())
            }.buttonStyle(.borderless)
            Button(role:.destructive){deleting=[archive]} label:{
                Image(systemName:"trash").font(.title3)
                    .frame(width:44,height:44).contentShape(Rectangle())
            }.buttonStyle(.borderless).foregroundStyle(.red)
                .accessibilityLabel(l("حذف من تخزيناتي","Remove from My saves"))
                .accessibilityIdentifier("smart-remove-"+archive.name)
        }
        .swipeActions(edge:rightSwipeEdge,allowsFullSwipe:true){archiveSwipe(archive)}
        .id(archive.id)
    }
    private func archiveSlotRow(_ slot:SmartSaveSlot,archive:SmartSaveArchive)->some View {
        Group {
            if slot.supported && slot.name.hasPrefix("SARC") {
                Button {Task{await library.edit(slot)}} label:{
                    VStack(alignment:.leading,spacing:4) {
                        Label(slot.name,systemImage:slot.changed ? "checkmark.seal.fill":"doc.text")
                            .font(.headline)
                        Text(slot.relativePath).font(.caption).foregroundStyle(.secondary)
                            .lineLimit(1).truncationMode(.middle)
                        Text(ByteCountFormatter.string(fromByteCount:Int64(slot.byteSize),countStyle:.file))
                            .font(.caption2).foregroundStyle(.secondary)
                    }.frame(maxWidth:.infinity,alignment:.leading).contentShape(Rectangle())
                }.accessibilityIdentifier("unified-slot-"+slot.name)
            } else {
                VStack(alignment:.leading,spacing:3) {
                    Label(slot.name,systemImage:"doc.text").font(.subheadline)
                    Text(slot.relativePath).font(.caption2).foregroundStyle(.secondary)
                        .lineLimit(1).truncationMode(.middle)
                }.frame(maxWidth:.infinity,alignment:.leading).contentShape(Rectangle())
            }
        }.swipeActions(edge:rightSwipeEdge,allowsFullSwipe:true){archiveSwipe(archive)}
        .id(slot.id)
    }
    var body: some View {
        ScrollViewReader { scroll in''')
start=s.index('                Button {\n                    Task {\n                        do {inventory123=')
end=s.index('                if library.busy {ProgressView',start)
s=s[:start]+'''                Button {picker = .file} label:{Label(l("استيراد ZIP أو تخزينات","Import ZIP or saves"),systemImage:"doc.badge.plus")}
                    .accessibilityIdentifier("unified-import-file")
                Button {picker = .local} label:{Label(l("استيراد ZIP محلي","Import local ZIPs"),systemImage:"archivebox")}
                    .accessibilityIdentifier("unified-import-local")
                if library.hasActive {Button {Task{await library.resumeEditor()}} label:{Label(l("متابعة التخزينة الحالية","Resume current save"),systemImage:"arrow.uturn.forward")}}
                Button {
                    quickSelection=chosen
                    if quickSelection.isEmpty,library.archives.count==1 {quickSelection=Set(library.archives.map(\\.id))}
                    showQuickTransfer=true
                } label:{Label(l("النقل السريع","Quick Transfer"),systemImage:"arrow.triangle.2.circlepath")}
                    .disabled(library.archives.isEmpty || model.busy)
                    .accessibilityIdentifier("smart-quick-transfer")
                Button {showTrash=true} label:{Label(l("سلة المحذوفات (\\(library.trash.count))","Trash (\\(library.trash.count))"),systemImage:"trash")}
                    .accessibilityIdentifier("smart-trash")
                if !chosen.isEmpty {
                    Button {reviewEncryption(library.archives.filter{chosen.contains($0.id)})} label:{
                        Label(l("تشفير المحدد (\\(chosen.count))","Encrypt selected (\\(chosen.count))"),systemImage:"lock.shield")
                    }.disabled(model.busy)
                    Button(role:.destructive) {
                        deleting=library.archives.filter{chosen.contains($0.id)}
                    } label:{Label(l("حذف المحدد","Remove selected"),systemImage:"trash")}
                }
                DisclosureGroup(l("أدوات إضافية","More tools")) {
                    Button {picker = .folder} label:{Label(l("استيراد مجلد","Import folder"),systemImage:"folder.badge.plus")}
                        .accessibilityIdentifier("unified-import-folder")
                    Button {showCopy=true} label:{Label(l("نسخ ومقارنة التخزينات","Copy and compare saves"),systemImage:"doc.on.doc")}
                        .disabled(library.archives.flatMap(\\.slots).filter{$0.supported && $0.name.hasPrefix("SARC")}.isEmpty)
                        .accessibilityIdentifier("smart-copy-open")
                    Button {Task{await library.standalone()}} label:{Label(l("فتح Save Garage مستقلًا","Open standalone Save Garage"),systemImage:"gamecontroller")}
                    Button {
                        Task {
                            do {inventory123=try await library.library123Inventory();inventoryError123=nil}
                            catch {inventoryError123=error.localizedDescription}
                        }
                    } label:{Label(l("فحص المساحة والتكرار","Storage and duplicate check"),systemImage:"internaldrive")}
                    if let inventory123 {
                        LabeledContent(l("إجمالي المراجعات","All revisions"),value:ByteCountFormatter.string(fromByteCount:inventory123.referencedBytes,countStyle:.file))
                        LabeledContent(l("المحتوى الفريد","Unique content"),value:ByteCountFormatter.string(fromByteCount:inventory123.uniqueBytes,countStyle:.file))
                        LabeledContent(l("بصمات مكررة","Repeated hashes"),value:String(inventory123.duplicatedHashes))
                        LabeledContent(l("ZIP الأصلي","Original ZIP"),value:ByteCountFormatter.string(fromByteCount:inventory123.originalZIPBytes,countStyle:.file))
                        Text(l("فحص منطقي فقط؛ لا حذف تلقائي.","Logical check only; no automatic deletion.")).font(.caption)
                    }
                    if let inventoryError123 {Text(inventoryError123).font(.caption)}
                    Text(l("إذا لم يستجب اختيار الملفات، ضع ZIP في Files ← على الـiPhone ← MAZEN-ST ← Imports، ثم استخدم اختيار ZIP المحلي.","If Files does not respond, copy ZIPs to Files → On My iPhone → MAZEN-ST → Imports and use local ZIP import.")).font(.caption).foregroundStyle(.secondary)
                }
'''+s[end:]
start=s.index('            Section(l("نتائج فك التشفير","Decrypted results"))')
end=s.index('            }.listRowBackground',start)
s=s[:start]+'''            let results=model.items.filter{$0.operation == .decrypt && $0.phase=="done" && !library.isImported($0.id)}
            if !results.isEmpty {
                Section(l("نتائج جاهزة للاستيراد","Ready to import")) {
                    ForEach(results) {item in
                        Button {
                            Task {
                                do {
                                    let url=try await model.smartWorkspaceExport(item.id)
                                    await library.importURLs([url],source:item.id)
                                } catch {library.message=error.localizedDescription}
                            }
                        } label:{Label(item.filename,systemImage:"arrow.down.doc")}
                    }
                }
            }
            ForEach(library.archives.filter{archiveLabels123.matches($0,archiveQuery123) && (!onlyFavorites123 || archiveLabels123.favorite($0))}) {archive in
                Section {
                    archiveHeader(archive)
                    let editable=archive.slots.filter{$0.supported && $0.name.hasPrefix("SARC")}
                    let components=archive.slots.filter{!($0.supported && $0.name.hasPrefix("SARC"))}
                    ForEach(editable) {slot in archiveSlotRow(slot,archive:archive)}
                    if !components.isEmpty {
                        DisclosureGroup(l("بقية الملفات (\\(components.count))","Other files (\\(components.count))")) {
                            ForEach(components) {slot in archiveSlotRow(slot,archive:archive)}
                        }
                    }
                    Button {reviewEncryption([archive])} label:{
                        Label(l("إلى التشفير","Prepare encryption"),systemImage:"lock.shield")
                    }.disabled(model.busy).accessibilityIdentifier("smart-queue-"+archive.name)
                    Button {openDoctor(archive)} label:{
                        Label(l("فحص التخزينة","Save Doctor"),systemImage:"stethoscope")
                    }.accessibilityIdentifier("smart-doctor-"+archive.name)
                    DisclosureGroup(l("خيارات التخزينة","Save options")) {
                        Button {managedArchive123=archive} label:{Label(l("التفاصيل والمفضلة والمقارنة","Details, favorite and compare"),systemImage:"list.clipboard")}
                        Button {Task{await library.history(archive)}} label:{Label(l("النسخ الاحتياطية","Backups"),systemImage:"clock.arrow.circlepath")}
                        Button {Task{if let file=await library.package(archive,encrypt:false){share=UnifiedExport(url:file)}}} label:{Label(l("تصدير ZIP","Export ZIP"),systemImage:"square.and.arrow.up")}
                        if !archive.changedPaths.isEmpty {
                            DisclosureGroup(l("الملفات المعدلة (\\(archive.changedPaths.count))","Changed files (\\(archive.changedPaths.count))")) {
                                ForEach(archive.changedPaths,id:\\.self) {Text($0).font(.caption)}
                            }
                        }
                    }
                }
            }
'''+s[end:]
rep('} message:{_ in Text(l("يمكن استرجاعها لاحقًا. الملف الأصلي في الملفات وبيانات PS5 لا تتغير.","Recover it later; original Files and PS5 data remain unchanged."))}', '''} message:{selected in
            Text(selected.map(\\.name).joined(separator:", ")+"\\n"+l("ستُنقل التخزينة كاملة بكل ملفاتها إلى السلة. يمكن استرجاعها؛ الأصل في الملفات وPS5 لا يتغير.","The whole archive, including its member files, moves to Trash. Recover it later; original Files and PS5 remain unchanged."))
        }''')
p.write_text(s)
# Exercise the physical rightward slot swipe, confirm exact dialog, cancel
# without data loss, then use the visible header trash control and restore.
p=root/'UITests/UnifiedImportUITests.swift'
s=p.read_text()
rep('        let remove=app.buttons["smart-remove-EncryptFixture.zip"]','''        let swipeSlot=app.buttons["unified-slot-SARC0005"]
        scrollTo(swipeSlot)
        XCTAssertTrue(swipeSlot.exists && swipeSlot.isHittable)
        swipeSlot.swipeRight()
        let dialog=app.sheets.matching(NSPredicate(format:"label == %@ OR label == %@", "Move this archive to Trash?","حذف التخزينة من تخزيناتي؟")).firstMatch
        if !dialog.waitForExistence(timeout:3) {
            let swipeButtons=app.buttons.matching(NSPredicate(format:"identifier BEGINSWITH %@", "smart-swipe-remove-"))
            guard let button=swipeButtons.allElementsBoundByIndex.first(where:{$0.exists && $0.isHittable}) else {
                XCTFail("Right swipe did not expose an archive trash action");return
            }
            button.tap()
        }
        XCTAssertTrue(dialog.waitForExistence(timeout:10))
        let cancel=dialog.buttons.matching(NSPredicate(format:"label == %@ OR label == %@","Cancel","إلغاء")).firstMatch
        XCTAssertTrue(cancel.waitForExistence(timeout:10));cancel.tap()
        XCTAssertTrue(swipeSlot.waitForExistence(timeout:10),"Cancel must preserve the original archive")
        let remove=app.buttons["smart-remove-EncryptFixture.zip"]''')
# Header now precedes the save rows; scroll upwards rather than down.
rep('        scrollTo(remove)\n        XCTAssertTrue(remove.waitForExistence(timeout:15));remove.tap()','        scrollTo(remove,direction:false)\n        XCTAssertTrue(remove.waitForExistence(timeout:15));remove.tap()')
p.write_text(s)
print("Build128: compact archive rows, physical right swipe, protected whole archive trash, stable reload, UI regression applied.")

# Build129: use a real confirmation sheet with explicit cancel/confirm controls.
# iOS 26 action sheets may omit a visible cancel action (popover adaptation).
p=root/'App/UnifiedGarage.swift'
s=p.read_text()
a=s.index('        .confirmationDialog(l("حذف التخزينة من تخزيناتي؟"')
b=s.index('        .sheet(isPresented:$showTrash)',a)
s=s[:a]+'''        .sheet(isPresented:Binding(get:{!deleting.isEmpty},set:{if !$0 {deleting=[]}})) {
            let selected=deleting
            VStack(alignment:.leading,spacing:16) {
                Text(l("حذف التخزينة من تخزيناتي؟","Move this archive to Trash?"))
                    .font(.title2.bold()).accessibilityIdentifier("smart-trash-title")
                ScrollView {
                    VStack(alignment:.leading,spacing:8) {
                        ForEach(selected) {archive in
                            Text(archive.name).font(.headline)
                        }
                        Text(l("ستُنقل التخزينة كاملة بكل ملفاتها إلى السلة. يمكن استرجاعها؛ الأصل في الملفات وPS5 لا يتغير.","The whole archive, including its member files, moves to Trash. Recover it later; original Files and PS5 remain unchanged."))
                            .foregroundStyle(.secondary)
                    }.frame(maxWidth:.infinity,alignment:.leading)
                }
                Button(role:.destructive) {
                    chosen.subtract(selected.map(\\.id))
                    deleting=[]
                    Task{for archive in selected {await library.removeFromLibrary(archive)}}
                } label:{
                    Text(l("نقل إلى سلة المحذوفات","Move to Trash")).frame(maxWidth:.infinity)
                }.buttonStyle(.borderedProminent).tint(.red)
                    .disabled(selected.isEmpty).accessibilityIdentifier("smart-confirm-trash")
                Button {deleting=[]} label:{
                    Text(l("إلغاء","Cancel")).frame(maxWidth:.infinity)
                }.buttonStyle(.bordered).accessibilityIdentifier("smart-cancel-trash")
            }.padding(24)
            .presentationDetents([.medium,.large])
            .presentationDragIndicator(.visible)
        }
'''+s[b:]
p.write_text(s)
p=root/'UITests/UnifiedImportUITests.swift'
s=p.read_text()
a=s.index('        let dialog=app.sheets.matching(')
b=s.index('        XCTAssertTrue(swipeSlot.waitForExistence',a)
s=s[:a]+'''        let cancel=app.buttons["smart-cancel-trash"]
        if !cancel.waitForExistence(timeout:3) {
            let swipeButtons=app.buttons.matching(NSPredicate(format:"identifier BEGINSWITH %@", "smart-swipe-remove-"))
            guard let button=swipeButtons.allElementsBoundByIndex.first(where:{$0.exists && $0.isHittable}) else {
                XCTFail("Right swipe did not expose an archive trash action");return
            }
            button.tap()
        }
        XCTAssertTrue(cancel.waitForExistence(timeout:10) && cancel.isHittable)
        XCTAssertTrue(app.staticTexts["smart-trash-title"].exists)
        XCTAssertTrue(app.buttons["smart-confirm-trash"].exists)
        XCTAssertTrue(app.staticTexts["EncryptFixture.zip"].exists,"Confirmation must identify the archive")
        cancel.tap()
'''+s[b:]
a=s.index('        // iOS 26 SwiftUI mirrors')
b=s.index('        delete.tap()',a)
s=s[:a]+'''        let delete=app.buttons["smart-confirm-trash"]
        XCTAssertTrue(app.staticTexts["smart-trash-title"].waitForExistence(timeout:10))
        XCTAssertTrue(delete.waitForExistence(timeout:10) && delete.isHittable && delete.isEnabled)
'''+s[b:]
p.write_text(s)
print("Build129: explicit reversible archive confirmation and cancel/restore UI test.")

# Fix the second presentation after cancelling a swipe action.
# Give each confirmation an independent identity and keep the visible
# delete button in its own row, not in a swipeable multi-button HStack.
p=root/'App/UnifiedGarage.swift'
s=p.read_text()
rep('    @State private var deleting:[SmartSaveArchive]=[]','''    private struct TrashRequest:Identifiable {
        let id=UUID()
        let archives:[SmartSaveArchive]
    }
    @State private var trashRequest:TrashRequest?
    private func requestTrash(_ archives:[SmartSaveArchive]) {
        guard !archives.isEmpty else{return}
        trashRequest=TrashRequest(archives:archives)
    }''')
s=s.replace('deleting=[archive]','requestTrash([archive])')
rep('deleting=library.archives.filter{chosen.contains($0.id)}','requestTrash(library.archives.filter{chosen.contains($0.id)})')
rep('''            Button(role:.destructive){requestTrash([archive])} label:{
                Image(systemName:"trash").font(.title3)
                    .frame(width:44,height:44).contentShape(Rectangle())
            }.buttonStyle(.borderless).foregroundStyle(.red)
                .accessibilityLabel(l("حذف من تخزيناتي","Remove from My saves"))
                .accessibilityIdentifier("smart-remove-"+archive.name)
''','')
rep('''                    archiveHeader(archive)
                    let editable''','''                    archiveHeader(archive)
                    Button {requestTrash([archive])} label:{
                        Label(l("حذف من تخزيناتي","Remove from My saves"),systemImage:"trash")
                            .foregroundStyle(.red)
                            .frame(maxWidth:.infinity,minHeight:44,alignment:.leading)
                            .contentShape(Rectangle())
                    }.buttonStyle(.plain).accessibilityIdentifier("smart-remove-"+archive.name)
                    let editable''')
rep('''        .sheet(isPresented:Binding(get:{!deleting.isEmpty},set:{if !$0 {deleting=[]}})) {
            let selected=deleting''','''        .sheet(item:$trashRequest) { request in
            let selected=request.archives''')
rep('''                    deleting=[]
                    Task{for archive in selected''','''                    trashRequest=nil
                    Task{for archive in selected''')
rep('''                Button {deleting=[]} label:{''','''                Button {trashRequest=nil} label:{''')
p.write_text(s)
p=root/'UITests/UnifiedImportUITests.swift'
s=p.read_text()
rep('''        cancel.tap()
        XCTAssertTrue(swipeSlot.waitForExistence''','''        cancel.tap()
        XCTAssertEqual(XCTWaiter.wait(for:[XCTNSPredicateExpectation(predicate:NSPredicate(format:"exists == false"),object:cancel)],timeout:10),.completed,"Cancellation must dismiss the sheet")
        XCTAssertTrue(swipeSlot.waitForExistence''')
rep('''        XCTAssertTrue(remove.waitForExistence(timeout:15));remove.tap()
        let delete=app.buttons["smart-confirm-trash"]
        XCTAssertTrue(app.staticTexts["smart-trash-title"].waitForExistence(timeout:10))''','''        XCTAssertTrue(remove.waitForExistence(timeout:15) && remove.isHittable);remove.tap()
        let delete=app.buttons["smart-confirm-trash"]
        guard app.staticTexts["smart-trash-title"].waitForExistence(timeout:10) else {
            let att=XCTAttachment(string:app.debugDescription)
            att.name="Header trash action hierarchy";att.lifetime = .keepAlways;add(att)
            let shot=XCTAttachment(screenshot:XCUIScreen.main.screenshot())
            shot.name="Header trash action screenshot";shot.lifetime = .keepAlways;add(shot)
            XCTFail("The visible archive delete row must open confirmation");return
        }''')
p.write_text(s)
print("Build129 follow-up: independent trash sheet identity and separate visible archive action.")
