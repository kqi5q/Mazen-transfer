import Foundation
import XCTest
@testable import GarlicCore

final class SmartCopyOriginalTests:XCTestCase {
    // Minimal synthetic structurally valid JSAV. No actual game save or identifiers.
    private func fixture(_ n:Int)->Data {
        let json=Data("{\"value\":\(n)}".utf8)
        var data=Data("JSAV".utf8)
        func put(_ x:Int){ data.append(contentsOf:(0..<4).map{UInt8(truncatingIfNeeded:x>>($0*8))}) }
        [3,1,0,0x1111,1,0,36,json.count].forEach(put)
        data+=json
        data+=Data("]\r\n}".utf8)
        return data
    }
    func testCopyOriginalIsExactAndCurrentIsIndependent() async throws {
        let folder=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
        defer {try? FileManager.default.removeItem(at:folder)}
        let manager=try SmartSaveManager(root:folder.appendingPathComponent("archive",isDirectory:true))
        let path=folder.appendingPathComponent("SARC0007")
        let original=fixture(1), changed=fixture(2)
        try original.write(to:path)
        let archives=try await manager.importFiles([path])
        let before=try XCTUnwrap(archives.first?.slots.first)
        let readOriginal=try await manager.originalData(for:before)
        XCTAssertEqual(readOriginal,original)
        let revision=try await manager.replace(before,data:changed)
        let current=try XCTUnwrap(revision.slots.first)
        let oldBytes=try await manager.originalData(for:current)
        XCTAssertEqual(oldBytes,original)
        let working=try await manager.workingFile(for:current)
        XCTAssertEqual(try Data(contentsOf:working),changed)
        XCTAssertEqual(try Data(contentsOf:path),original)
        try await manager.discardWorkingFile(working)
        do { _=try await manager.originalData(for:before); XCTFail("Stale revision accepted") }
        catch { }
    }
}
