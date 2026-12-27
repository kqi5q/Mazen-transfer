    /// Only the immutable revision-zero bytes for the same verified path in a live archive.
    /// No caller-supplied filesystem path, and no writes or restore operation.
    public func originalData(for slot: SmartSaveSlot) throws -> Data {
        let live = try current(slot.archiveID)
        _ = try locate(slot, in:live)
        let first = try original(slot.archiveID)
        guard let record = first.files.first(where:{$0.path==slot.relativePath}), record.validSave,
              record.hash==slot.originalSHA256 else {
            throw Self.invalid("Original save identity could not be verified.")
        }
        let data = try checkedData(record,in:folder(slot.archiveID))
        try Self.validateJSAV(data)
        return data
    }

