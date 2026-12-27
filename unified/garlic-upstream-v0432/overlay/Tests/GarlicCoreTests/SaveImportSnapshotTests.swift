import Foundation
import XCTest
@testable import GarlicCore

final class SaveImportSnapshotTests: XCTestCase {
    private func scratch() throws -> URL {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory:true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories:true)
        return dir
    }
    func testIndependentCopyRetainsNameAndCleansStaging() throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let input = temp.appendingPathComponent("SARC0007.zip")
        let original = Data([1,2,3,4])
        try original.write(to: input)
        let copied = try SaveImportSnapshot.withSnapshot(input, limit:64, temporaryRoot:temp) { snapshot in
            XCTAssertNotEqual(snapshot, input)
            XCTAssertEqual(snapshot.lastPathComponent, input.lastPathComponent)
            XCTAssertEqual(try Data(contentsOf: snapshot), original)
            try Data([8,9,0,1]).write(to: input)
            return try Data(contentsOf: snapshot)
        }
        XCTAssertEqual(copied, original)
        XCTAssertEqual(try Data(contentsOf: input), Data([8,9,0,1]))
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: temp.path), [input.lastPathComponent])
    }

    func testBadInputsRejectedAndOriginalsRetained() throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let real = temp.appendingPathComponent("real")
        try Data([1,2,3]).write(to:real)
        let link = temp.appendingPathComponent("symlink")
        try FileManager.default.createSymbolicLink(at:link,withDestinationURL:real)
        let empty = temp.appendingPathComponent("empty")
        try Data().write(to:empty)
        let folder = temp.appendingPathComponent("folder", isDirectory:true)
        try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:false)
        for (file,limit) in [(link,16),(empty,16),(folder,16),(real,2)] {
            XCTAssertThrowsError(try SaveImportSnapshot.withSnapshot(file,limit:limit,temporaryRoot:temp) { _ in
                XCTFail("Rejected input must not reach parser")
            })
        }
        XCTAssertEqual(try Data(contentsOf:real),Data([1,2,3]))
        XCTAssertEqual(Set(try FileManager.default.contentsOfDirectory(atPath:temp.path)),Set(["real","symlink","empty","folder"]))
    }

    func testCleanupAfterParserFailure() throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at:temp) }
        let input = temp.appendingPathComponent("save.zip")
        try Data([1]).write(to:input)
        XCTAssertThrowsError(try SaveImportSnapshot.withSnapshot(input,limit:16,temporaryRoot:temp) { _ throws -> Void in
            throw WorkerError.invalid("synthetic parse failure")
        })
        XCTAssertEqual(try Data(contentsOf:input),Data([1]))
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath:temp.path),["save.zip"])
    }
}
