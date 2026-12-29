import XCTest
final class StudioUITests:XCTestCase {
    func testChooseCompanionAndPersistAcrossRelaunch() throws {
        let app=XCUIApplication()
        app.launch()
        let settings=app.buttons["studio-tab-settings"]
        XCTAssertTrue(settings.waitForExistence(timeout:15));settings.tap()
        let studio=app.buttons["studio-settings"]
        XCTAssertTrue(studio.waitForExistence(timeout:10));studio.tap()
        let icon=app.switches["studio-icon"]
        XCTAssertTrue(icon.waitForExistence(timeout:10))
        if icon.value as? String == "1" {icon.tap()} // avoid system confirmation; real alternate metadata is independently verified
        let nova=app.buttons["studio-mascot-4"]
        XCTAssertTrue(nova.waitForExistence(timeout:10));nova.tap()
        XCTAssertTrue(nova.isSelected)
        let home=app.buttons["studio-tab-home"]
        XCTAssertTrue(home.waitForExistence(timeout:10));home.tap()
        XCTAssertTrue(app.buttons["studio-hero"].waitForExistence(timeout:10))
        XCTAssertTrue(app.buttons["studio-hero"].label.uppercased().contains("NOVA"))
        let smart=app.buttons["studio-tab-smart"]
        XCTAssertTrue(smart.waitForExistence(timeout:10));smart.tap()
        XCTAssertTrue(app.buttons["unified-import-file"].waitForExistence(timeout:10))
        app.terminate();app.launch()
        XCTAssertTrue(app.buttons["studio-tab-home"].waitForExistence(timeout:15))
        app.buttons["studio-tab-home"].tap()
        XCTAssertTrue(app.buttons["studio-hero"].waitForExistence(timeout:10))
        XCTAssertTrue(app.buttons["studio-hero"].label.uppercased().contains("NOVA"))
        app.buttons["studio-tab-settings"].tap()
        if app.buttons["studio-settings"].exists {app.buttons["studio-settings"].tap()}
        let enabled=app.switches["studio-enable"]
        XCTAssertTrue(enabled.waitForExistence(timeout:10))
        enabled.tap()
        XCTAssertTrue(app.tabBars.firstMatch.waitForExistence(timeout:10))
        // Restore the preview default for the unrelated original import tests.
        enabled.tap()
    }
}
