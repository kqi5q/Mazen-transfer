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
        func visible(_ predicate:NSPredicate)->XCUIElement? {
            guard let launchedApp = app else { return nil }
            for host in [launchedApp, documents] {
                let match=host.descendants(matching:.any).matching(predicate).firstMatch
                if match.exists && match.isHittable {return match}
            }
            return nil
        }
        func tapLabel(_ label:String) -> Bool {
            let p=NSPredicate(format:"label ==[c] %@",label)
            if let element=visible(p) {element.tap();return true}
            return false
        }
        // On iOS 26 the document provider may open Browse/Recents instead
        // of honoring directoryURL. Navigate the actual Files UI, not a fake picker.
        for _ in 0..<24 {
            if visible(predicate) != nil {break}
            if tapLabel("Imports") {continue}
            if tapLabel("MAZEN-ST") {continue}
            if tapLabel("On My iPhone") {continue}
            // Tapping the selected Browse tab can return it to Locations.
            if tapLabel("Browse") {continue}
            if tapLabel("Locations") {continue}
            Thread.sleep(forTimeInterval:0.5)
        }
        guard let file=visible(predicate) else {
            XCTFail("Single-file document picker did not expose the fixture via Files > On My iPhone > MAZEN-ST > Imports")
            return
        }
        file.tap()
        dismissNoticeAndCheck("SARC0009")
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
