import XCTest

final class UnifiedImportUITests:XCTestCase {
    private var app:XCUIApplication!
    override func setUp() {
        continueAfterFailure=false
        app=XCUIApplication()
        app.launchArguments=["--mazen-import-ui-test"]
        app.launch()
    }
    private func scrollTo(_ row:XCUIElement,direction:Bool=true) {
        // SwiftUI List is usually exposed as collectionView on iOS 26.
        let collection=app.collectionViews.firstMatch
        let list=collection.exists ? collection : app.tables.firstMatch
        for _ in 0..<12 {
            if row.exists && row.isHittable {break}
            if list.exists {
                if direction {list.swipeUp()} else {list.swipeDown()}
            } else {
                if direction {app.swipeUp()} else {app.swipeDown()}
            }
        }
    }
    private func dismissNoticeAndCheck(_ slot:String,expectedFiles:Int?=nil) {
        let notice=app.staticTexts["smart-import-result"]
        XCTAssertTrue(notice.waitForExistence(timeout:45),"Import must report an inline outcome")
        XCTAssertFalse(app.alerts.firstMatch.exists,"Import success must never present a blocking alert")
        if let expectedFiles {XCTAssertTrue(notice.label.contains(String(expectedFiles)))}
        let show=app.buttons["smart-show-imported"]
        scrollTo(show)
        XCTAssertTrue(show.exists && show.isHittable)
        show.tap()
        XCTAssertFalse(app.alerts.firstMatch.exists)
        let row=app.buttons["unified-slot-"+slot]
        scrollTo(row)
        XCTAssertTrue(row.waitForExistence(timeout:15),"Expected a real editable SARC row")
        XCTAssertTrue(row.isEnabled)
    }
    func testLocalZIPPickerImportsCompleteArchive() {
        let local=app.buttons["unified-import-local"]
        XCTAssertTrue(local.waitForExistence(timeout:20))
        local.tap()
        let entry=app.buttons["local-zip-ImportFixture.zip"]
        XCTAssertTrue(entry.waitForExistence(timeout:20),"App-owned synthetic ZIP must be visible in local picker")
        entry.tap()
        let confirm=app.buttons["local-zip-confirm"]
        XCTAssertTrue(confirm.isEnabled)
        confirm.tap()
        let result=app.staticTexts["smart-import-result"]
        XCTAssertTrue(result.waitForExistence(timeout:45))
        let done=app.buttons["smart-dismiss-result"]
        scrollTo(done);XCTAssertTrue(done.isHittable);done.tap()
        XCTAssertFalse(app.alerts.firstMatch.exists)
        XCTAssertFalse(done.exists,"Done must dismiss the inline notice")
        let imported=app.buttons["unified-slot-SARC0008"]
        scrollTo(imported)
        XCTAssertTrue(imported.waitForExistence(timeout:15))
        XCTAssertTrue(imported.isEnabled)
    }
    func testSingleSystemPickerImportsZIP() {
        let button=app.buttons["unified-import-file"]
        XCTAssertTrue(button.waitForExistence(timeout:20))
        button.tap()
        let documents=XCUIApplication(bundleIdentifier:"com.apple.DocumentsApp")
        let predicate=NSPredicate(format:"label CONTAINS[c] %@", "ProviderFixture")
        func visibleFile(_ host:XCUIApplication)->XCUIElement? {
            let matches=host.descendants(matching:.any).matching(predicate).allElementsBoundByIndex
            return matches.first { $0.exists && $0.isHittable && $0.frame.height > 8 }
        }
        func visible(_ p:NSPredicate)->XCUIElement? {
            for host in [app!,documents] {
                // Match the directory item, not a navigation bar title such as
                // "Imports" (the old test repeatedly tapped that heading).
                let queries=[host.cells.matching(p),host.buttons.matching(p),host.otherElements.matching(p)]
                for q in queries {
                    for e in q.allElementsBoundByIndex where e.exists && e.isHittable && e.frame.height > 15 {
                        if e.elementType == .other && e.frame.height > 220 {continue}
                        return e
                    }
                }
            }
            return nil
        }
        func tapDirectory(_ label:String)->Bool {
            let p=NSPredicate(format:"label ==[c] %@ AND identifier != %@",label,"BackButton")
            guard let e=visible(p) else{return false}
            e.tap();return true
        }
        func findFile()->XCUIElement? {
            for host in [app!,documents] {if let f=visibleFile(host){return f}}
            return nil
        }
        var enteredImports=false
        var triedSearch=false
        for _ in 0..<14 {
            if findFile() != nil {break}
            if !enteredImports && tapDirectory("Imports") {enteredImports=true;Thread.sleep(forTimeInterval:0.8);continue}
            if !enteredImports && tapDirectory("MAZEN-ST") {continue}
            if !enteredImports && tapDirectory("On My iPhone") {continue}
            if !enteredImports && tapDirectory("Browse") {continue}
            if !enteredImports && tapDirectory("Locations") {continue}
            if !triedSearch {
                for host in [app!,documents] {
                    let search=host.searchFields.firstMatch
                    if search.exists && search.isHittable {
                        search.tap();search.typeText("ProviderFixture");triedSearch=true;break
                    }
                }
            }
            Thread.sleep(forTimeInterval:0.7)
        }
        guard let file=findFile() else {
            let attachment=XCTAttachment(string:app.debugDescription+"\nDocuments App:\n"+documents.debugDescription)
            attachment.name="Real Files picker accessibility hierarchy";attachment.lifetime = .keepAlways;add(attachment)
            let screenshot=XCTAttachment(screenshot:XCUIScreen.main.screenshot())
            screenshot.name="Real Files picker failure";screenshot.lifetime = .keepAlways;add(screenshot)
            XCTFail("Single-file document picker did not expose the fixture via Files > On My iPhone > MAZEN-ST > Imports")
            return
        }
        file.tap()
        dismissNoticeAndCheck("SARC0009")
    }
    func testSystemPickerImportsTwoZIPsInOneSelection() {
        let button=app.buttons["unified-import-file"]
        XCTAssertTrue(button.waitForExistence(timeout:20));button.tap()
        let documents=XCUIApplication(bundleIdentifier:"com.apple.DocumentsApp")
        func file(_ name:String)->XCUIElement? {
            let predicate=NSPredicate(format:"label CONTAINS[c] %@",name)
            for host in [app!,documents] {
                let matches=host.descendants(matching:.any).matching(predicate).allElementsBoundByIndex
                if let item=matches.first(where:{$0.exists && $0.isHittable && $0.frame.height>8}) {return item}
            }
            return nil
        }
        func tapDirectory(_ label:String)->Bool {
            let predicate=NSPredicate(format:"label ==[c] %@ AND identifier != %@",label,"BackButton")
            for host in [app!,documents] {
                for query in [host.cells.matching(predicate),host.buttons.matching(predicate),host.otherElements.matching(predicate)] {
                    if let item=query.allElementsBoundByIndex.first(where:{$0.exists && $0.isHittable && $0.frame.height>15}) {
                        item.tap();return true
                    }
                }
            }
            return false
        }
        var enteredImports=false
        for _ in 0..<14 {
            if file("ProviderFixture.zip") != nil && file("EncryptFixture.zip") != nil {break}
            if !enteredImports && tapDirectory("Imports") {enteredImports=true;Thread.sleep(forTimeInterval:0.7);continue}
            if !enteredImports && tapDirectory("MAZEN-ST") {continue}
            if !enteredImports && tapDirectory("On My iPhone") {continue}
            if !enteredImports && tapDirectory("Browse") {continue}
            if !enteredImports && tapDirectory("Locations") {continue}
            Thread.sleep(forTimeInterval:0.6)
        }
        guard file("ProviderFixture.zip") != nil && file("EncryptFixture.zip") != nil else {
            let attachment=XCTAttachment(string:app.debugDescription+"\nDocuments App:\n"+documents.debugDescription)
            attachment.name="Multiple ZIP picker did not expose both fixtures";attachment.lifetime = .keepAlways;add(attachment)
            XCTFail("Files picker must expose both ZIPs under On My iPhone > MAZEN-ST > Imports")
            return
        }
        let select=documents.buttons["Select"]
        if select.exists && select.isHittable {select.tap()}
        else if app.buttons["Select"].exists && app.buttons["Select"].isHittable {app.buttons["Select"].tap()}
        guard let first=file("ProviderFixture.zip"),let second=file("EncryptFixture.zip") else {XCTFail("Both ZIP rows must remain visible for selection");return}
        first.tap();second.tap()
        let openPredicate=NSPredicate(format:"label ==[c] %@ OR label ==[c] %@ OR label ==[c] %@","Open","Add","Choose")
        var open:XCUIElement?
        for host in [app!,documents] {
            open=host.buttons.matching(openPredicate).allElementsBoundByIndex.first(where:{$0.exists && $0.isHittable && $0.isEnabled})
            if open != nil {break}
        }
        guard let open else {
            let attachment=XCTAttachment(string:app.debugDescription+"\nDocuments App:\n"+documents.debugDescription)
            attachment.name="Files multi-select confirmation missing";attachment.lifetime = .keepAlways;add(attachment)
            XCTFail("After selecting both ZIPs, the Files picker must expose an enabled Open/Add action")
            return
        }
        open.tap()
        dismissNoticeAndCheck("SARC0009")
        let secondImported=app.buttons["unified-slot-SARC0004"]
        scrollTo(secondImported)
        XCTAssertTrue(secondImported.waitForExistence(timeout:15),"The second selected ZIP must also be imported")
    }
    func testTransferToNativeEncryptionQueueAndTrashRestore() {
        let local=app.buttons["unified-import-local"]
        XCTAssertTrue(local.waitForExistence(timeout:20));local.tap()
        let entry=app.buttons["local-zip-EncryptFixture.zip"]
        XCTAssertTrue(entry.waitForExistence(timeout:20));entry.tap()
        app.buttons["local-zip-confirm"].tap()
        dismissNoticeAndCheck("SARC0005",expectedFiles:33)
        let queue=app.buttons["smart-queue-EncryptFixture.zip"]
        scrollTo(queue)
        XCTAssertTrue(queue.waitForExistence(timeout:15));queue.tap()
        let confirm=app.buttons["smart-encryption-confirm"]
        XCTAssertTrue(confirm.waitForExistence(timeout:35))
        XCTAssertTrue(confirm.isEnabled,"Same original owner must make a valid target without requiring another sign-in")
        confirm.tap()
        let count=app.descendants(matching:.any).matching(identifier:"native-queue-count").firstMatch
        for _ in 0..<12 {
            if count.waitForExistence(timeout:3) {break}
            app.swipeUp()
        }
        XCTAssertTrue(count.waitForExistence(timeout:15),"Must navigate to existing native encryption queue")
        let six=NSPredicate(format:"value == %@", "6")
        XCTAssertEqual(XCTWaiter.wait(for:[XCTNSPredicateExpectation(predicate:six,object:count)],timeout:15),.completed,
                       "All six complete save roots queued, no network job submitted")
        let smart=app.tabBars.buttons.matching(NSPredicate(format:"label CONTAINS[c] %@ OR label CONTAINS %@", "My saves","تخزيناتي")).firstMatch
        XCTAssertTrue(smart.waitForExistence(timeout:10));smart.tap()
        let remove=app.buttons["smart-remove-EncryptFixture.zip"]
        scrollTo(remove)
        XCTAssertTrue(remove.waitForExistence(timeout:15));remove.tap()
        // iOS 26 SwiftUI mirrors the accessible destructive button inside its parent.
        // Scope to the actual confirmation sheet and require its visible, enabled control.
        let sheet=app.sheets.matching(NSPredicate(format:"label == %@ OR label == %@", "Move this archive to Trash?","حذف التخزينة من تخزيناتي؟")).firstMatch
        XCTAssertTrue(sheet.waitForExistence(timeout:10),"The real Trash confirmation must be displayed")
        let matches=sheet.buttons.matching(identifier:"smart-confirm-trash")
        let candidates=matches.allElementsBoundByIndex.filter { $0.exists && $0.isHittable && $0.isEnabled }
        guard let delete=candidates.last else {
            XCTFail("No hittable confirmation button in the active Trash sheet")
            return
        }
        delete.tap()
        let trash=app.buttons["smart-trash"]
        scrollTo(trash,direction:false)
        XCTAssertTrue(trash.waitForExistence(timeout:20));trash.tap()
        let restore=app.buttons["smart-restore-EncryptFixture.zip"]
        XCTAssertTrue(restore.waitForExistence(timeout:20));restore.tap()
        XCTAssertEqual(XCTWaiter.wait(for:[XCTNSPredicateExpectation(predicate:NSPredicate(format:"exists == false"),object:restore)],timeout:15),.completed)
    }

}
