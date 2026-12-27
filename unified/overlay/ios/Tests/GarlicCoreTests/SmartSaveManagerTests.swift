import Foundation
import XCTest
@testable import GarlicCore

final class SmartSaveManagerTests: XCTestCase {
    private func scratch() throws -> URL {
        let p = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: p, withIntermediateDirectories: true)
        return p
    }
    // Synthetic JSAV, same section-table and framing as Save Garage fixtures.
    // No game data, player save, encryption key or real account is used.
    private func jsav(_ n: Int) -> Data {
        let first = Data("{\"value\":\(n)}".utf8)
        let second = Data("{\"test\":true}".utf8)
        let lead = Data("{\"CodeSaveBlocks\":[\r\n".utf8)
        let between = Data("],\r\n\"ScriptSaveBlocks\":[\r\n".utf8)
        let firstOffset = 16 + 2 * 20 + 8 + lead.count
        let secondOffset = firstOffset + first.count + between.count
        var result = Data("JSAV".utf8)
        func add(_ n: Int) {
            result.append(contentsOf: (0..<4).map { UInt8(truncatingIfNeeded: n >> (8 * $0)) })
        }
        [3,1,1].forEach(add)
        [0x1111,1,0,firstOffset,first.count,0x2222,1,0,secondOffset,second.count].forEach(add)
        result += Data(repeating: 0, count: 8)
        result += lead; result += first; result += between; result += second
        result += Data("]\r\n}".utf8)
        result += Data(repeating: 0, count: (16 - result.count % 16) % 16)
        return result
    }
    private func writeZIP(_ entries: [(String, Data)], to url: URL) throws -> Data {
        let zip = try SaveOwner.storedZIP(entries.map { .init(name: $0.0, bytes: $0.1) }, limit: 1024 * 1024)
        try zip.write(to: url)
        return zip
    }
    private func unpack(_ data: Data) throws -> [String: Data] {
        var result: [String: Data] = [:]
        try SaveOwner.visitArchiveFiles(data) { name, value in
            XCTAssertNil(result[name]); result[name] = value
        }
        return result
    }

    func testProviderZIPWithoutFilenameExtension() async throws {
        let tmp=try scratch()
        defer{try? FileManager.default.removeItem(at:tmp)}
        let manager=try SmartSaveManager(root:tmp.appendingPathComponent("store"))
        let url=tmp.appendingPathComponent("ProviderFile")
        let original=try writeZIP([("sdimg_SAVEDATASARC0007/SARC0007",jsav(7)),("other/Player",Data([7]))],to:url)
        let archives=try await manager.importFiles([url])
        XCTAssertEqual(archives.count,1)
        XCTAssertEqual(archives[0].kind,.zip)
        XCTAssertEqual(archives[0].slots.first?.name,"SARC0007")
        XCTAssertEqual(archives[0].fileCount,2)
        XCTAssertEqual(try Data(contentsOf:url),original)
    }
    func testSixArchivesThirtyThreeFilesAndExactTargetReplacement() async throws {
        let tmp = try scratch()
        defer { try? FileManager.default.removeItem(at: tmp) }
        let manager = try SmartSaveManager(root: tmp.appendingPathComponent("store"))
        let first: [(String, Data)] = [
            ("nested/a/SARC0007", jsav(1)),
            ("nested/b/SARC0001", jsav(2)),
            ("nested/c/SARC0007", jsav(3)), // same basename, different identity
            ("nested/a/Player", Data([1])),
            ("nested/a/SettingsProfileSettings", Data([2])),
            ("nested/a/memory.dat", Data([3])), // accompanying file, not a JSAV
            ("nested/b/misc.dat", Data([4])),
            ("nested/b/sce_sys/keystone", Data([5])),
            ("nested/empty/", Data())
        ]
        var urls: [URL] = [], originalZIPs: [Data] = []
        for i in 0..<6 {
            let url = tmp.appendingPathComponent("source-\(i).zip")
            let entries: [(String, Data)]
            if i == 0 { entries = first }
            else if i == 5 {
                // A Player/settings-only archive must not abort the batch.
                entries = (0..<5).map { ("companion/file\($0)", Data([UInt8($0)])) }
            } else {
                entries = [("nested/a/SARC0007", jsav(i + 10))] +
                    (0..<4).map { ("nested/a/file\($0)", Data([UInt8(i), UInt8($0)])) }
            }
            originalZIPs.append(try writeZIP(entries, to: url)); urls.append(url)
        }
        let imported = try await manager.importFiles(urls)
        XCTAssertEqual(imported.count, 6)
        XCTAssertEqual(imported.map(\.fileCount).reduce(0,+), 33)
        XCTAssertEqual(imported[5].slots.count, 0)
        XCTAssertEqual(imported[0].slots.count, 3)
        let a = try XCTUnwrap(imported[0].slots.first { $0.relativePath == "nested/a/SARC0007" })
        let b = try XCTUnwrap(imported[0].slots.first { $0.name == "SARC0001" })
        let c = try XCTUnwrap(imported[0].slots.first { $0.relativePath == "nested/c/SARC0007" })
        XCTAssertNotEqual(a.id, c.id)
        XCTAssertNotEqual(a.id, imported[1].slots[0].id)
        let file = try await manager.workingFile(for: a)
        XCTAssertEqual(try Data(contentsOf: file), jsav(1))
        try jsav(20).write(to: file)
        let reopenedUntouched = try await manager.workingFile(for: a)
        XCTAssertEqual(try Data(contentsOf: reopenedUntouched), jsav(1))
        let edited = try await manager.replace(a, with: file)
        XCTAssertEqual(edited.changedPaths, [a.relativePath])
        let out = tmp.appendingPathComponent("edited-first.zip")
        _ = try await manager.exportArchive(edited.id, to: out)
        let originalFiles = try unpack(originalZIPs[0])
        let editedFiles = try unpack(Data(contentsOf: out))
        XCTAssertEqual(Set(editedFiles.keys), Set(originalFiles.keys))
        for (path, bytes) in originalFiles {
            XCTAssertEqual(editedFiles[path], path == a.relativePath ? jsav(20) : bytes)
            if path != a.relativePath {
                XCTAssertEqual(SmartSaveManager.sha256(editedFiles[path]!), SmartSaveManager.sha256(bytes))
            }
        }
        // All other archive bytes are exactly original, not merely equivalent.
        for i in 1..<6 {
            let output = tmp.appendingPathComponent("unchanged-\(i).zip")
            _ = try await manager.exportArchive(imported[i].id, to: output)
            XCTAssertEqual(try Data(contentsOf: output), originalZIPs[i])
            XCTAssertEqual(try Data(contentsOf: urls[i]), originalZIPs[i])
        }
        // Atomically replace two targets using one revision, not stale IDs.
        let newA = try XCTUnwrap(edited.slots.first { $0.id == a.id })
        let newB = try XCTUnwrap(edited.slots.first { $0.id == b.id })
        let both = try await manager.replace([
            .init(slot: newA, data: jsav(30)),
            .init(slot: newB, data: jsav(40))
        ])
        XCTAssertEqual(Set(both.changedPaths), Set([a.relativePath, b.relativePath]))
        let bothOut = tmp.appendingPathComponent("both.zip")
        _ = try await manager.exportArchive(both.id, to: bothOut)
        let bothFiles = try unpack(Data(contentsOf: bothOut))
        XCTAssertEqual(bothFiles[a.relativePath], jsav(30))
        XCTAssertEqual(bothFiles[b.relativePath], jsav(40))
        XCTAssertEqual(bothFiles[c.relativePath], jsav(3))
        for (path, bytes) in originalFiles where path != a.relativePath && path != b.relativePath {
            XCTAssertEqual(bothFiles[path], bytes)
        }
        // Simulate app restart, reopen and restore without deleting revisions.
        let restarted = try SmartSaveManager(root: tmp.appendingPathComponent("store"))
        let verified = try await restarted.validateArchive(both.id)
        XCTAssertEqual(verified, both)
        let backups = try await restarted.backups(both.id)
        XCTAssertEqual(backups.map(\.revision), [0, 1, 2])
        let beforeRestore = tmp.appendingPathComponent("backup-revision-1.zip")
        _ = try await restarted.exportBackup(both.id, revision: 1, to: beforeRestore)
        XCTAssertEqual(try unpack(Data(contentsOf: beforeRestore)), editedFiles)
        let stillCurrent = try await restarted.validateArchive(both.id)
        XCTAssertEqual(stillCurrent.revision, both.revision)
        let restored = try await restarted.restore(both.id, revision: 0)
        XCTAssertEqual(restored.changedPaths, [])
        XCTAssertGreaterThan(restored.revision, both.revision)
        let restoredOut = tmp.appendingPathComponent("restored.zip")
        _ = try await restarted.exportArchive(restored.id, to: restoredOut)
        XCTAssertEqual(try Data(contentsOf: restoredOut), originalZIPs[0])
        XCTAssertEqual(try Data(contentsOf: urls[0]), originalZIPs[0])
        let retained = try await restarted.backups(both.id)
        XCTAssertEqual(retained.map(\.revision), [0,1,2,3])
    }

    func testFailedAtomicBatchAndCorruptionAreRejected() async throws {
        let tmp = try scratch()
        defer { try? FileManager.default.removeItem(at: tmp) }
        let manager = try SmartSaveManager(root: tmp.appendingPathComponent("store"))
        let input = tmp.appendingPathComponent("original.zip")
        _ = try writeZIP([("SARC0001", jsav(1)), ("SARC0007", jsav(7)), ("Player", Data([1,2,3]))], to: input)
        let imported = try await manager.importFiles([input])
        let archive = try XCTUnwrap(imported.first)
        let a = archive.slots[0], b = archive.slots[1]
        do {
            _ = try await manager.replace([.init(slot: a, data: jsav(30)), .init(slot: b, data: Data("not a save".utf8))])
            XCTFail("Invalid replacement should reject whole transaction")
        } catch {}
        let after = try await manager.validateArchive(archive.id)
        XCTAssertEqual(after, archive)
        do {
            _ = try await manager.replace([.init(slot: a, data: jsav(31)), .init(slot: a, data: jsav(32))])
            XCTFail("Duplicate target should be rejected")
        } catch {}
        do {
            _ = try await manager.replace(a, data: jsav(31), validate: { _ in throw WorkerError.invalid("editor rejected") })
            XCTFail("Editor validation error should be respected")
        } catch {}
        let newArchive = try await manager.replace(a, data: jsav(22))
        do {
            _ = try await manager.replace(a, data: jsav(33))
            XCTFail("Stale revision must not overwrite newer save")
        } catch {}
        let unchanged = try await manager.validateArchive(archive.id)
        XCTAssertEqual(unchanged, newArchive)
        // An interrupted writer's uncommitted manifest must not appear as a
        // backup even after a subsequent successful write.
        let dir = tmp.appendingPathComponent("store").appendingPathComponent(archive.id.uuidString)
        try Data("partial".utf8).write(to: dir.appendingPathComponent("revision-2.json"))
        let activeSlot = try XCTUnwrap(newArchive.slots.first { $0.id == a.id })
        let committed = try await manager.replace(activeSlot, data: jsav(34))
        XCTAssertEqual(committed.revision, 3)
        let history = try await manager.backups(archive.id)
        XCTAssertEqual(history.map(\.revision), [0,1,3])
        // Damage a companion object using the synthetic private test store.
        let object = dir.appendingPathComponent("objects").appendingPathComponent(SmartSaveManager.sha256(Data([1,2,3])))
        try Data([4,5,6]).write(to: object)
        do {
            _ = try await manager.exportArchive(archive.id, to: tmp.appendingPathComponent("bad.zip"))
            XCTFail("Corrupted content must block export")
        } catch {}
        XCTAssertFalse(FileManager.default.fileExists(atPath: tmp.appendingPathComponent("bad.zip").path))
    }

    func testRawAndFolderImportsAndEncryptionGuard() async throws {
        let tmp = try scratch()
        defer { try? FileManager.default.removeItem(at: tmp) }
        let manager = try SmartSaveManager(root: tmp.appendingPathComponent("store"))
        let raw = tmp.appendingPathComponent("SARC0007(20261226-190401)")
        try jsav(9).write(to: raw)
        let imported = try await manager.importFiles([raw])
        let archive = try XCTUnwrap(imported.first)
        XCTAssertEqual(archive.kind, .looseSave)
        XCTAssertEqual(archive.slots[0].name, raw.lastPathComponent)
        let rawExport = tmp.appendingPathComponent("raw.zip")
        _ = try await manager.exportArchive(archive.id, to: rawExport)
        XCTAssertEqual(try unpack(Data(contentsOf: rawExport)), [raw.lastPathComponent: jsav(9)])
        do {
            _ = try await manager.exportArchive(archive.id, to: tmp.appendingPathComponent("not-encryptable.zip"), forEncryption: true)
            XCTFail("A bare JSAV has no PS5 metadata")
        } catch {}
        let dir = tmp.appendingPathComponent("folder")
        try FileManager.default.createDirectory(at: dir.appendingPathComponent("nested/empty"), withIntermediateDirectories: true)
        try jsav(8).write(to: dir.appendingPathComponent("nested/SARC0020"))
        try Data([7]).write(to: dir.appendingPathComponent("Player"))
        let folderImported = try await manager.importFiles([dir])
        let folder = try XCTUnwrap(folderImported.first)
        XCTAssertEqual(folder.slots[0].relativePath, "nested/SARC0020")
        let export = tmp.appendingPathComponent("folder.zip")
        _ = try await manager.exportArchive(folder.id, to: export)
        XCTAssertEqual(try unpack(Data(contentsOf: export)), ["nested/SARC0020": jsav(8), "Player": Data([7])])
        // A file named as an editable slot but not containing valid JSAV
        // is rejected before any replacement can occur.
        let bad = tmp.appendingPathComponent("SARC0002")
        try Data("bad".utf8).write(to: bad)
        do { _ = try await manager.importFiles([raw, bad]); XCTFail("Batch should roll back on invalid input") } catch {}
        let all = try await manager.archives()
        XCTAssertEqual(all.count, 2)
    }

    private func sfo() -> Data {
        var d = Data([0,80,83,70])
        func le(_ v: Int, _ bytes: Int) {
            d.append(contentsOf: (0..<bytes).map { UInt8(truncatingIfNeeded: v >> ($0 * 8)) })
        }
        le(0x101,4); le(36,4); le(48,4); le(1,4)
        le(0,2); le(4,2); le(8,4); le(8,4); le(0,4)
        d += Data("ACCOUNT_ID".utf8); d += Data([0,0]); d += Data([1,2,3,4,5,6,7,8])
        return d
    }
    func testEncryptionHandoffUsesExistingNativeValidatorAndMakesBackup() async throws {
        let tmp = try scratch()
        defer { try? FileManager.default.removeItem(at: tmp) }
        let manager = try SmartSaveManager(root: tmp.appendingPathComponent("store"))
        let source = tmp.appendingPathComponent("complete.zip")
        let entries = [("slot/SARC0007", jsav(7)), ("slot/sce_sys/param.sfo", sfo()),
                       ("slot/sce_sys/keystone", Data(repeating: 10, count: 96)),
                       ("slot/chives.json", Data("{}".utf8)), ("slot/Player", Data([1,2])),
                       ("slot/memory.dat", Data([3]))]
        _ = try writeZIP(entries, to: source)
        let imported = try await manager.importFiles([source])
        let archive = try XCTUnwrap(imported.first)
        let modified = try await manager.replace(archive.slots[0], data: jsav(8))
        let target = tmp.appendingPathComponent("encrypt-me.zip")
        _ = try await manager.exportArchive(modified.id, to: target, forEncryption: true)
        let prepared = try Data(contentsOf: target)
        let validatedInputs = try SaveOwner.importDecryptedArchives(prepared, limit: WorkerClient.maxInput)
        XCTAssertEqual(validatedInputs.count, 1)
        let files = try unpack(prepared)
        XCTAssertEqual(files["slot/SARC0007"], jsav(8))
        XCTAssertEqual(files["slot/memory.dat"], Data([3]))
        let history = try await manager.backups(archive.id)
        XCTAssertEqual(history.last?.reason, "Before encryption")
        XCTAssertEqual(history.map(\.revision), [0,1,2])
        let incomplete = tmp.appendingPathComponent("incomplete.zip")
        _ = try writeZIP(entries.filter { $0.0 != "slot/chives.json" }, to: incomplete)
        let incompleteImport = try await manager.importFiles([incomplete])
        let i = try XCTUnwrap(incompleteImport.first)
        do {
            _ = try await manager.exportArchive(i.id, to: tmp.appendingPathComponent("incomplete-out.zip"), forEncryption: true)
            XCTFail("Missing metadata should prevent encryption")
        } catch {}
    }

    func testTrashAndRestoreKeepOriginalAndBackups() async throws {
        let tmp=try scratch()
        defer{try? FileManager.default.removeItem(at:tmp)}
        let manager=try SmartSaveManager(root:tmp.appendingPathComponent("store"))
        let source=tmp.appendingPathComponent("trash-fixture.zip")
        let original=try writeZIP([("slot/SARC0007",jsav(7)),("slot/sce_sys/param.sfo",sfo()),("slot/sce_sys/keystone",Data(repeating:1,count:96)),("slot/chives.json",Data("{}".utf8))],to:source)
        let imported=try await manager.importFiles([source])
        let archive=try XCTUnwrap(imported.first)
        let info=try await manager.encryptionInfo(archive.id)
        XCTAssertEqual(info.slotCount,1)
        XCTAssertEqual(info.owners,["0102030405060708"])
        let modified=try await manager.replace(archive.slots[0],data:jsav(8))
        try await manager.moveToTrash(archive.id)
        let live=try await manager.archives(),trash=try await manager.trashedArchives()
        XCTAssertTrue(live.isEmpty);XCTAssertEqual(trash.first?.changedPaths,modified.changedPaths)
        let history=try await manager.backups(archive.id)
        XCTAssertEqual(history.count,2)
        do {_ = try await manager.workingFile(for:modified.slots[0]); XCTFail("Trash must not be editable")}catch {}
        try await manager.restoreFromTrash(archive.id)
        let restored=try await manager.archives()
        XCTAssertEqual(restored.first?.changedPaths,modified.changedPaths)
        let bytes=try await manager.workingFile(for:try XCTUnwrap(restored.first?.slots.first))
        XCTAssertEqual(try Data(contentsOf:bytes),jsav(8))
        try await manager.moveToTrash(archive.id)
        try await manager.permanentlyDeleteTrashed(archive.id)
        let empty=try await manager.trashedArchives()
        XCTAssertTrue(empty.isEmpty)
        XCTAssertEqual(try Data(contentsOf:source),original)
    }

    func testValidationRejectsBadSectionAndDuplicatePaths() async throws {
        XCTAssertNoThrow(try SmartSaveManager.validateJSAV(jsav(1)))
        XCTAssertEqual(SmartSaveManager.sha256(Data("abc".utf8)),
                       "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        var broken = jsav(1)
        broken.replaceSubrange(28..<32, with: [0xff,0xff,0xff,0xff])
        XCTAssertThrowsError(try SmartSaveManager.validateJSAV(broken))
        var invalidJSON = jsav(1)
        let value = try XCTUnwrap(invalidJSON.range(of: Data("{\"value\":1}".utf8)))
        invalidJSON.replaceSubrange(value, with: Data(repeating: 0xff, count: value.count))
        XCTAssertThrowsError(try SmartSaveManager.validateJSAV(invalidJSON))
        let tmp = try scratch()
        defer { try? FileManager.default.removeItem(at: tmp) }
        let manager = try SmartSaveManager(root: tmp.appendingPathComponent("store"))
        let malformed = tmp.appendingPathComponent("duplicate.zip")
        var zip = try SaveOwner.storedZIP([.init(name: "a/SARC0007", bytes: jsav(1)), .init(name: "b/SARC0007", bytes: jsav(2))], limit: 1024*1024)
        let name = Data("b/SARC0007".utf8), replacement = Data("a/SARC0007".utf8)
        while let r = zip.range(of: name) { zip.replaceSubrange(r, with: replacement) }
        try zip.write(to: malformed)
        do {
            _ = try await manager.importFiles([malformed])
            XCTFail("Duplicate full paths must be rejected")
        } catch {}
        let all = try await manager.archives()
        XCTAssertTrue(all.isEmpty)
    }
}
