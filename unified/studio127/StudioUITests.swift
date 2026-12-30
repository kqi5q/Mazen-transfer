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
        XCTAssertEqual(enabled.value as? String,"1")
        enabled.tap()
        // The preference must take effect, custom navigation must disappear,
        // and the original native navigation must actually reach My saves.
        let customGone=NSPredicate(format:"exists == false")
        let custom=app.buttons["studio-tab-home"]
        let disappeared=XCTNSPredicateExpectation(predicate:customGone,object:custom)
        XCTAssertEqual(XCTWaiter.wait(for:[disappeared],timeout:15),.completed)
        let native=app.tabBars.firstMatch
        XCTAssertTrue(native.waitForExistence(timeout:15),app.debugDescription)
        let nativeSmart=native.buttons.matching(NSPredicate(format:"label CONTAINS[c] %@ OR label CONTAINS %@", "My saves","تخزيناتي")).firstMatch
        XCTAssertTrue(nativeSmart.waitForExistence(timeout:10))
        nativeSmart.tap()
        XCTAssertTrue(app.buttons["unified-import-file"].waitForExistence(timeout:10))
        // Verify original navigation survives a restart, then re-enable the companion.
        app.terminate();app.launch()
        XCTAssertTrue(app.tabBars.firstMatch.waitForExistence(timeout:15))
        let nativeSettings=app.tabBars.buttons.matching(NSPredicate(format:"label CONTAINS[c] %@ OR label CONTAINS %@", "Settings","الإعدادات")).firstMatch
        XCTAssertTrue(nativeSettings.waitForExistence(timeout:10));nativeSettings.tap()
        if app.buttons["studio-settings"].exists {app.buttons["studio-settings"].tap()}
        let toggle=app.switches["studio-enable"]
        XCTAssertTrue(toggle.waitForExistence(timeout:10))
        XCTAssertEqual(toggle.value as? String,"0");toggle.tap()
        XCTAssertTrue(app.buttons["studio-tab-home"].waitForExistence(timeout:15))
        app.buttons["studio-tab-home"].tap()
        XCTAssertTrue(app.buttons["studio-hero"].waitForExistence(timeout:10))
        XCTAssertTrue(app.buttons["studio-hero"].label.uppercased().contains("NOVA"))
    }
    func testClimbNavigationDoesNotBlockTaps() throws {
        let app=XCUIApplication(); app.launch()
        let home=app.buttons["studio-tab-home"]
        let smart=app.buttons["studio-tab-smart"]
        let activity=app.buttons["studio-tab-activity"]
        XCTAssertTrue(home.waitForExistence(timeout:15))
        home.tap()
        XCTAssertTrue(home.isSelected)
        smart.tap()
        XCTAssertTrue(smart.isSelected)
        XCTAssertTrue(app.buttons["unified-import-file"].waitForExistence(timeout:10))
        let snap=XCTAttachment(screenshot:app.screenshot())
        snap.name="companion-grip-my-saves";snap.lifetime = .keepAlways;add(snap)
        activity.tap()
        XCTAssertTrue(activity.isSelected)
        smart.tap()
        XCTAssertTrue(smart.isSelected)
        XCTAssertTrue(app.buttons["unified-import-file"].waitForExistence(timeout:10))
        home.tap()
        XCTAssertTrue(home.isSelected)
        XCTAssertTrue(app.buttons["studio-hero"].waitForExistence(timeout:10))
    }
}
