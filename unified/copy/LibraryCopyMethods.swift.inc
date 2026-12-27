    // Copy / compare operates on private manager working copies, never on the web editor's mutable session.
    private func copyBytes(_ manager: SmartSaveManager, _ slot: SmartSaveSlot) async throws -> Data {
        guard slot.supported, slot.name.hasPrefix("SARC") else {
            throw UnifiedFailure(message:"Unsupported story save")
        }
        let slots = try await manager.slots(in:slot.archiveID)
        guard slots.contains(slot) else { throw UnifiedFailure(message:"Save revision changed; inspect again") }
        let file = try await manager.workingFile(for:slot)
        do {
            let bytes = try await Task.detached(priority:.utility) { try Data(contentsOf:file,options:.mappedIfSafe) }.value
            try await manager.discardWorkingFile(file)
            guard bytes.count <= 32*1024*1024, SmartSaveManager.sha256(bytes)==slot.sha256 else {
                throw UnifiedFailure(message:"Copy input too large or changed")
            }
            return bytes
        } catch {
            try? await manager.discardWorkingFile(file)
            throw error
        }
    }

    private func copyCall<T: Decodable & Sendable>(_ action:String, source:SmartSaveSlot, target:SmartSaveSlot,
                                                selection:[String]?=nil, type:T.Type) async throws -> T {
        guard !busy,!syncBusy,source.id != target.id else {
            throw UnifiedFailure(message:"Choose two different saves; finish current work first")
        }
        busy=true;defer{busy=false}
        let manager = try getManager()
        guard active == nil else { throw UnifiedFailure(message:"Save and close the current editor first") }
        let a = try await copyBytes(manager,source), b = try await copyBytes(manager,target)
        let req = SmartCopyRequest(action:action,source:a,target:b,sourceSHA256:source.sha256,targetSHA256:target.sha256,selection:selection)
        let payload = try await Task.detached(priority:.utility) { try JSONEncoder().encode(req) }.value
        let response = try await runtime.request("/api/mazen/copy",body:payload,contentType:"application/json",timeout:120)
        return try await Task.detached(priority:.utility) { try JSONDecoder().decode(type,from:response) }.value
    }

    func inspectCopy(source:SmartSaveSlot,target:SmartSaveSlot) async throws -> SmartCopyInspection {
        try await copyCall("inspect",source:source,target:target,type:SmartCopyInspection.self)
    }

    func compareCopy(source:SmartSaveSlot,target:SmartSaveSlot) async throws -> SmartCopyComparison {
        try await copyCall("compare",source:source,target:target,type:SmartCopyComparison.self)
    }

    func compareOriginalCopy(_ slot:SmartSaveSlot) async throws -> SmartCopyComparison {
        guard !busy,!syncBusy else {throw UnifiedFailure(message:"Finish current work first")}
        busy=true;defer{busy=false}
        let manager=try getManager()
        guard active==nil else {throw UnifiedFailure(message:"Save and close the current editor first")}
        let a=try await manager.originalData(for:slot), b=try await copyBytes(manager,slot)
        guard a.count<=32*1024*1024,SmartSaveManager.sha256(a)==slot.originalSHA256 else {
            throw UnifiedFailure(message:"Original save data could not be verified")
        }
        let req=SmartCopyRequest(action:"compare",source:a,target:b,sourceSHA256:slot.originalSHA256,targetSHA256:slot.sha256,selection:nil)
        let payload=try await Task.detached(priority:.utility){try JSONEncoder().encode(req)}.value
        let response=try await runtime.request("/api/mazen/copy",body:payload,contentType:"application/json",timeout:120)
        return try await Task.detached(priority:.utility){try JSONDecoder().decode(SmartCopyComparison.self,from:response)}.value
    }

    func previewCopy(source:SmartSaveSlot,target:SmartSaveSlot,selection:[String]) async throws -> SmartCopyPreview {
        let result = try await copyCall("preview",source:source,target:target,selection:selection,type:SmartCopyPreview.self)
        guard result.sourceSHA256==source.sha256, result.targetSHA256==target.sha256,
              result.outputSHA256==SmartSaveManager.sha256(result.output), result.outputSHA256 != target.sha256 else {
            throw UnifiedFailure(message:"Copy preview did not match the selected revisions")
        }
        return result
    }

    func commitCopy(source:SmartSaveSlot,target:SmartSaveSlot,proposal:SmartCopyPreview) async throws {
        guard !busy,!syncBusy,source.id != target.id else { throw UnifiedFailure(message:"Finish current work first") }
        busy=true;defer{busy=false}
        let manager = try getManager()
        guard active == nil,proposal.sourceSHA256==source.sha256,proposal.targetSHA256==target.sha256,
              proposal.outputSHA256==SmartSaveManager.sha256(proposal.output), proposal.outputSHA256 != target.sha256 else {
            throw UnifiedFailure(message:"Invalid or stale copy preview")
        }
        // Recheck both revisions and actual object bytes; a stale preview is never committed.
        _ = try await copyBytes(manager,source)
        _ = try await copyBytes(manager,target)
        try SmartSaveManager.validateJSAV(proposal.output)
        let revised = try await manager.replace(target,data:proposal.output)
        guard revised.slots.first(where:{$0.id==target.id})?.sha256==proposal.outputSHA256 else {
            throw UnifiedFailure(message:"Destination readback failed")
        }
        await reload()
        message="تم نسخ العناصر إلى التخزينة المحددة فقط. النسخة الأصلية محفوظة."
    }
