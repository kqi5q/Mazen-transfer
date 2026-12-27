import Foundation
import CryptoKit

/// Immutable archive/revision identity. A matching SARC name in another
/// archive or directory is deliberately a different editing target.
public struct SmartSaveSlot: Codable, Hashable, Identifiable, Sendable {
    public let archiveID: UUID
    public let relativePath: String
    public let revision: Int
    public let byteSize: Int
    public let sha256: String
    public let originalSHA256: String
    public let modifiedAt: Date
    public let supported: Bool
    public var id: String { archiveID.uuidString + "/" + relativePath }
    public var name: String { String(relativePath.split(separator: "/").last ?? "") }
    public var changed: Bool { sha256 != originalSHA256 }
}

public struct SmartSaveArchive: Codable, Hashable, Identifiable, Sendable {
    public enum SourceKind: String, Codable, Hashable, Sendable { case zip, directory, looseSave }
    public let id: UUID
    public let name: String
    public let kind: SourceKind
    public let importedAt: Date
    public let revision: Int
    public let fileCount: Int
    public let changedPaths: [String]
    public let slots: [SmartSaveSlot]
}

public struct SmartSaveRevision: Codable, Hashable, Identifiable, Sendable {
    public var id: Int { revision }
    public let revision: Int
    public let date: Date
    public let reason: String
    public let changedPaths: [String]
}

public struct SmartEncryptionInfo: Sendable {
    public let slotCount:Int
    public let owners:[String]
}

public struct SmartSaveReplacement: Sendable {
    public let slot: SmartSaveSlot
    public let data: Data
    public init(slot: SmartSaveSlot, data: Data) { self.slot = slot; self.data = data }
}

/// Keeps the original immutable, stores file contents by SHA-256, and commits
/// all replacements in one archive by atomically publishing one manifest.
/// This does not decrypt, re-encrypt, or transmit anything on its own.
/// Use the existing MAZEN-ST authenticated worker for those operations.
public actor SmartSaveManager {
    private struct FileRecord: Codable, Hashable {
        let path: String
        let hash: String
        let size: Int
        let modifiedAt: Date
        let validSave: Bool
    }
    private struct Manifest: Codable {
        let id: UUID
        let name: String
        let kind: SmartSaveArchive.SourceKind
        let importedAt: Date
        let originalZIPHash: String?
        let revision: Int
        let parentRevision: Int?
        let date: Date
        let reason: String
        let files: [FileRecord]
        let directories: [String]
    }
    private let root: URL
    private let fm = FileManager.default
    private static let archiveLimit = 128 * 1024 * 1024
    private static let maxEntries = 9999
    private static let resourceKeys: Set<URLResourceKey> = [.isSymbolicLinkKey, .isDirectoryKey, .isRegularFileKey, .fileSizeKey, .contentModificationDateKey]

    public init(root: URL) throws {
        self.root = root.standardizedFileURL
        try FileManager.default.createDirectory(at: self.root, withIntermediateDirectories: true)
        let kind = try self.root.resourceValues(forKeys: [.isSymbolicLinkKey, .isDirectoryKey])
        guard kind.isDirectory == true, kind.isSymbolicLink != true else { throw WorkerError.invalid("Smart Save Manager requires a private directory.") }
    }

    private static func invalid(_ message: String) -> WorkerError { .invalid(message) }
    public static func sha256(_ bytes: Data) -> String {
        SHA256.hash(data: bytes).map { String(format: "%02x", Int($0)) }.joined()
    }
    public static func isSlotName(_ name: String) -> Bool {
        name.range(of: #"^(SARC[0-9]{4}|memory\.dat)$"#, options: .regularExpression) != nil
    }
    // A single raw save may be named by the iOS share/export UI. Preserve
    // its source name, but recognize the underlying supported save name.
    private static func isLooseName(_ name: String) -> Bool {
        isSlotName(name) || name.range(of: #"^SARC[0-9]{4}\([0-9-]+\)$"#, options: .regularExpression) != nil
    }
    private static func isSlotPath(_ path: String, kind: SmartSaveArchive.SourceKind) -> Bool {
        let name = String(path.split(separator: "/").last ?? "")
        return kind == .looseSave ? isLooseName(name) : isSlotName(name)
    }

    /// Bounded structural check of the actual Save Garage JSAV format.
    /// The editor's parser/patch engine remains responsible for catalog IDs,
    /// section schema, game-version support and supported edit semantics.
    public static func validateJSAV(_ data: Data) throws {
        guard data.count >= 40, data.count <= archiveLimit,
              data.prefix(4).elementsEqual("JSAV".utf8) else {
            throw invalid("Not a supported decrypted JSAV file.")
        }
        func u32(_ offset: Int) -> Int {
            Int(data[data.startIndex + offset]) |
            Int(data[data.startIndex + offset + 1]) << 8 |
            Int(data[data.startIndex + offset + 2]) << 16 |
            Int(data[data.startIndex + offset + 3]) << 24
        }
        let count = u32(8) + u32(12)
        guard count > 0, count <= (data.count - 16) / 20, count <= 8192 else {
            throw invalid("Invalid JSAV section count.")
        }
        var previousEnd = 16 + count * 20
        for i in 0..<count {
            try Task.checkCancellation()
            let offset = u32(16 + i * 20 + 12)
            let length = u32(16 + i * 20 + 16)
            guard offset >= previousEnd, length > 0,
                offset <= data.count, length <= data.count - offset else {
                throw invalid("JSAV section is truncated or overlaps another section.")
            }
            let start = data.startIndex + offset
            let section = data.subdata(in: start..<(start + length))
            do { _ = try JSONSerialization.jsonObject(with: section, options: [.fragmentsAllowed]) }
            catch { throw invalid("JSAV section contains invalid JSON.") }
            previousEnd = offset + length
        }
        guard data.count - previousEnd >= 4 else { throw invalid("Missing JSAV trailer.") }
    }

    private static func checkPath(_ path: String) throws {
        guard !path.isEmpty, path.utf8.count <= 1024, !path.contains("\\"), !path.contains(":"),
            path.split(separator: "/", omittingEmptySubsequences: false).allSatisfy({
                !$0.isEmpty && $0 != "." && $0 != ".." && $0.utf8.count <= 255 &&
                !$0.utf8.contains(where: { $0 < 32 || $0 == 127 })
            }) else { throw invalid("Unsafe archive path.") }
    }
    private static func validatePaths(_ files: [String], _ dirs: [String]) throws {
        guard !files.isEmpty, files.count + dirs.count <= maxEntries else { throw invalid("Empty archive or too many entries.") }
        var listed = Set<String>(), fileNames = Set<String>()
        for path in files {
            try checkPath(path)
            let folded = path.lowercased()
            guard listed.insert(folded).inserted else { throw invalid("Duplicate archive path: " + path) }
            fileNames.insert(folded)
        }
        for path in dirs {
            try checkPath(path)
            guard listed.insert(path.lowercased()).inserted else { throw invalid("Duplicate archive path: " + path) }
        }
        for path in files + dirs {
            var parent = path.lowercased().split(separator: "/").map(String.init)
            while parent.count > 1 {
                parent.removeLast()
                guard !fileNames.contains(parent.joined(separator: "/")) else {
                    throw invalid("File/directory collision in archive.")
                }
            }
        }
    }
    private func folder(_ id: UUID) -> URL { root.appendingPathComponent(id.uuidString, isDirectory: true) }
    private func revisionURL(_ dir: URL, _ revision: Int) -> URL {
        dir.appendingPathComponent("revision-\(revision).json")
    }
    private func decode(_ url: URL) throws -> Manifest {
        try JSONDecoder().decode(Manifest.self, from: Data(contentsOf: url))
    }
    private func current(_ id: UUID) throws -> Manifest {
        let dir = folder(id)
        let pointer = try String(contentsOf: dir.appendingPathComponent("current"), encoding: .utf8)
        guard let revision = Int(pointer), revision >= 0 else { throw Self.invalid("Missing current archive revision.") }
        let manifest = try decode(revisionURL(dir, revision))
        guard manifest.id == id, manifest.revision == revision else { throw Self.invalid("Mismatched archive revision.") }
        return manifest
    }
    private func original(_ id: UUID) throws -> Manifest {
        let manifest = try decode(revisionURL(folder(id), 0))
        guard manifest.id == id, manifest.revision == 0 else { throw Self.invalid("Missing original archive.") }
        return manifest
    }
    private func encode(_ manifest: Manifest, in dir: URL) throws {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        // Never overwrite a revision. If a process stopped between manifest
        // write and pointer commit, this next write uses a newer number.
        let target = revisionURL(dir, manifest.revision)
        guard !fm.fileExists(atPath: target.path) else { throw Self.invalid("Revision already exists.") }
        try encoder.encode(manifest).write(to: target, options: .atomic)
        try Data(String(manifest.revision).utf8).write(to: dir.appendingPathComponent("current"), options: .atomic)
    }
    private func nextRevision(_ dir: URL) throws -> Int {
        let names = try fm.contentsOfDirectory(atPath: dir.path)
        let existing = names.compactMap { name -> Int? in
            guard name.hasPrefix("revision-"), name.hasSuffix(".json") else { return nil }
            return Int(name.dropFirst(9).dropLast(5))
        }
        return (existing.max() ?? -1) + 1
    }
    private func object(_ hash: String, in dir: URL) throws -> URL {
        guard hash.utf8.count == 64, hash.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }) else {
            throw Self.invalid("Invalid SHA-256 object identity.")
        }
        return dir.appendingPathComponent("objects", isDirectory: true).appendingPathComponent(hash)
    }
    private func checkedData(_ record: FileRecord, in dir: URL) throws -> Data {
        let url = try object(record.hash, in: dir)
        let values = try url.resourceValues(forKeys: Self.resourceKeys)
        guard values.isRegularFile == true, values.isSymbolicLink != true, values.fileSize == record.size,
              record.size <= Self.archiveLimit else { throw Self.invalid("Missing or changed archived file: " + record.path) }
        let data = try Data(contentsOf: url, options: .mappedIfSafe)
        guard data.count == record.size, Self.sha256(data) == record.hash else {
            throw Self.invalid("SHA-256 verification failed: " + record.path)
        }
        return data
    }
    private func put(_ bytes: Data, path: String, date: Date, in dir: URL, kind: SmartSaveArchive.SourceKind) throws -> FileRecord {
        try Self.checkPath(path)
        let hash = Self.sha256(bytes)
        let target = try object(hash, in: dir)
        let record = FileRecord(path: path, hash: hash, size: bytes.count, modifiedAt: date,
                                validSave: Self.isSlotPath(path, kind: kind) && (try? Self.validateJSAV(bytes)) != nil)
        if fm.fileExists(atPath: target.path) { _ = try checkedData(record, in: dir) }
        else { try bytes.write(to: target, options: .atomic) }
        return record
    }
    private func changes(_ m: Manifest, original base: Manifest) throws -> [String] {
        try Self.validatePaths(m.files.map(\.path), m.directories)
        try Self.validatePaths(base.files.map(\.path), base.directories)
        let old = Dictionary(uniqueKeysWithValues: base.files.map { ($0.path, $0.hash) })
        guard Set(old.keys) == Set(m.files.map(\.path)), m.directories == base.directories,
              m.originalZIPHash == base.originalZIPHash else {
            throw Self.invalid("Archive structure does not match the original.")
        }
        let changed = m.files.filter { old[$0.path] != $0.hash }.map(\.path)
        let allowed = Set(base.files.filter { $0.validSave && Self.isSlotPath($0.path, kind: m.kind) }.map(\.path))
        guard changed.allSatisfy({ allowed.contains($0) }) else {
            throw Self.invalid("A non-selected companion file was modified.")
        }
        return changed.sorted()
    }
    private func summary(_ m: Manifest) throws -> SmartSaveArchive {
        let base = try original(m.id)
        let changed = try changes(m, original: base)
        let old = Dictionary(uniqueKeysWithValues: base.files.map { ($0.path, $0.hash) })
        let slots = m.files.filter {
            Self.isSlotPath($0.path, kind: m.kind) &&
            ($0.validSave || $0.path.split(separator: "/").last != "memory.dat")
        }.map { r in
            SmartSaveSlot(archiveID: m.id, relativePath: r.path, revision: m.revision,
                          byteSize: r.size, sha256: r.hash, originalSHA256: old[r.path] ?? "",
                          modifiedAt: r.modifiedAt, supported: r.validSave)
        }
        return SmartSaveArchive(id: m.id, name: m.name, kind: m.kind, importedAt: m.importedAt,
                                revision: m.revision, fileCount: m.files.count, changedPaths: changed, slots: slots)
    }

    // SaveOwner already validates file names, CRC, formats, and limits.
    // Read the (validated) central directory to retain explicit empty
    // directory entries which the existing file visitor does not emit.
    private static func zipDirectories(_ data: Data) throws -> [String] {
        let bytes = Array(data)
        func u16(_ p: Int) -> Int { Int(bytes[p]) | Int(bytes[p+1]) << 8 }
        func u32(_ p: Int) -> Int { u16(p) | u16(p+2) << 16 }
        guard bytes.count >= 22 else { throw invalid("Invalid ZIP directory.") }
        var end: Int?
        for p in stride(from: bytes.count - 22, through: max(0, bytes.count - 65557), by: -1) {
            if u32(p) == 0x06054b50 && p + 22 + u16(p+20) == bytes.count { end = p; break }
        }
        guard let e = end else { throw invalid("Missing ZIP directory.") }
        var p = u32(e+16), directories = [String]()
        for _ in 0..<u16(e+10) {
            guard p >= 0, p <= e-46, u32(p) == 0x02014b50 else { throw invalid("Invalid ZIP directory.") }
            let n = u16(p+28), extra = u16(p+30), comment = u16(p+32)
            guard p+46+n+extra+comment <= e, let name = String(bytes: bytes[p+46..<p+46+n], encoding: .utf8) else {
                throw invalid("Invalid ZIP member name.")
            }
            if name.hasSuffix("/") {
                guard u32(p+24) == 0 else { throw invalid("Directory member contains data.") }
                directories.append(String(name.dropLast()))
            }
            p += 46+n+extra+comment
        }
        guard p == e else { throw invalid("Invalid ZIP directory length.") }
        return directories.sorted()
    }

    // Each archive receives a distinct UUID even if its basename or SARC
    // paths are identical to another input. Originals are not overwritten.
    public func importFiles(_ urls: [URL]) throws -> [SmartSaveArchive] {
        guard !urls.isEmpty, urls.count <= 128 else { throw Self.invalid("Choose 1–128 archives or saves.") }
        var published = [UUID]()
        do {
            for url in urls {
                try Task.checkCancellation()
                let id = try importOne(url)
                published.append(id)
            }
            return try published.map { try summary(current($0)) }
        } catch {
            // Roll back only the brand-new imports in this transaction.
            for id in published { try? fm.removeItem(at: folder(id)) }
            throw error
        }
    }
    private func importOne(_ url: URL) throws -> UUID {
        let accessed = url.startAccessingSecurityScopedResource()
        defer { if accessed { url.stopAccessingSecurityScopedResource() } }
        let id = UUID(), stage = root.appendingPathComponent(".import-" + id.uuidString, isDirectory: true)
        try fm.createDirectory(at: stage.appendingPathComponent("objects", isDirectory: true), withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: stage) }
        let v = try url.resourceValues(forKeys: Self.resourceKeys)
        guard v.isSymbolicLink != true else { throw Self.invalid("Cannot import symbolic links.") }
        guard v.isDirectory == true || v.isRegularFile == true else { throw Self.invalid("Unsupported import input.") }
        let kind: SmartSaveArchive.SourceKind
        if v.isDirectory == true { kind = .directory }
        else if url.pathExtension.lowercased() == "zip" { kind = .zip }
        else {
            // Some Files providers return a name with no ZIP extension.
            // Detect the archive signature without renaming or weakening ZIP checks.
            let handle=try FileHandle(forReadingFrom:url)
            defer {try? handle.close()}
            let magic=try handle.read(upToCount:4) ?? Data()
            kind=magic.elementsEqual([0x50,0x4b,0x03,0x04]) ? .zip : .looseSave
        }

        let now = Date(), date = v.contentModificationDate ?? now
        var files = [FileRecord](), dirs = [String](), total = 0
        var originalZIPHash: String?
        func add(_ bytes: Data, _ path: String, _ modified: Date) throws {
            try Task.checkCancellation()
            guard files.count + dirs.count < Self.maxEntries, bytes.count <= Self.archiveLimit - total else {
                throw Self.invalid("Import exceeds the file or size limit.")
            }
            files.append(try put(bytes, path: path, date: modified, in: stage, kind: kind))
            total += bytes.count
        }
        if kind == .directory {
            var pending: [(URL, String)] = [(url, "")]
            while let (directory, prefix) = pending.popLast() {
                for child in try fm.contentsOfDirectory(at: directory, includingPropertiesForKeys: Array(Self.resourceKeys)) {
                    try Task.checkCancellation()
                    let childValues = try child.resourceValues(forKeys: Self.resourceKeys)
                    let path = prefix + child.lastPathComponent
                    try Self.checkPath(path)
                    guard childValues.isSymbolicLink != true else { throw Self.invalid("Cannot import symbolic links.") }
                    if childValues.isDirectory == true {
                        guard files.count + dirs.count < Self.maxEntries else { throw Self.invalid("Too many files.") }
                        dirs.append(path)
                        pending.append((child, path + "/"))
                    } else {
                        guard childValues.isRegularFile == true, let size = childValues.fileSize, size >= 0, size <= Self.archiveLimit - total else {
                            throw Self.invalid("Unsupported or oversized input.")
                        }
                        let data = try Data(contentsOf: child, options: .mappedIfSafe)
                        guard data.count == size else { throw Self.invalid("Input changed during import.") }
                        try add(data, path, childValues.contentModificationDate ?? date)
                    }
                }
            }
        } else {
            guard let size = v.fileSize, size > 0, size <= Self.archiveLimit else { throw Self.invalid("Input exceeds 128 MiB or is empty.") }
            let bytes = try Data(contentsOf: url, options: .mappedIfSafe)
            guard bytes.count == size else { throw Self.invalid("Input changed during import.") }
            if kind == .zip {
                try SaveOwner.visitArchiveFiles(bytes) { path, contents in try add(contents, path, date) }
                dirs = try Self.zipDirectories(bytes)
                originalZIPHash = Self.sha256(bytes)
                try bytes.write(to: stage.appendingPathComponent("original.zip"), options: .atomic)
            } else {
                guard Self.isLooseName(url.lastPathComponent) else { throw Self.invalid("Choose a ZIP, folder, or supported SARC save.") }
                try add(bytes, url.lastPathComponent, date)
            }
        }
        files.sort { $0.path < $1.path }; dirs.sort()
        try Self.validatePaths(files.map(\.path), dirs)
        // A companion-only archive (Player, SettingsProfileSettings, etc.)
        // must survive an import batch even though it has no editable SARC.
        // It is listed with zero slots and remains byte-for-byte unchanged.
        if kind == .looseSave {
            guard files.first?.validSave == true else { throw Self.invalid("Unsupported or invalid loose JSAV file.") }
        }
        let m = Manifest(id: id, name: url.lastPathComponent, kind: kind, importedAt: now, originalZIPHash: originalZIPHash,
                         revision: 0, parentRevision: nil, date: now, reason: "Original import", files: files, directories: dirs)
        try encode(m, in: stage)
        // Only a completely verified import becomes visible to the app.
        for file in files { _ = try checkedData(file, in: stage) }
        try Task.checkCancellation()
        try fm.moveItem(at: stage, to: folder(id))
        return id
    }

    private func trashMarker(_ id:UUID)->URL {folder(id).appendingPathComponent(".trashed")}
    private func isTrashed(_ id:UUID)->Bool {fm.fileExists(atPath:trashMarker(id).path)}
    private func requireLive(_ id:UUID)throws {
        guard !isTrashed(id) else{throw Self.invalid("This archive is in Trash. Restore it first.")}
    }
    public func archives() throws -> [SmartSaveArchive] {try listedArchives(trashed:false)}
    public func trashedArchives() throws -> [SmartSaveArchive] {try listedArchives(trashed:true)}
    private func listedArchives(trashed:Bool) throws -> [SmartSaveArchive] {
        let dirs = try fm.contentsOfDirectory(at: root, includingPropertiesForKeys: [.isDirectoryKey,.isSymbolicLinkKey])
        return try dirs.compactMap { url -> SmartSaveArchive? in
            guard let id = UUID(uuidString: url.lastPathComponent) else { return nil }
            guard isTrashed(id)==trashed else{return nil}
            let values = try url.resourceValues(forKeys: [.isDirectoryKey,.isSymbolicLinkKey])
            guard values.isDirectory == true, values.isSymbolicLink != true else { throw Self.invalid("Invalid archive storage.") }
            return try summary(current(id))
        }.sorted { $0.importedAt > $1.importedAt }
    }
    /// Reversible removal of an imported library entry, not the user's Files or PS5.
    public func moveToTrash(_ archiveID:UUID) throws {
        _ = try current(archiveID)
        if !isTrashed(archiveID) {
            try Data("trash".utf8).write(to:trashMarker(archiveID),options:.atomic)
        }
    }
    public func restoreFromTrash(_ archiveID:UUID) throws {
        _ = try current(archiveID)
        if isTrashed(archiveID) {try fm.removeItem(at:trashMarker(archiveID))}
    }
    /// Only call after a second, explicit destructive confirmation in the UI.
    public func permanentlyDeleteTrashed(_ archiveID:UUID) throws {
        _ = try current(archiveID)
        guard isTrashed(archiveID) else{throw Self.invalid("Move the archive to Trash first.")}
        let dir=folder(archiveID)
        let values=try dir.resourceValues(forKeys:[.isDirectoryKey,.isSymbolicLinkKey])
        guard values.isDirectory==true,values.isSymbolicLink != true else{throw Self.invalid("Invalid archive path.")}
        try fm.removeItem(at:dir)
    }
    public func slots(in archiveID: UUID) throws -> [SmartSaveSlot] {try requireLive(archiveID);return try summary(current(archiveID)).slots}
    private func locate(_ slot: SmartSaveSlot, in m: Manifest) throws -> FileRecord {
        try requireLive(m.id)
        guard slot.archiveID == m.id, slot.revision == m.revision,
              Self.isSlotPath(slot.relativePath, kind: m.kind),
              let file = m.files.first(where: { $0.path == slot.relativePath }), file.hash == slot.sha256, file.validSave else {
            throw Self.invalid("The selected slot is unsupported or has changed. Refresh and open it again.")
        }
        return file
    }
    /// Returns a disposable editor input, never the original or object store.
    public func workingFile(for slot: SmartSaveSlot) throws -> URL {
        let m = try current(slot.archiveID), f = try locate(slot, in: m)
        let data = try checkedData(f, in: folder(m.id))
        let out = root.appendingPathComponent(".edit-" + UUID().uuidString, isDirectory: true)
        try fm.createDirectory(at: out, withIntermediateDirectories: true)
        let file = out.appendingPathComponent(slot.name)
        try data.write(to: file, options: .atomic)
        return file
    }
    public func discardWorkingFile(_ file: URL) throws {
        let parent = file.standardizedFileURL.deletingLastPathComponent()
        let name = parent.lastPathComponent
        guard parent.deletingLastPathComponent().path == root.path,
              name.hasPrefix(".edit-"), UUID(uuidString: String(name.dropFirst(6))) != nil else {
            throw Self.invalid("Not a disposable editor workspace.")
        }
        let values = try parent.resourceValues(forKeys: [.isDirectoryKey,.isSymbolicLinkKey])
        guard values.isDirectory == true, values.isSymbolicLink != true else { throw Self.invalid("Invalid editor workspace.") }
        try fm.removeItem(at: parent)
    }

    public func replace(_ slot: SmartSaveSlot, with replacement: URL,
                        validate: @Sendable (Data) throws -> Void = { _ in }) throws -> SmartSaveArchive {
        let v = try replacement.resourceValues(forKeys: Self.resourceKeys)
        guard v.isRegularFile == true,v.isSymbolicLink != true, let size = v.fileSize, size > 0, size <= Self.archiveLimit else {
            throw Self.invalid("Invalid replacement file.")
        }
        let data = try Data(contentsOf: replacement, options: .mappedIfSafe)
        guard data.count == size else { throw Self.invalid("Replacement file changed while reading.") }
        return try replace(slot, data: data, validate: validate)
    }
    public func replace(_ slot: SmartSaveSlot, data: Data,
                        validate: @Sendable (Data) throws -> Void = { _ in }) throws -> SmartSaveArchive {
        try replace([SmartSaveReplacement(slot: slot, data: data)], validate: validate)
    }
    /// Multi-slot edits in the same archive publish atomically together.
    /// No unselected path can be replaced, deleted, or silently added.
    public func replace(_ edits: [SmartSaveReplacement],
                        validate: @Sendable (Data) throws -> Void = { _ in }) throws -> SmartSaveArchive {
        guard let first = edits.first else { throw Self.invalid("Choose at least one replacement.") }
        let m = try current(first.slot.archiveID), dir = folder(m.id)
        var records = m.files, touched = Set<String>()
        for edit in edits {
            try Task.checkCancellation()
            let existing = try locate(edit.slot, in: m)
            guard touched.insert(existing.path).inserted else { throw Self.invalid("Duplicate replacement target.") }
            try Self.validateJSAV(edit.data)
            try validate(edit.data)
            guard let index = records.firstIndex(where: { $0.path == existing.path }) else { throw Self.invalid("Selected file disappeared.") }
            records[index] = try put(edit.data, path: existing.path, date: Date(), in: dir, kind: m.kind)
        }
        let revision = try nextRevision(dir)
        let result = Manifest(id: m.id, name: m.name, kind: m.kind, importedAt: m.importedAt, originalZIPHash: m.originalZIPHash, revision: revision, parentRevision: m.revision,
                              date: Date(), reason: "Edited " + String(touched.count) + " save(s)", files: records, directories: m.directories)
        _ = try changes(result, original: original(m.id))
        // A failed check or cancellation leaves the old pointer intact.
        try verify(result)
        try Task.checkCancellation()
        try encode(result, in: dir)
        return try summary(result)
    }

    private func verify(_ m: Manifest) throws {
        _ = try changes(m, original: original(m.id))
        let dir = folder(m.id)
        var total = 0
        for record in m.files {
            try Task.checkCancellation()
            guard record.size <= Self.archiveLimit - total else { throw Self.invalid("Archive exceeds 128 MiB.") }
            let data = try checkedData(record, in: dir)
            total += data.count
            if Self.isSlotPath(record.path, kind: m.kind),
               record.validSave || record.path.split(separator: "/").last != "memory.dat" {
                try Self.validateJSAV(data)
            }
        }
    }
    /// Reopen and hash every archived file. Do not infer success in the PS5 game.
    public func validateArchive(_ id: UUID) throws -> SmartSaveArchive {
        let m = try current(id); try verify(m); return try summary(m)
    }
    public func backups(_ archiveID: UUID) throws -> [SmartSaveRevision] {
        let m = try current(archiveID), base = try original(archiveID), dir = folder(archiveID)
        var snapshots = [SmartSaveRevision](), cursor: Int? = m.revision
        while let n = cursor {
            let saved = try decode(revisionURL(dir, n))
            guard saved.id == archiveID, saved.revision == n,
                  (n == 0 ? saved.parentRevision == nil : (saved.parentRevision.map { $0 >= 0 && $0 < n } ?? false)) else {
                throw Self.invalid("Invalid backup revision history.")
            }
            snapshots.append(SmartSaveRevision(revision: n, date: saved.date, reason: saved.reason,
                                     changedPaths: try changes(saved, original: base)))
            cursor = saved.parentRevision
        }
        return Array(snapshots.reversed())
    }
    public func restore(_ archiveID: UUID, revision: Int) throws -> SmartSaveArchive {
        try requireLive(archiveID)
        let m = try current(archiveID), dir = folder(archiveID)
        guard try backups(archiveID).contains(where: { $0.revision == revision }) else { throw Self.invalid("Choose an existing backup.") }
        let saved = try decode(revisionURL(dir, revision))
        guard saved.id == archiveID, saved.revision == revision else { throw Self.invalid("Invalid backup revision.") }
        try verify(saved)
        let result = Manifest(id: m.id, name: m.name, kind: m.kind, importedAt: m.importedAt, originalZIPHash: m.originalZIPHash,
                              revision: try nextRevision(dir), parentRevision: m.revision, date: Date(), reason: "Restored revision \(revision)", files: saved.files, directories: saved.directories)
        try Task.checkCancellation()
        try encode(result, in: dir)
        return try summary(result)
    }
    private func archiveData(_ m: Manifest) throws -> Data {
        try verify(m)
        let dir = folder(m.id)
        var entries = [SaveOwner.HandoffEntry]()
        for path in m.directories { entries.append(.init(name: path + "/", bytes: Data())) }
        for f in m.files { entries.append(.init(name: f.path, bytes: try checkedData(f, in: dir))) }
        let bytes: Data
        if m.kind == .zip, try changes(m, original: original(m.id)).isEmpty {
            let originalZIP = dir.appendingPathComponent("original.zip")
            let v = try originalZIP.resourceValues(forKeys: Self.resourceKeys)
            guard v.isRegularFile == true, v.isSymbolicLink != true, let size = v.fileSize, size <= Self.archiveLimit else {
                throw Self.invalid("Missing or changed original ZIP.")
            }
            bytes = try Data(contentsOf: originalZIP, options: .mappedIfSafe)
            guard let originalHash = m.originalZIPHash, bytes.count == size, Self.sha256(bytes) == originalHash else { throw Self.invalid("Original ZIP SHA-256 verification failed.") }
        } else {
            bytes = try SaveOwner.storedZIP(entries, limit: Self.archiveLimit)
        }
        // Re-open actual output, verify names, CRC and every content hash.
        let records = Dictionary(uniqueKeysWithValues: m.files.map { ($0.path, $0) })
        var actual = Set<String>()
        try SaveOwner.visitArchiveFiles(bytes) { path, data in
            guard let expected = records[path], actual.insert(path).inserted,
                  data.count == expected.size, Self.sha256(data) == expected.hash else {
                throw Self.invalid("Export round-trip failed: " + path)
            }
        }
        guard actual.count == records.count, try Self.zipDirectories(bytes) == m.directories else {
            throw Self.invalid("Export changed the archive structure.")
        }
        return bytes
    }
    private func validatePS5Metadata(_ m: Manifest) throws -> SmartEncryptionInfo {
        let files = Dictionary(uniqueKeysWithValues: m.files.map { ($0.path, $0) })
        let suffix = "sce_sys/param.sfo"
        let metadata = files.keys.filter { $0 == suffix || $0.hasSuffix("/" + suffix) }
        guard !metadata.isEmpty else { throw Self.invalid("PS5 metadata is missing (param.sfo).") }
        let roots = metadata.map { String($0.dropLast(suffix.count)) }
        let dir = folder(m.id)
        var owners=Set<String>()
        for parent in roots {
            guard let sfo = files[parent + suffix],
                  let key = files[parent + "sce_sys/keystone"], key.size > 0,
                  let chives = files[parent + "chives.json"], chives.size > 0, chives.size <= 1024 * 1024 else {
                throw Self.invalid("Incomplete decrypted PS5 save metadata.")
            }
            owners.insert(try SaveOwner.fromSFO(checkedData(sfo, in: dir)))
            guard (try JSONSerialization.jsonObject(with: checkedData(chives, in: dir))) is [String: Any] else {
                throw Self.invalid("Invalid chives metadata.")
            }
        }
        guard m.files.allSatisfy({ file in roots.contains(where: { file.path.hasPrefix($0) }) }) else {
            throw Self.invalid("Files outside the PS5 save metadata roots. Export for manual review.")
        }
        for a in roots {
            guard !roots.contains(where: { $0 != a && a.hasPrefix($0) }) else {
                throw Self.invalid("Nested decrypted PS5 save metadata is ambiguous.")
            }
        }
        return SmartEncryptionInfo(slotCount:roots.count,owners:owners.sorted())
    }
    /// Read target ownership metadata only; actual ZIP integrity and worker
    /// input limits are checked again when packaging.
    public func encryptionInfo(_ id:UUID) throws -> SmartEncryptionInfo {
        try requireLive(id)
        let m=try current(id)
        guard m.kind != .looseSave else{throw Self.invalid("Import the full decrypted PS5 ZIP containing the SARC and its metadata first.")}
        return try validatePS5Metadata(m)
    }

    /// A verified snapshot is saved before re-encryption. The output ZIP is
    /// then passed to the unmodified existing authenticated worker. Raw SARC
    /// inputs lack the PS5 metadata required for encryption and stay export-only.
    public func exportArchive(_ archiveID: UUID, to destination: URL,
                              forEncryption: Bool = false) throws -> URL {
        try requireLive(archiveID)
        let m = try current(archiveID)
        let bytes = try archiveData(m)
        if forEncryption {
            guard m.kind != .looseSave else { throw Self.invalid("Import the full decrypted PS5 ZIP to encrypt a save.") }
            // This is the native application's existing worker input validator
            // and splitter. It refuses incomplete, ambiguous or oversized saves.
            _ = try validatePS5Metadata(m)
            _ = try SaveOwner.importDecryptedArchives(bytes, limit: WorkerClient.maxInput)
            let dir = folder(m.id)
            let snapshot = Manifest(id: m.id, name: m.name, kind: m.kind, importedAt: m.importedAt, originalZIPHash: m.originalZIPHash,
                revision: try nextRevision(dir), parentRevision: m.revision, date: Date(), reason: "Before encryption",
                files: m.files, directories: m.directories)
            try encode(snapshot, in: dir)
        }
        return try publish(bytes, to: destination)
    }

    /// Export any committed backup without making it the current revision.
    public func exportBackup(_ archiveID: UUID, revision: Int, to destination: URL) throws -> URL {
        guard try backups(archiveID).contains(where: { $0.revision == revision }) else {
            throw Self.invalid("Choose an existing backup.")
        }
        let saved = try decode(revisionURL(folder(archiveID), revision))
        let bytes = try archiveData(saved)
        return try publish(bytes, to: destination)
    }

    private func publish(_ bytes: Data, to destination: URL) throws -> URL {
        let target = destination.standardizedFileURL
        let resolvedParent = target.deletingLastPathComponent().resolvingSymlinksInPath()
        let resolvedRoot = root.resolvingSymlinksInPath().path
        guard target.path != root.path, resolvedParent.path != resolvedRoot,
              !resolvedParent.path.hasPrefix(resolvedRoot + "/") else {
            // The user-facing exporter must use a separate cache/documents
            // location. Never allow an export path to overwrite internal state.
            throw Self.invalid("Choose an export location outside the private archive store.")
        }
        guard !fm.fileExists(atPath: target.path) else { throw Self.invalid("The export destination already exists.") }
        try Task.checkCancellation()
        let staged = target.deletingLastPathComponent().appendingPathComponent(".export-" + UUID().uuidString)
        defer { try? fm.removeItem(at: staged) }
        try bytes.write(to: staged, options: .atomic)
        try Task.checkCancellation()
        // Moving a staged sibling is an atomic publication on the same
        // volume and refuses an already existing destination.
        try fm.moveItem(at: staged, to: target)
        return target
    }
}

// MARK: Smart Save Doctor (read-only, never queues or authenticates)
extension SmartSaveManager {
    /// Diagnose the current committed revision, using the exact validators
    /// already used by export and encryption. This never writes a manifest,
    /// publishes an archive, calls a network service or changes pairing.
    public func inspectSave(_ archiveID: UUID, expectedRevision: Int? = nil) throws -> SmartSaveDoctorReport {
        var checks = [SmartSaveDoctorCheck]()
        var revision: Int?, fileCount = 0, sarcCount = 0, rootCount = 0, ownerCount = 0
        var editOK = false, exportOK = false, queueOK = false
        func add(_ id: String, _ title: String, _ status: SmartSaveDoctorStatus,
                 _ detail: String, _ action: String? = nil) {
            checks.append(.init(id: id, title: title, status: status, detail: detail, action: action))
        }
        func report() -> SmartSaveDoctorReport {
            SmartSaveDoctorReport(archiveID: archiveID, revision: revision, fileCount: fileCount,
                supportedSARCCount: sarcCount, saveRootCount: rootCount, ownerCount: ownerCount,
                canEdit: editOK, canExport: exportOK, canQueueEncryption: queueOK, checks: checks)
        }
        // Relative names aid diagnosis but can contain an account-ID segment.
        // Show bounded sanitized path excerpts rather than Foundation errors,
        // absolute directories, owner values, or arbitrarily long filenames.
        func paths(_ values: [String]) -> String {
            let prefix = values.sorted().prefix(3).map { value -> String in
                let safe = value.replacingOccurrences(of: #"(?i)[0-9a-f]{16,}"#,
                    with: "[معرّف مخفي]", options: .regularExpression)
                    .components(separatedBy: .controlCharacters).joined()
                return String(safe.prefix(140))
            }.joined(separator: "، ")
            return prefix + (values.count > 3 ? " (+\(values.count - 3))" : "")
        }

        try Task.checkCancellation()
        if isTrashed(archiveID) {
            add("revision", "النسخة المحفوظة", .blocked, "التخزينة في سلة المحذوفات.", "استرجعها إلى تخزيناتي أولاً.")
            return report()
        }
        let m: Manifest
        do {
            m = try current(archiveID)
            revision = m.revision; fileCount = m.files.count
        } catch {
            try Task.checkCancellation()
            add("revision", "النسخة المحفوظة", .blocked, "تعذّر قراءة هوية النسخة الحالية.", "لا تحذف الأصل. استورد ZIP الأصلي مجددًا أو استرجع نسخة احتياطية سليمة.")
            return report()
        }
        let fresh = expectedRevision == nil || expectedRevision == m.revision
        if fresh {
            add("revision", "النسخة المحفوظة", .passed, "النسخة المحلية رقم \(m.revision)؛ عدد الملفات \(m.files.count).")
        } else {
            add("revision", "النسخة المحفوظة", .blocked,
                "تغيّرت النسخة إلى رقم \(m.revision) منذ فتح القائمة.", "حدّث القائمة واختر التخزينة ثم أعد الفحص.")
        }
        let dir = folder(m.id)

        // The revision manifest must preserve the original exact paths,
        // directory members, and all non-editable companion hashes.
        var pathsOK = false
        var base: Manifest?
        var changed: [String] = []
        do {
            let originalManifest = try original(archiveID)
            base = originalManifest
            changed = try changes(m, original: originalManifest)
            pathsOK = true
            add("paths", "المسارات والملفات المرافقة", .passed,
                "\(m.files.count) مسارًا مطابقًا للأصل؛ \(changed.count) ملف SARC/حفظ مدعوم تغيّر، وبصمات الملفات المرافقة مطابقة.")
        } catch {
            try Task.checkCancellation()
            add("paths", "المسارات والملفات المرافقة", .blocked,
                "بنية الملفات أو المسارات أو بصمة ملف مرافق لا تطابق الأصل.", "استرجع نسخة احتياطية سليمة أو استورد الأصل. لا تجهز التخزينة للتشفير.")
        }
        var historyOK = false
        if pathsOK {
            do {
                let history = try backups(archiveID)
                guard !history.isEmpty else { throw Self.invalid("Empty revision history") }
                historyOK = true
                add("history", "النسخ الاحتياطية", .passed, "سلسلة \(history.count) نسخة محفوظة قابلة للتحديد.")
            } catch {
                try Task.checkCancellation()
                add("history", "النسخ الاحتياطية", .blocked, "سجل النسخ الاحتياطية غير مكتمل.", "احتفظ بالمصدر خارج التطبيق واستورد نسخة منه إن تعذر الاسترجاع.")
            }
        } else {
            add("history", "النسخ الاحتياطية", .notChecked, "تعذر التحقق من المسارات الأصلية.")
        }

        // Read and hash every current file. Check SARC data using the real
        // JSAV table/JSON validator, not extension or magic alone.
        var badHashes = [String](), badSARC = [String]()
        var total = 0, oversized = false
        for file in m.files {
            try Task.checkCancellation()
            guard file.size >= 0, file.size <= Self.archiveLimit - total else {
                oversized = true; break
            }
            total += file.size
            do {
                let bytes = try checkedData(file, in: dir)
                if Self.isSlotPath(file.path, kind: m.kind) {
                    let isMemory = file.path.split(separator: "/").last == "memory.dat"
                    // A non-JSAV memory.dat is an unchanged, non-editable
                    // companion, *not* a broken SARC.
                    if !isMemory || file.validSave {
                        do {
                            try Self.validateJSAV(bytes)
                            guard file.validSave else { throw Self.invalid("Invalid save manifest classification") }
                            if !isMemory { sarcCount += 1 }
                        } catch {
                            try Task.checkCancellation()
                            badSARC.append(file.path)
                        }
                    }
                }
            } catch {
                try Task.checkCancellation()
                badHashes.append(file.path)
            }
        }
        let hashesOK = badHashes.isEmpty && !oversized
        if hashesOK {
            add("integrity", "بصمات SHA-256", .passed, "تم قراءة جميع الملفات والتحقق من \(m.files.count) بصمة SHA-256.")
        } else if oversized {
            add("integrity", "بصمات SHA-256", .blocked, "تجاوزت البيانات حد 128 MiB أو يوجد حجم غير صالح.", "استخدم ZIP صالحًا ضمن الحد المدعوم.")
        } else {
            add("integrity", "بصمات SHA-256", .blocked,
                "تعذّر التحقق من \(badHashes.count) ملف: " + paths(badHashes),
                "استرجع نسخة سليمة أو أعد استيراد الأصل. لم يُعدّل أي ملف.")
        }
        let structuralOK = hashesOK && badSARC.isEmpty
        if !badSARC.isEmpty {
            add("sarc", "بنية تخزينات GTA VI", .blocked,
                "\(badSARC.count) ملف SARC/حفظ لا يطابق بنية JSAV المدعومة: " + paths(badSARC),
                "استورد نسخة مفكوكة سليمة. قد تكون البيانات مشفّرة أو بصيغة غير مدعومة.")
        } else if !hashesOK {
            add("sarc", "بنية تخزينات GTA VI", .notChecked, "تعذر فحص كل التخزينات بسبب مشكلة في البصمات أو الحجم.")
        } else if sarcCount > 0 {
            add("sarc", "بنية تخزينات GTA VI", .passed, "تمت قراءة بنية \(sarcCount) تخزينة SARC وأقسام JSON. لا يضمن ذلك مظهر العناصر داخل اللعبة.")
        } else {
            add("sarc", "بنية تخزينات GTA VI", .warning, "لا توجد تخزينة SARC مدعومة للتحرير. قد يكون الملف نسخة بيانات مرافقة أو حفظًا من نوع آخر.", "يمكن الاحتفاظ به ضمن الحزمة الأصلية؛ استورد تخزين SARC مفكوكًا للتحرير.")
        }

        // Verify the original changed-file objects (unchanged hashes were
        // already read above) and, for ZIP imports, the original ZIP itself.
        // Merely having an original manifest is not proof its bytes survive.
        var originalOK = false
        if pathsOK, hashesOK, let base {
            do {
                let edited = Set(changed)
                for file in base.files where edited.contains(file.path) {
                    _ = try checkedData(file, in: dir)
                }
                if m.kind == .zip {
                    let url = dir.appendingPathComponent("original.zip")
                    let v = try url.resourceValues(forKeys: Self.resourceKeys)
                    guard v.isRegularFile == true, v.isSymbolicLink != true,
                          let n = v.fileSize, n > 0, n <= Self.archiveLimit,
                          let expected = base.originalZIPHash else { throw Self.invalid("Missing original ZIP") }
                    let data = try Data(contentsOf: url, options: .mappedIfSafe)
                    guard data.count == n, Self.sha256(data) == expected else { throw Self.invalid("Original ZIP verification failed") }
                }
                originalOK = true
                add("original", "سلامة النسخة الأصلية", .passed, "بصمات الأصل والملفات التي تغيرت محفوظة؛ لم يُعدّل المصدر.")
            } catch {
                try Task.checkCancellation()
                add("original", "سلامة النسخة الأصلية", .blocked,
                    "تعذّر التحقق من النسخة الأصلية الكاملة.", "لا تحذف المصدر من تطبيق الملفات. استورد الأصل قبل إعادة التشفير.")
            }
        } else {
            add("original", "سلامة النسخة الأصلية", .notChecked, "تعذر التحقق من المسارات أو بصمات الملفات الحالية.")
        }

        // Determine exact missing companion metadata by save-root, without
        // modifying an owner ID or creating synthetic metadata.
        var metadataOK = false
        if m.kind == .looseSave {
            add("metadata", "اكتمال بيانات PS5", .blocked, "هذه تخزينة مفردة وليست حزمة PS5 كاملة.",
                "للإرجاع إلى PS5، استورد ZIP المفكوك الكامل المحتوي على التخزينة وبياناتها المرافقة.")
            add("owner", "المالك الأصلي", .notChecked, "لا توجد بيانات param.sfo كاملة في ملف SARC المفرد.")
        } else if !pathsOK || !hashesOK {
            add("metadata", "اكتمال بيانات PS5", .notChecked, "أصلح مشكلة المسارات أو البصمات أولاً.")
            add("owner", "المالك الأصلي", .notChecked, "لم يكتمل التحقق من الحزمة.")
        } else {
            let files = Dictionary(uniqueKeysWithValues: m.files.map { ($0.path, $0) })
            let suffix = "sce_sys/param.sfo"
            let roots = files.keys.filter { $0 == suffix || $0.hasSuffix("/" + suffix) }
                .map { String($0.dropLast(suffix.count)) }.sorted()
            rootCount = roots.count
            var missing = [String]()
            for parent in roots {
                if let key = files[parent + "sce_sys/keystone"], key.size > 0 {} else { missing.append(parent + "sce_sys/keystone") }
                if let chives = files[parent + "chives.json"], chives.size > 0, chives.size <= 1024 * 1024 {} else { missing.append(parent + "chives.json") }
            }
            let nested = roots.contains { a in roots.contains { b in a != b && a.hasPrefix(b) } }
            let uncovered = m.files.filter { file in !roots.contains { file.path.hasPrefix($0) } }.map(\.path)
            if roots.isEmpty {
                add("metadata", "اكتمال بيانات PS5", .blocked, "لم يتم العثور على sce_sys/param.sfo.",
                    "أعد استيراد ZIP المفكوك الكامل من MAZEN-ST، لا ZIP يحتوي على SARC فقط.")
            } else if !missing.isEmpty {
                add("metadata", "اكتمال بيانات PS5", .blocked, "ملفات مرافقة ناقصة أو غير صالحة: " + paths(missing),
                    "أعد فك حزمة PS5 الأصلية كاملة. لا تضف ملفات مرافقة من تخزينة مختلفة.")
            } else if nested || !uncovered.isEmpty {
                add("metadata", "اكتمال بيانات PS5", .blocked,
                    nested ? "تم العثور على جذور حفظ متداخلة لا يمكن تمييزها بأمان." : "ملفات خارج جذور الحفظ: " + paths(uncovered),
                    "استورد كل حزمة PS5 كاملة على حدة وبمساراتها الأصلية.")
            } else {
                // Parse JSON in each root. Check only metadata used by the
                // existing encrypt validator, without inventing game rules.
                var bad = [String]()
                for parent in roots {
                    try Task.checkCancellation()
                    let path = parent + "chives.json"
                    do {
                        guard let item = files[path],
                            (try JSONSerialization.jsonObject(with: checkedData(item, in: dir))) is [String: Any] else {
                            throw Self.invalid("Invalid chives metadata")
                        }
                    } catch {
                        try Task.checkCancellation()
                        bad.append(path)
                    }
                }
                if bad.isEmpty {
                    metadataOK = true
                    add("metadata", "اكتمال بيانات PS5", .passed,
                        "تم العثور على \(rootCount) جذر حفظ مكتمل مع chives.json وsce_sys/param.sfo وsce_sys/keystone.")
                } else {
                    add("metadata", "اكتمال بيانات PS5", .blocked, "تعذّرت قراءة chives.json: " + paths(bad),
                        "استورد الحزمة المفكوكة الأصلية مجددًا. لا تستبدل بياناتها المرافقة يدويًا.")
                }
            }
            if metadataOK {
                do {
                    let info = try validatePS5Metadata(m)
                    rootCount = info.slotCount; ownerCount = info.owners.count
                    if ownerCount == 1 {
                        add("owner", "المالك الأصلي", .passed, "بيانات الملكية قابلة للقراءة لحساب أصلي واحد. لم يُختبر الحساب عن بعد.")
                    } else if ownerCount > 1 {
                        add("owner", "المالك الأصلي", .warning,
                            "تم العثور على \(ownerCount) مالكًا أصليًا مختلفًا. لا تُعرض المعرفات هنا.",
                            "راجع الحساب المستهدف لكل حزمة قبل بدء الخدمة المصادق عليها.")
                    } else {
                        metadataOK = false
                        add("owner", "المالك الأصلي", .blocked, "تعذر العثور على مالك أصلي صالح.", "أعد استيراد الحزمة الأصلية.")
                    }
                } catch {
                    try Task.checkCancellation()
                    metadataOK = false
                    add("owner", "المالك الأصلي", .blocked, "تعذّر قراءة بيانات الملكية الأصلية في param.sfo.",
                        "أعد فك الحزمة الأصلية عبر المسار الرسمي. لا تعدّل بيانات المالك يدويًا.")
                }
            } else {
                add("owner", "المالك الأصلي", .notChecked, "أصلح بيانات الحزمة أولاً.")
            }
        }

        // Only after local integrity is established: stage actual bytes in
        // memory using the real round-trip ZIP builder, then run the native
        // authenticated worker's *existing local* input validation/splitter.
        // No export, new revision, account action, or network request occurs.
        let localHealthy = fresh && pathsOK && historyOK && hashesOK && structuralOK && originalOK
        if localHealthy {
            do {
                let bytes = try archiveData(m)
                exportOK = true
                add("zip", "إعادة تجميع ZIP", .passed,
                    "تم فتح ZIP التجريبي في الذاكرة؛ المسارات والبصمات وCRC مطابقة. الحجم \(bytes.count) بايت.")
                if metadataOK && ownerCount > 0 {
                    do {
                        let inputs = try SaveOwner.importDecryptedArchives(bytes, limit: WorkerClient.maxInput)
                        guard !inputs.isEmpty else { throw Self.invalid("Empty native input") }
                        queueOK = true
                        add("nativeInput", "جاهزية طابور التشفير محليًا", .passed,
                            "المتحقق المحلي لمحرك MAZEN-ST قبل \(inputs.count) إدخالًا. يلزم اختيار الحساب وبدء الخدمة رسميًا.")
                    } catch {
                        try Task.checkCancellation()
                        add("nativeInput", "جاهزية طابور التشفير محليًا", .blocked,
                            "محرك MAZEN-ST يرفض صيغة الحزمة أو حدود الإدخال أو تقسيم جذور الحفظ.",
                            "استورد كل حزمة مفكوكة مستقلة ضمن الحد المدعوم (80 MiB لإدخال العامل).")
                    }
                } else {
                    add("nativeInput", "جاهزية طابور التشفير محليًا", .notChecked, "بيانات PS5 أو الملكية غير مكتملة.")
                }
            } catch {
                try Task.checkCancellation()
                add("zip", "إعادة تجميع ZIP", .blocked, "تعذّر إعادة تجميع الحزمة والتحقق من جميع البصمات والمسارات.",
                    "تحقق من الحجم واستعد المصدر الأصلي. لم يُكتب أي ZIP أو ملف.")
                add("nativeInput", "جاهزية طابور التشفير محليًا", .notChecked, "لا توجد حزمة ZIP سليمة لاختبارها.")
            }
        } else {
            add("zip", "إعادة تجميع ZIP", .notChecked, "أصلح الموانع المحلية قبل إعادة التجميع.")
            add("nativeInput", "جاهزية طابور التشفير محليًا", .notChecked, "لم تكتمل سلامة الحزمة.")
        }
        editOK = localHealthy && sarcCount > 0
        return report()
    }
}
