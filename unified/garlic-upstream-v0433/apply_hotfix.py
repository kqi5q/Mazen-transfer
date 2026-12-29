"""Backport official GarlicTransfer v0.4.33 global-settings refusal.

Source: https://github.com/earthonion/GarlicTransfer/releases/tag/v0.4.33
Keep MAZEN's existing transport, account approval and per-user registry.
The actual header validation is shared with the Swift regression tests.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
def replace(path, old, new):
    p = root / path
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit(f"Expected unique 0.4.33 integration anchor in {path}: {old[:60]}")
    p.write_text(s.replace(old, new, 1))

replace("Sources/GarlicCore/UploadWire.swift", "public enum UploadWire {", '''public enum UploadWire {
    /// Both source channels must refuse global registry (console settings)
    /// immediately at the authenticated header, before any body or reply.
    public static func sourceHeaderSize(_ data:Data)throws->UInt64 {
        guard data.count==16,let size=PairingWire.read64(data,8),size<=4_000_000 else {
            throw WorkerError.invalid("Invalid source command header")
        }
        guard data[data.startIndex] != 0xb4 else {
            throw WorkerError.invalid("Upload stopped. Uncheck Copy Console Settings on the PS5 and start a new transfer.")
        }
        return size
    }''')
replace("App/NativeUpload.swift",
        '        guard b.count==16,let size=PairingWire.read64(data,8),size<=4_000_000 else{throw WorkerError.invalid("Invalid source command header")}',
        '        let size=try UploadWire.sourceHeaderSize(data)')
replace("App/NativeUpload.swift", "case 0x94,0xb0,0xb1,0xb4:", "case 0x94,0xb0,0xb1:")
p = root / "App/NativeUpload.swift"
s = p.read_text()
start = "            case 0xb4:\n"
end = "            case 0xb5:\n"
if s.count(start) != 1 or s.count(end) != 1:
    raise SystemExit("Expected unique upstream settings/data cases")
a, b = s.index(start), s.index(end)
if b <= a or "Global registry response key=" not in s[a:b]:
    raise SystemExit("Unexpected legacy global registry branch")
p.write_text(s[:a] + s[b:])

# User-facing error is localized at display time; add explicit preflight advice.
replace("App/NativeUpload.swift",
        '        await report("[Preflight] Checking \\(package.count) images, \\(package.bytes) bytes, catalogue and hashes.")',
        '        await report("On PS5, select saved data only. Leave Copy Console Settings unchecked.")\n        await report("[Preflight] Checking \\(package.count) images, \\(package.bytes) bytes, catalogue and hashes.")')
strings = root / "App/Resources/ar.lproj/Localizable.strings"
with strings.open("a") as f:
    f.write('\n"Upload stopped. Uncheck Copy Console Settings on the PS5 and start a new transfer." = "توقف الرفع لحماية إعدادات جهازك. ألغِ تحديد نسخ إعدادات الجهاز في PS5 وابدأ عملية نقل جديدة.";\n'
            '"On PS5, select saved data only. Leave Copy Console Settings unchecked." = "اختر البيانات المحفوظة فقط في PS5، واترك نسخ إعدادات الجهاز غير محدد.";\n')
replace("Tests/GarlicCoreTests/UploadWireTests.swift", "final class UploadWireTests:XCTestCase {", '''final class UploadWireTests:XCTestCase {
    func testGlobalConsoleSettingsHeaderIsRejectedBeforeBodyOrReply()throws {
        func header(_ command:UInt8,_ size:UInt64)->Data {
            Data([command,0,1,0,0,0,0,0])+PairingWire.le64(size)
        }
        // Zero, normal and largest accepted declared body: all must stop at header.
        for size in [UInt64(0),16,4_000_000] {
            XCTAssertThrowsError(try UploadWire.sourceHeaderSize(header(0xb4,size))) { error in
                XCTAssertTrue(error.localizedDescription.contains("Copy Console Settings"))
            }
        }
        // Preserve user registry and normal source protocol; malformed is refused.
        XCTAssertEqual(try UploadWire.sourceHeaderSize(header(0xb5,24)),24)
        XCTAssertEqual(try UploadWire.sourceHeaderSize(header(0xb1,0)),0)
        XCTAssertEqual(try UploadWire.sourceHeaderSize(header(0x92,4_000_000)),4_000_000)
        XCTAssertThrowsError(try UploadWire.sourceHeaderSize(Data([0xb4])))
        XCTAssertThrowsError(try UploadWire.sourceHeaderSize(header(0xb5,4_000_001)))
    }''')

# Static integration of the real command/data entry point, both before body read.
s = p.read_text()
assert s.count('let h=try SourceHeader(r.receive(end))') == 2
assert s.count('let size=try UploadWire.sourceHeaderSize(data)') == 1
assert 'case 0xb4:' not in s and '0xb1,0xb4' not in s
assert 'Global registry response key=' not in s
assert 'case 0xb5:' in s and 'User registry response key=' in s
print("GarlicTransfer v0.4.33: both upload channels fail closed on global settings, per-user handling preserved; Swift regression added.")
