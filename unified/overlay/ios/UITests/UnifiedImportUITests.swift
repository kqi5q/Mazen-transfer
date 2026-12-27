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
}
