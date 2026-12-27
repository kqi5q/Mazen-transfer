"""Integrate stateless copy/compare into generated sources without changing the original editor."""
from pathlib import Path
import shutil
import sys

BASE=Path(__file__).resolve().parents[1]
MODE=sys.argv[1]
ROOT=Path(sys.argv[2]).resolve()
def replace(s,a,b):
    if s.count(a)!=1:raise SystemExit('Copy feature integration anchor changed: '+a[:100])
    return s.replace(a,b,1)
if MODE=='bridge':
    # ROOT is the generated garagemobile package (contains upstream and unified.py).
    shutil.copy2(BASE/'copy/mazen_copy.py',ROOT/'upstream/engine/mazen_copy.py')
    p=ROOT/'unified.py'
    s=p.read_text()
    s=replace(s,"                if route.path not in ('/api/mazen/open','/api/mazen/close'):\n                    return super().do_POST()",
              "                if route.path == '/api/mazen/copy':\n                    import mazen_copy\n                    return mazen_copy.endpoint(app,self)\n                if route.path not in ('/api/mazen/open','/api/mazen/close'):\n                    return super().do_POST()")
    # The copy/compare request never changes a web editor or local resume marker.
    s=replace(s,"                if route.path not in ('/api/mazen/open','/api/mazen/close'):\n                    resume.capture(",
                "                if route.path not in ('/api/mazen/open','/api/mazen/close','/api/mazen/copy'):\n                    resume.capture(")
    p.write_text(s)
elif MODE=='native':
    # ROOT is the generated original GarlicTransfer-main/ios, after overlay copy.
    p=ROOT/'App/UnifiedGarage.swift'
    s=p.read_text()
    s=replace(s,'contentType: String = "application/octet-stream") async throws -> Data {','contentType: String = "application/octet-stream", timeout: TimeInterval = 25) async throws -> Data {')
    s=replace(s,'request.timeoutInterval = 25','request.timeoutInterval = timeout')
    s=replace(s,'            let message = (try? JSONDecoder().decode(APIError.self, from: data))?.error ?? "request_failed"\n            throw UnifiedFailure(message: message)', '''            let info = try? JSONDecoder().decode(APIError.self, from:data)
            let message = info?.error ?? "request_failed"
            let detail = path == "/api/mazen/copy" ? info?.detail : nil
            throw UnifiedFailure(message: [message,detail].compactMap{$0}.filter{!$0.isEmpty}.joined(separator:": "))''')
    s=replace(s,'private struct APIError: Decodable { let error: String }','private struct APIError: Decodable { let error: String; let detail: String? }')
    anchor='    func isImported(_ source: UUID) -> Bool'
    s=replace(s,anchor,(BASE/'copy/LibraryCopyMethods.swift.inc').read_text()+'\n'+anchor)
    anchor='    @State private var showTrash=false'
    s=replace(s,anchor,anchor+'\n    @State private var showCopy=false')
    anchor='                Button {showTrash=true} label:'
    s=replace(s,anchor,'''                Button {showCopy=true} label:{Label(l("نسخ الأطقم والمركبات ومقارنة التخزينات","Copy outfits and vehicles / compare saves"),systemImage:"doc.on.doc")}
                    .disabled(library.archives.flatMap(\\.slots).filter{$0.supported && $0.name.hasPrefix("SARC")}.isEmpty)
                    .accessibilityIdentifier("smart-copy-open")
''' + anchor)
    anchor='        .sheet(item:$share) {item in UnifiedShare(url:item.url)}'
    s=replace(s,anchor,anchor+'\n        .sheet(isPresented:$showCopy) {SmartCopyView(library:library)}')
    p.write_text(s)
    # Insert a small read-only original accessor in the generated manager, preserving other overlays.
    p=ROOT/'Sources/GarlicCore/SmartSaveManager.swift'
    s=p.read_text()
    anchor='    public func workingFile(for slot: SmartSaveSlot) throws -> URL {'
    s=replace(s,anchor,(BASE/'copy/ManagerOriginalMethods.swift.inc').read_text()+anchor)
    p.write_text(s)
else:
    raise SystemExit('Unknown copy staging mode')
print('Staged copy/compare feature:',MODE)
