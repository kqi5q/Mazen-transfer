import Foundation
import XCTest
@testable import GarlicCore

final class SmartSaveDoctorTests: XCTestCase {
    private func scratch() throws -> URL {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }
    private func jsav(_ number: Int) -> Data {
        let payload = Data("{\"value\":\(number)}".utf8)
        let lead = Data("{\"CodeSaveBlocks\":[\r\n".utf8)
        let offset = 16 + 20 + 8 + lead.count
        var result = Data("JSAV".utf8)
        func put(_ n: Int) { result.append(contentsOf: (0..<4).map { UInt8(truncatingIfNeeded: n >> (8 * $0)) }) }
        [3, 1, 0, 0x11, 1, 0, offset, payload.count].forEach(put)
        result += Data(repeating: 0, count: 8)
        result += lead; result += payload
        result += Data("]\r\n}".utf8)
        result += Data(repeating: 0, count: (16 - result.count % 16) % 16)
        return result
    }
    private func sfo(_ owner: [UInt8] = [1,2,3,4,5,6,7,8]) -> Data {
        precondition(owner.count == 8)
        var data = Data([0,80,83,70])
        func le(_ v: Int, _ n: Int) { data.append(contentsOf: (0..<n).map { UInt8(truncatingIfNeeded: v >> (8 * $0)) }) }
        le(0x101,4); le(36,4); le(48,4); le(1,4)
        le(0,2); le(4,2); le(8,4); le(8,4); le(0,4)
        data += Data("ACCOUNT_ID".utf8); data += Data([0,0]); data += Data(owner)
        return data
    }
    private func complete(_ prefix: String = "slot/", owner: [UInt8] = [1,2,3,4,5,6,7,8], sarc: Bool = true) -> [(String,Data)] {
        var entries: [(String,Data)] = [
            (prefix + "chives.json", Data("{}".utf8)),
            (prefix + "sce_sys/param.sfo", sfo(owner)),
            (prefix + "sce_sys/keystone", Data(repeating: 10,count: 96)),
            (prefix + "Player", Data([1,2,3])),
            (prefix + "memory.dat", Data([5,6,7]))
        ]
        if sarc { entries.append((prefix + "SARC0007", jsav(7))) }
        return entries
    }
    private func zip(_ entries: [(String,Data)], at file: URL) throws {
        let bytes = try SaveOwner.storedZIP(entries.map { .init(name: $0.0, bytes: $0.1) }, limit: 1024 * 1024)
        try bytes.write(to: file)
    }
    private func status(_ report: SmartSaveDoctorReport, _ id: String) -> SmartSaveDoctorStatus? {
        report.checks.first(where: { $0.id == id })?.status
    }
    private func snapshot(_ dir: URL) throws -> [String: String] {
        var result = [String:String]()
        let keys: [URLResourceKey] = [.isDirectoryKey]
        guard let e = FileManager.default.enumerator(at: dir, includingPropertiesForKeys: keys) else { throw NSError(domain: "fixtures", code: 1) }
        for case let url as URL in e {
            if try url.resourceValues(forKeys: Set(keys)).isDirectory != true {
                result[url.path] = SmartSaveManager.sha256(try Data(contentsOf: url))
            }
        }
        return result
    }

    func testCompleteEditedZIPDoctorIsReadOnly() async throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let store = temp.appendingPathComponent("store")
        let manager = try SmartSaveManager(root: store)
        let source = temp.appendingPathComponent("complete.zip")
        try zip(complete(), at: source)
        let imported = try await manager.importFiles([source])
        let archive = try XCTUnwrap(imported.first)
        let edited = try await manager.replace(archive.slots[0], data: jsav(22))
        let before = try snapshot(store)
        let report = try await manager.inspectSave(edited.id, expectedRevision: edited.revision)
        XCTAssertEqual(report.revision, edited.revision)
        XCTAssertEqual(report.fileCount, 6)
        XCTAssertEqual(report.supportedSARCCount, 1)
        XCTAssertEqual(report.saveRootCount, 1)
        XCTAssertEqual(report.ownerCount, 1)
        XCTAssertTrue(report.canEdit); XCTAssertTrue(report.canExport); XCTAssertTrue(report.canQueueEncryption)
        XCTAssertTrue(report.checks.allSatisfy { $0.status == .passed })
        XCTAssertFalse(report.checks.contains { $0.detail.contains("0102030405060708") })
        XCTAssertEqual(try snapshot(store), before, "Inspection must not create a new revision or write any archive")
        let archived = try await manager.archives()
        XCTAssertEqual(archived.first?.revision, edited.revision)
    }

    func testRawSARCDoctorAllowsLocalEditingButNotNativeHandoff() async throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let manager = try SmartSaveManager(root: temp.appendingPathComponent("store"))
        let source = temp.appendingPathComponent("SARC0007")
        try jsav(7).write(to: source)
        let imported = try await manager.importFiles([source])
        let archive = try XCTUnwrap(imported.first)
        let report = try await manager.inspectSave(archive.id)
        XCTAssertTrue(report.canEdit); XCTAssertTrue(report.canExport)
        XCTAssertFalse(report.canQueueEncryption)
        XCTAssertEqual(status(report, "metadata"), .blocked)
        XCTAssertEqual(status(report, "nativeInput"), .notChecked)
        XCTAssertEqual(status(report, "zip"), .passed)
    }

    func testMissingMetadataAndMalformedOwnerBlockOnlyEncryption() async throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let manager = try SmartSaveManager(root: temp.appendingPathComponent("store"))
        let missing = temp.appendingPathComponent("missing.zip")
        try zip(complete().filter { !$0.0.hasSuffix("chives.json") }, at: missing)
        let malformed = temp.appendingPathComponent("owner.zip")
        try zip(complete(owner: Array(repeating: 0, count: 8)), at: malformed)
        let imported = try await manager.importFiles([missing, malformed])
        let first = try await manager.inspectSave(imported[0].id)
        XCTAssertTrue(first.canEdit); XCTAssertTrue(first.canExport); XCTAssertFalse(first.canQueueEncryption)
        XCTAssertEqual(status(first, "metadata"), .blocked)
        XCTAssertTrue(first.checks.first(where: { $0.id == "metadata" })?.detail.contains("chives.json") == true)
        let second = try await manager.inspectSave(imported[1].id)
        XCTAssertTrue(second.canEdit); XCTAssertTrue(second.canExport); XCTAssertFalse(second.canQueueEncryption)
        XCTAssertEqual(status(second, "metadata"), .passed)
        XCTAssertEqual(status(second, "owner"), .blocked)
    }

    func testCompanionTamperingAndOriginalZIPDamageFailClosed() async throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let store = temp.appendingPathComponent("store")
        let manager = try SmartSaveManager(root: store)
        let source = temp.appendingPathComponent("source.zip")
        try zip(complete(), at: source)
        let imports = try await manager.importFiles([source, source])
        let first = imports[0], second = imports[1]
        let object = store.appendingPathComponent(first.id.uuidString).appendingPathComponent("objects")
            .appendingPathComponent(SmartSaveManager.sha256(Data([1,2,3])))
        try Data([9,9,9]).write(to: object)
        let corrupted = try await manager.inspectSave(first.id)
        XCTAssertEqual(status(corrupted, "integrity"), .blocked)
        XCTAssertEqual(status(corrupted, "zip"), .notChecked)
        XCTAssertFalse(corrupted.canEdit); XCTAssertFalse(corrupted.canExport); XCTAssertFalse(corrupted.canQueueEncryption)
        let edited = try await manager.replace(second.slots[0], data: jsav(81))
        let original = store.appendingPathComponent(second.id.uuidString).appendingPathComponent("original.zip")
        var bytes = try Data(contentsOf: original); bytes[bytes.startIndex] ^= 1; try bytes.write(to: original)
        let damaged = try await manager.inspectSave(edited.id)
        XCTAssertEqual(status(damaged, "integrity"), .passed)
        XCTAssertEqual(status(damaged, "original"), .blocked)
        XCTAssertFalse(damaged.canQueueEncryption)
    }

    func testAmbiguousRootsAndMixedOwnersAndUneditableCompanion() async throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let manager = try SmartSaveManager(root: temp.appendingPathComponent("store"))
        let nested = temp.appendingPathComponent("nested.zip")
        try zip(complete("slot/") + complete("slot/sub/"), at: nested)
        let multi = temp.appendingPathComponent("multi.zip")
        try zip(complete("one/") + complete("two/", owner: [8,7,6,5,4,3,2,1]), at: multi)
        let companion = temp.appendingPathComponent("companion.zip")
        try zip(complete("profile/", sarc: false), at: companion)
        let imported = try await manager.importFiles([nested, multi, companion])
        let a = try await manager.inspectSave(imported[0].id)
        XCTAssertEqual(status(a, "metadata"), .blocked)
        XCTAssertFalse(a.canQueueEncryption)
        let b = try await manager.inspectSave(imported[1].id)
        XCTAssertEqual(b.ownerCount, 2)
        XCTAssertEqual(b.saveRootCount, 2)
        XCTAssertEqual(status(b, "owner"), .warning)
        XCTAssertTrue(b.canQueueEncryption)
        let c = try await manager.inspectSave(imported[2].id)
        XCTAssertEqual(status(c, "sarc"), .warning)
        XCTAssertEqual(c.supportedSARCCount, 0)
        XCTAssertFalse(c.canEdit); XCTAssertTrue(c.canQueueEncryption)
    }

    func testBadSARCAndStaleRevisionAndTrashDoNotPass() async throws {
        let temp = try scratch(); defer { try? FileManager.default.removeItem(at: temp) }
        let manager = try SmartSaveManager(root: temp.appendingPathComponent("store"))
        let bad = temp.appendingPathComponent("bad.zip")
        try zip(complete() + [("slot/SARC0001", Data("not JSAV".utf8))], at: bad)
        let good = temp.appendingPathComponent("good.zip")
        try zip(complete(), at: good)
        let imports = try await manager.importFiles([bad,good])
        let report = try await manager.inspectSave(imports[0].id)
        XCTAssertEqual(status(report, "integrity"), .passed)
        XCTAssertEqual(status(report, "sarc"), .blocked)
        XCTAssertFalse(report.canExport); XCTAssertFalse(report.canQueueEncryption)
        let edited = try await manager.replace(imports[1].slots[0], data: jsav(30))
        let stale = try await manager.inspectSave(edited.id, expectedRevision: 0)
        XCTAssertEqual(status(stale, "revision"), .blocked)
        XCTAssertFalse(stale.canEdit); XCTAssertFalse(stale.canQueueEncryption)
        try await manager.moveToTrash(edited.id)
        let trashed = try await manager.inspectSave(edited.id)
        XCTAssertEqual(status(trashed, "revision"), .blocked)
        XCTAssertFalse(trashed.canQueueEncryption)
    }
}
