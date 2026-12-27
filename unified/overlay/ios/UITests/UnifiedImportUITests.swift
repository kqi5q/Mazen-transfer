import XCTest

final class UnifiedImportUITests:XCTestCase {
    private var app:XCUIApplication!
    override func setUp() {
        continueAfterFailure=false
        app=XCUIApplication()
        app.launchArguments=["--mazen-import-ui-test"]
        app.launch()
    }
    private func dismissNoticeAndCheck(_ slot:String) {
        let notice=app.alerts.firstMatch
        XCTAssertTrue(notice.waitForExistence(timeout:45),"Import must report an outcome")
        notice.buttons.firstMatch.tap()
        let row=app.buttons["unified-slot-"+slot]
        // The result is lower in the list; locate the actual row using a bounded scroll.
        for _ in 0..<10 {
            if row.exists {break}
            app.swipeUp()
        }
        XCTAssertTrue(row.waitForExistence(timeout:15),"Expected the real imported editable SARC, not only a success label.")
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
        dismissNoticeAndCheck("SARC0008")
    }
    func testSingleSystemPickerImportsZIP() {
        let button=app.buttons["unified-import-file"]
        XCTAssertTrue(button.waitForExistence(timeout:20))
        button.tap()
        let predicate=NSPredicate(format:"label CONTAINS[c] %@", "ProviderFixture")
        let host=app.descendants(matching:.any).matching(predicate).firstMatch
        let file:XCUIElement
        if host.waitForExistence(timeout:25) {file=host}
        else {
            let documents=XCUIApplication(bundleIdentifier:"com.apple.DocumentsApp")
            file=documents.descendants(matching:.any).matching(predicate).firstMatch
        }
        XCTAssertTrue(file.waitForExistence(timeout:15),"Single-file document picker must expose the simulator fixture")
        file.tap()
        dismissNoticeAndCheck("SARC0009")
    }
    func testTransferToNativeEncryptionQueueAndTrashRestore() {
        let local=app.buttons["unified-import-local"]
        XCTAssertTrue(local.waitForExistence(timeout:20));local.tap()
        let entry=app.buttons["local-zip-EncryptFixture.zip"]
        XCTAssertTrue(entry.waitForExistence(timeout:20));entry.tap()
        app.buttons["local-zip-confirm"].tap()
        dismissNoticeAndCheck("SARC0005")
        let queue=app.buttons["smart-queue-EncryptFixture.zip"]
        for _ in 0..<12 {if queue.exists && queue.isHittable {break};app.swipeUp()}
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
        XCTAssertTrue(count.label.contains("6"),"All six complete save roots queued, no network job submitted")
        let smart=app.tabBars.buttons.matching(NSPredicate(format:"label CONTAINS[c] %@ OR label CONTAINS %@", "My saves","تخزيناتي")).firstMatch
        XCTAssertTrue(smart.waitForExistence(timeout:10));smart.tap()
        let remove=app.buttons["smart-remove-EncryptFixture.zip"]
        for _ in 0..<12 {if remove.exists && remove.isHittable {break};app.swipeUp()}
        XCTAssertTrue(remove.waitForExistence(timeout:15));remove.tap()
        let delete=app.buttons["smart-confirm-trash"]
        XCTAssertTrue(delete.waitForExistence(timeout:10));delete.tap()
        let trash=app.buttons["smart-trash"]
        for _ in 0..<12 {if trash.exists && trash.isHittable {break};app.swipeDown()}
        XCTAssertTrue(trash.waitForExistence(timeout:20));trash.tap()
        let restore=app.buttons["smart-restore-EncryptFixture.zip"]
        XCTAssertTrue(restore.waitForExistence(timeout:20));restore.tap()
        XCTAssertEqual(XCTWaiter.wait(for:[XCTNSPredicateExpectation(predicate:NSPredicate(format:"exists == false"),object:restore)],timeout:15),.completed)
    }

}
