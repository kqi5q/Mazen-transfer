    /// User observations, not console telemetry. Every entry names an immutable revision.
    public struct ConsoleObservation: Codable, Hashable, Identifiable, Sendable {
        public enum Outcome: String, Codable, CaseIterable, Sendable { case worked, missing, crashed }
        public let id: UUID
        public let revision: Int
        public let date: Date
        public let outcome: Outcome
    }
    public struct LibraryInventory: Sendable {
        public let referencedBytes: Int64
        public let uniqueBytes: Int64
        public let duplicatedHashes: Int
        public let originalZIPBytes: Int64
        public let archiveCount: Int
    }
    public struct SlotComparison: Identifiable, Sendable {
        public var id: String { path }
        public let path: String
        public let before: SmartSaveSlot
        public let after: SmartSaveSlot
    }
    private func observationURL(_ archiveID: UUID) -> URL {
        folder(archiveID).appendingPathComponent("console-observations-v1.json")
    }
    public func consoleObservations(_ archiveID: UUID) throws -> [ConsoleObservation] {
        try requireLive(archiveID)
        let url = observationURL(archiveID)
        guard fm.fileExists(atPath: url.path) else { return [] }
        return try JSONDecoder().decode([ConsoleObservation].self, from: Data(contentsOf: url))
    }
    public func recordConsoleObservation(_ archiveID: UUID, revision: Int, outcome: ConsoleObservation.Outcome) throws {
        try requireLive(archiveID)
        guard try backups(archiveID).contains(where: {$0.revision == revision}) else { throw Self.invalid("Choose an existing revision.") }
        var observations = try consoleObservations(archiveID)
        observations.append(.init(id: UUID(), revision: revision, date: Date(), outcome: outcome))
        try JSONEncoder().encode(observations).write(to: observationURL(archiveID), options: .atomic)
    }
    public func lastSuccessfulRevision(_ archiveID: UUID) throws -> Int? {
        let history = try consoleObservations(archiveID)
        let newest = Dictionary(grouping: history, by: \.revision).compactMapValues { $0.last }
        return history.reversed().first(where: { $0.outcome == .worked && newest[$0.revision]?.outcome == .worked })?.revision
    }
    public func inventory() throws -> LibraryInventory {
        let all = try archives() + trashedArchives()
        var bytes: Int64 = 0, zipBytes: Int64 = 0
        var hashes: [String: Int] = [:], duplicate = Set<String>()
        for archive in all {
            let dir = folder(archive.id)
            for revision in try backups(archive.id) {
                let m = try decode(revisionURL(dir, revision.revision))
                for record in m.files {
                    bytes += Int64(record.size)
                    if hashes[record.hash] != nil { duplicate.insert(record.hash) }
                    hashes[record.hash] = record.size
                }
            }
            let original = try original(archive.id)
            if original.originalZIPHash != nil {
                // Imported ZIP is retained separately; use on-disk file length only.
                let url = dir.appendingPathComponent("original.zip")
                if let values = try? url.resourceValues(forKeys: [.fileSizeKey]), let size=values.fileSize { zipBytes += Int64(size) }
            }
        }
        return .init(referencedBytes: bytes, uniqueBytes: hashes.values.reduce(0) { $0 + Int64($1) },
                     duplicatedHashes: duplicate.count, originalZIPBytes: zipBytes, archiveCount: all.count)
    }
    public func compareReimport(before archiveID: UUID, revision: Int, after otherID: UUID, afterRevision: Int) throws -> [SlotComparison] {
        try requireLive(archiveID); try requireLive(otherID)
        guard archiveID != otherID,
              try backups(archiveID).contains(where: {$0.revision == revision}),
              try backups(otherID).contains(where: {$0.revision == afterRevision}) else { throw Self.invalid("Choose two separate imported archives and exact revisions.") }
        let a = try decode(revisionURL(folder(archiveID), revision)), b = try decode(revisionURL(folder(otherID), afterRevision))
        guard a.kind != .looseSave, b.kind != .looseSave else { throw Self.invalid("Full PS5 metadata required for comparison.") }
        try verify(a); try verify(b)
        _ = try validatePS5Metadata(a); _ = try validatePS5Metadata(b)
        func owners(_ m: Manifest) throws -> [String: String] {
            let dir = folder(m.id)
            var result: [String: String] = [:]
            for record in m.files where record.path == "sce_sys/param.sfo" || record.path.hasSuffix("/sce_sys/param.sfo") {
                result[record.path] = try SaveOwner.fromSFO(checkedData(record, in: dir))
            }
            return result
        }
        guard try owners(a) == owners(b) else { throw Self.invalid("PS5 account or metadata paths differ.") }
        let sa = try summary(a).slots.filter(\.supported), sb = try summary(b).slots.filter(\.supported)
        let ba = Dictionary(uniqueKeysWithValues: sb.map { ($0.relativePath, $0) })
        guard !sa.isEmpty, Set(sa.map(\.relativePath)) == Set(sb.map(\.relativePath)) else { throw Self.invalid("Supported save paths do not match.") }
        return sa.map { .init(path: $0.relativePath, before: $0, after: ba[$0.relativePath]!) }
    }

    public func exactRevisionData(_ slot: SmartSaveSlot) throws -> Data {
        try requireLive(slot.archiveID)
        guard try backups(slot.archiveID).contains(where: { $0.revision == slot.revision }) else { throw Self.invalid("Revision not found.") }
        let m = try decode(revisionURL(folder(slot.archiveID), slot.revision))
        guard m.id == slot.archiveID, m.revision == slot.revision,
              let record = m.files.first(where: { $0.path == slot.relativePath && $0.hash == slot.sha256 && $0.validSave }),
              record.size == slot.byteSize, record.size <= 32*1024*1024 else { throw Self.invalid("Exact revision data unavailable.") }
        return try checkedData(record, in: folder(slot.archiveID))
    }

