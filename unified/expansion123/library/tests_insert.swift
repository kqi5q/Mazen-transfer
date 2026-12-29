    func testLibrary123ExactObservationsInventoryAndCompare() async throws {
        let tmp = try scratch()
        defer { try? FileManager.default.removeItem(at:tmp) }
        let root = tmp.appendingPathComponent("store")
        let manager = try SmartSaveManager(root:root)
        let a = tmp.appendingPathComponent("before.zip")
        let b = tmp.appendingPathComponent("after.zip")
        let c = tmp.appendingPathComponent("other.zip")
        let base = [("slot/SARC0007",jsav(7)),("slot/sce_sys/param.sfo",sfo()),
                    ("slot/sce_sys/keystone",Data(repeating:10,count:96)),("slot/chives.json",Data("{}".utf8))]
        _ = try writeZIP(base,to:a)
        _ = try writeZIP(base,to:b)
        var otherSFO=sfo()
        otherSFO[otherSFO.count-1] = 9
        let other=base.map { ($0.0,$0.0.hasSuffix("param.sfo") ? otherSFO:$0.1) }
        _ = try writeZIP(other,to:c)
        let imported=try await manager.importFiles([a,b,c])
        let original=imported[0], target=imported[1], wrongAccount=imported[2]
        let changed=try await manager.replace(original.slots[0],data:jsav(8))
        try await manager.recordConsoleObservation(original.id,revision:0,outcome:.worked)
        try await manager.recordConsoleObservation(original.id,revision:changed.revision,outcome:.crashed)
        let last=try await manager.lastSuccessfulRevision(original.id)
        XCTAssertEqual(last,0)
        let secondManager=try SmartSaveManager(root:root)
        let observations=try await secondManager.consoleObservations(original.id)
        XCTAssertEqual(observations.count,2)
        let pairs=try await manager.compareReimport(before:original.id,revision:0,after:target.id,afterRevision:target.revision)
        XCTAssertEqual(pairs.count,1)
        XCTAssertEqual(pairs[0].before.sha256,pairs[0].after.sha256)
        let bytes=try await manager.exactRevisionData(pairs[0].before)
        XCTAssertEqual(bytes,jsav(7))
        let different=try await manager.compareReimport(before:original.id,revision:changed.revision,after:target.id,afterRevision:target.revision)
        XCTAssertNotEqual(different[0].before.sha256,different[0].after.sha256)
        do {_ = try await manager.compareReimport(before:original.id,revision:0,after:wrongAccount.id,afterRevision:wrongAccount.revision);XCTFail("Wrong account matched")} catch {}
        let restored=try await manager.restore(original.id,revision:0)
        XCTAssertGreaterThan(restored.revision,changed.revision)
        XCTAssertEqual(restored.slots[0].sha256,original.slots[0].sha256)
        let inventory=try await manager.inventory()
        XCTAssertEqual(inventory.archiveCount,3)
        XCTAssertGreaterThan(inventory.referencedBytes,inventory.uniqueBytes)
        XCTAssertGreaterThan(inventory.duplicatedHashes,0)
        XCTAssertGreaterThan(inventory.originalZIPBytes,0)
    }

