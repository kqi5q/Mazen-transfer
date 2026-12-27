from pathlib import Path
import shutil
import sys

# Run after the existing pinned Build117 prepare_transfer.py and all overlays.
# Only the native import snapshot and display-only log redaction are changed.
root = Path(sys.argv[1]).resolve()
overlay = Path(__file__).resolve().parent / "overlay"
shutil.copytree(overlay, root, dirs_exist_ok=True)

app = root / "App/GarlicTransferApp.swift"
s = app.read_text()
old = """                        let values=try url.resourceValues(forKeys:[.isRegularFileKey,.fileSizeKey,.isSymbolicLinkKey])
                        guard values.isRegularFile==true,values.isSymbolicLink != true,let size=values.fileSize,size>0,size<=128*1024*1024 else{throw WorkerError.invalid("Choose a nonempty file or ZIP up to 128 MiB. Each worker input must be at most 80 MiB.")}
                        let bytes=try Data(contentsOf:url,options:.mappedIfSafe)
                        let zip=url.pathExtension.lowercased()=="zip" || bytes.starts(with:[80,75,3,4])
                        if op == .encrypt {
                            guard zip else{throw WorkerError.invalid("Encrypt needs a decrypted ZIP or an editable folder. For encrypted images, choose Resign or Decrypt.")}
                            return try SaveOwner.importDecryptedArchives(bytes,limit:WorkerClient.maxInput)
                        }
                        if zip {return try SaveOwner.importEncryptedImages(bytes,limit:WorkerClient.maxInput)}
                        guard bytes.count<=WorkerClient.maxInput else{throw WorkerError.invalid("Each raw save must be at most 80 MiB.")}
                        return [SaveOwner.HandoffEntry(name:url.lastPathComponent,bytes:bytes)]"""
new = """                        try SaveImportSnapshot.withSnapshot(url,limit:128*1024*1024) { snapshot in
                            // Snapshot is app-local and retained for the parser. Use a
                            // regular Data read so returned bytes need not keep a mapped
                            // backing file after the disposable staging directory closes.
                            let bytes=try Data(contentsOf:snapshot)
                            let zip=url.pathExtension.lowercased()=="zip" || bytes.starts(with:[80,75,3,4])
                            if op == .encrypt {
                                guard zip else{throw WorkerError.invalid("Encrypt needs a decrypted ZIP or an editable folder. For encrypted images, choose Resign or Decrypt.")}
                                return try SaveOwner.importDecryptedArchives(bytes,limit:WorkerClient.maxInput)
                            }
                            if zip {return try SaveOwner.importEncryptedImages(bytes,limit:WorkerClient.maxInput)}
                            guard bytes.count<=WorkerClient.maxInput else{throw WorkerError.invalid("Each raw save must be at most 80 MiB.")}
                            return [SaveOwner.HandoffEntry(name:url.lastPathComponent,bytes:bytes)]
                        }"""
if s.count(old) != 1:
    raise SystemExit("Expected exact native Build117 import implementation")
app.write_text(s.replace(old,new,1))

log = root / "App/WorkflowUtilities.swift"
s = log.read_text()
old = "        var value=String(input.prefix(1000))"
new = """        // Upstream v0.4.32 credential masking recognizes full Bearer/Basic
        // headers and unknown token formats; preserve the original 1000-char
        // output cap and the existing broad local redaction below.
        var value=String(PrivacyText.redactCredentials(String(input.prefix(4096))).prefix(1000))"""
if s.count(old)!=1:
    raise SystemExit("Expected exact display-only ReportLine redaction anchor")
log.write_text(s.replace(old,new,1))
