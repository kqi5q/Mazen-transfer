// Adapted from GarlicTransfer v0.4.32 (18f345843e95688c9f0598ec6b068d06e5a23aea),
// ios/App/SaveImportSnapshot.swift. GPLv3 as in the existing source.
import Foundation

/// A unique, private read-only import snapshot. Callers must retain any
/// security-scoped access to source while this helper is running.
/// The original worker limits and parser remain entirely caller-owned.
public enum SaveImportSnapshot {
    public static func withSnapshot<T>(
        _ source: URL, limit: Int,
        temporaryRoot: URL = FileManager.default.temporaryDirectory,
        _ read: (URL) throws -> T
    ) throws -> T {
        try Task.checkCancellation()
        guard limit > 0 else { throw WorkerError.invalid("Invalid import size limit.") }
        let fm = FileManager.default
        let name = source.lastPathComponent
        guard !name.isEmpty, name != ".", name != "..",
              !name.contains("/"), !name.contains("\\"), name.utf8.count <= 255 else {
            throw WorkerError.invalid("Invalid save filename")
        }
        let staging = temporaryRoot.appendingPathComponent(".mazen-import-" + UUID().uuidString, isDirectory: true)
        #if os(iOS)
        try fm.createDirectory(at: staging, withIntermediateDirectories: false,
                               attributes: [.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication])
        #else
        try fm.createDirectory(at: staging, withIntermediateDirectories: false)
        #endif
        defer { try? fm.removeItem(at: staging) }
        let target = staging.appendingPathComponent(name)
        let keys: Set<URLResourceKey> = [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey, .contentModificationDateKey]
        func freshValues(_ url: URL) throws -> URLResourceValues {
            // New URL instance avoids stale cached provider metadata.
            try URL(fileURLWithPath: url.path).resourceValues(forKeys: keys)
        }
        // A provider may return a coordinated URL resolving the original.
        // Refuse a known symlink before coordination as well as at copy time.
        if (try? freshValues(source).isSymbolicLink) == true {
            throw WorkerError.invalid("Symbolic links cannot be imported.")
        }
        func copyFresh(_ current: URL) throws {
            try Task.checkCancellation()
            let fresh = URL(fileURLWithPath: current.path)
            let before = try freshValues(fresh)
            guard before.isRegularFile == true, before.isSymbolicLink != true,
                  let size = before.fileSize, size > 0, size <= limit else {
                throw WorkerError.invalid("Choose a nonempty file or ZIP up to 128 MiB. Each worker input must be at most 80 MiB.")
            }
            try fm.copyItem(at: fresh, to: target)
            #if os(iOS)
            try fm.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: target.path)
            #endif
            let after = try freshValues(fresh)
            let copied = try freshValues(target)
            guard after.isRegularFile == true, after.isSymbolicLink != true,
                  after.fileSize == size, after.contentModificationDate == before.contentModificationDate,
                  copied.isRegularFile == true, copied.isSymbolicLink != true, copied.fileSize == size else {
                throw WorkerError.invalid("The selected file changed during import. Select it again.")
            }
            try Task.checkCancellation()
        }
        // Files-picked copies and app-owned Imports/Exports are already
        // local. Do not ask a provider to resolve a copied temporary URL.
        let home = URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true).resolvingSymlinksInPath().path
        let parent = source.deletingLastPathComponent().resolvingSymlinksInPath().path
        if parent == home || parent.hasPrefix(home + "/") {
            try copyFresh(source)
        } else {
            #if os(iOS) || os(macOS)
            // External document providers need coordinated reads; the
            // existing importer retains its security-scoped access.
            let coordinator = NSFileCoordinator(filePresenter: nil)
            var coordinationError: NSError?
            var copyError: Error?
            coordinator.coordinate(readingItemAt: source, options: [], error: &coordinationError) { current in
                do { try copyFresh(current) } catch { copyError = error }
            }
            if let coordinationError { throw coordinationError }
            if let copyError { throw copyError }
            #else
            try copyFresh(source)
            #endif
        }
        guard fm.fileExists(atPath: target.path) else {
            throw WorkerError.invalid("The selected file is unavailable. Select it again in Files.")
        }
        try Task.checkCancellation()
        // The parser must consume the snapshot while it exists. No app-owned
        // input is removed, and staging is deleted on both success and error.
        return try read(target)
    }
}
