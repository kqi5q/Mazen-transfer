    func library123History(_ archive: SmartSaveArchive) async throws -> [SmartSaveRevision] {
        try await getManager().backups(archive.id)
    }
    func library123Results(_ archive: SmartSaveArchive) async throws -> [SmartSaveManager.ConsoleObservation] {
        try await getManager().consoleObservations(archive.id)
    }
    func library123Record(_ archive: SmartSaveArchive, revision: Int, outcome: SmartSaveManager.ConsoleObservation.Outcome) async throws {
        try await getManager().recordConsoleObservation(archive.id, revision: revision, outcome: outcome)
    }
    func library123LastWorked(_ archive: SmartSaveArchive) async throws -> Int? {
        try await getManager().lastSuccessfulRevision(archive.id)
    }
    func library123Inventory() async throws -> SmartSaveManager.LibraryInventory {
        try await getManager().inventory()
    }
    func library123Compare(_ archive: SmartSaveArchive, revision: Int, after: SmartSaveArchive) async throws -> [SmartSaveManager.SlotComparison] {
        try await getManager().compareReimport(before: archive.id, revision: revision, after: after.id, afterRevision: after.revision)
    }
    func library123Semantic(_ pair: SmartSaveManager.SlotComparison) async throws -> SmartCopyComparison {
        guard !busy,!syncBusy,active==nil else {throw UnifiedFailure(message:"Save and close the current editor first")}
        busy=true;defer{busy=false}
        let manager=try getManager()
        let a=try await manager.exactRevisionData(pair.before), b=try await manager.exactRevisionData(pair.after)
        let req=SmartCopyRequest(action:"compare",source:a,target:b,sourceSHA256:pair.before.sha256,targetSHA256:pair.after.sha256,selection:nil)
        let payload=try await Task.detached(priority:.utility){try JSONEncoder().encode(req)}.value
        let response=try await runtime.request("/api/mazen/copy",body:payload,contentType:"application/json",timeout:120)
        return try await Task.detached(priority:.utility){try JSONDecoder().decode(SmartCopyComparison.self,from:response)}.value
    }
