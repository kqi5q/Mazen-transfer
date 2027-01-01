"""Selective GarlicTransfer 0.4.35 backport, GPL-3.0; official commit 016c2c9db5dd174ebedefb10f7f40c1939cc7011.
MAZEN retains its existing account API/credentials, transfer protocol and console-settings safeguard.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def replace_once(s,a,b):
    assert s.count(a)==1, f"Missing unique anchor {a[:80]}"
    return s.replace(a,b,1)
p=root/'App/GarlicTransferApp.swift'
s=p.read_text()
s=replace_once(s,'supporterBenefit("No API Job Rate Limits",detail:"Process jobs without API job rate limits.",symbol:"infinity")','supporterBenefit("Personal Priority limits",detail:"Up to 15 jobs per minute, including PPR, and 2 active save jobs",symbol:"gauge.with.dots.needle.50percent")')
a=s.index('            ViewThatFits(in:.horizontal) {',s.index('    private var supportOfferCard:some View {'))
b=s.index('            Link(destination:URL(string:"https://garlicsaves.com/donate/priority")!)',a)
s=s[:a]+'''            VStack(alignment:.leading,spacing:12) {
                priorityPlan("Monthly Supporter",price:"$5",detail:"Per month. Renews until canceled.")
                Divider()
                priorityPlan("Four-month Supporter",price:"$15",detail:"120 days. No automatic renewal.")
                Divider()
                priorityPlan("Annual Supporter",price:"$39.99",detail:"365 days. No automatic renewal.")
                Text("All three plans include 25 GB of private cloud backups.")
                Text("A one-time 30-day pass costs $5 and excludes cloud backups.")
                Text("Free transfers currently allow 15 PPR requests per rolling 12 hours.")
                Text("The free save queue holds up to 500 waiting jobs across all free users.")
                Text("Check GarlicSaves for current allowance, reset time and pricing.")
            }.font(.caption).foregroundStyle(.secondary)
                .fixedSize(horizontal:false,vertical:true).frame(maxWidth:.infinity,alignment:.leading)
'''+s[b:]
s=replace_once(s,'    private var supportOfferCard:some View {','''    private func priorityPlan(_ title:String,price:String,detail:String)->some View {
        VStack(alignment:.leading,spacing:4) {
            Text(LocalizedStringKey(title)).font(.caption.weight(.medium))
            Text(verbatim:price).font(.title2.bold()).foregroundStyle(.primary)
            Text(LocalizedStringKey(detail)).font(.caption)
        }.frame(maxWidth:.infinity,alignment:.leading)
    }
    private var supportOfferCard:some View {''')
s=s.replace('https://garlicsaves.com/donate/priority','https://garlicsaves.com/plans/priority')
p.write_text(s)
p=root/'App/SupporterMembershipCard.swift'
s=p.read_text()
s=replace_once(s,'benefit("No API job rate limits",symbol:"infinity")','''if isActive {
                    benefit("Personal Priority limits",symbol:"gauge.with.dots.needle.50percent")
                    Text("Up to 15 jobs per minute, including PPR, and 2 active save jobs").font(.caption).foregroundStyle(.secondary)
                    Text("Check GarlicSaves for current allowance, reset time and pricing.").font(.caption).foregroundStyle(.secondary)
                }''')
s=s.replace('https://garlicsaves.com/donate/priority','https://garlicsaves.com/plans/priority')
p.write_text(s)
# The older MAZEN worker already exposes pairing HTTP errors and does not retry
# rejected POSTs. Distinguish explicit free-PPR limit response, including code-only
# payloads; preserve other HTTP/transport paths. Redact actual worker key.
p=root/'Sources/GarlicCore/Worker.swift'
s=p.read_text()
a='''        if http.statusCode>=500 || http.statusCode==408 { throw WorkerError.submissionUnconfirmed("pairing HTTP \\(http.statusCode)") }
        try check(data,http)'''
b='''        if let allowance=Self.freePPRLimitError(data,status:http.statusCode,known:[key]) {throw allowance}
        if http.statusCode>=500 || http.statusCode==408 { throw WorkerError.submissionUnconfirmed("pairing HTTP \\(http.statusCode)") }
        try check(data,http)'''
s=replace_once(s,a,b)
a='    public func derivePairingKeys(client:Data,server:Data,key:String,deadline:Date,report:@escaping @Sendable (String) async -> Void) async throws -> DerivedKeys {'
s=replace_once(s,a,'''    /// A rejected free PPR request is not an accepted job and must not be auto-retried.
    static func freePPRLimitError(_ data:Data,status:Int,known:[String]=[])->WorkerError? {
        guard status == 429, data.count <= 65_536,
              let response=(try? JSONSerialization.jsonObject(with:data)) as? [String:Any] else{return nil}
        let message=response["error"] as? String
        guard response["code"] as? String == "free_ppr_network_limit" || message?.hasPrefix("Free PPR ") == true else{return nil}
        let fallback="Free PPR allowance exhausted. Check your GarlicSaves account for the current reset time."
        let safe=PrivacyText.redactCredentials(message ?? fallback,known:known)
        return .http(status,String(safe.prefix(180)))
    }
'''+a)
p.write_text(s)
p=root/'Tests/GarlicCoreTests/WorkerTests.swift'
s=p.read_text()
s=replace_once(s,'final class WorkerTests: XCTestCase {','''final class WorkerTests: XCTestCase {
    func testFreePPRLimitSpecificToRejectedPairing() throws {
        let limit=Data(#"{"code":"free_ppr_network_limit","error":"Free PPR allowance reached. Reset in 7 hours."}"#.utf8)
        XCTAssertEqual(WorkerClient.freePPRLimitError(limit,status:429)?.localizedDescription,
                       "GarlicSaves HTTP 429: Free PPR allowance reached. Reset in 7 hours.")
        let codeOnly=Data(#"{"code":"free_ppr_network_limit"}"#.utf8)
        XCTAssertTrue(WorkerClient.freePPRLimitError(codeOnly,status:429)?.localizedDescription.contains("reset time") == true)
        let old=Data(#"{"error":"Free PPR limit reached"}"#.utf8)
        XCTAssertNotNil(WorkerClient.freePPRLimitError(old,status:429))
        XCTAssertNil(WorkerClient.freePPRLimitError(limit,status:403))
        XCTAssertNil(WorkerClient.freePPRLimitError(Data(#"{"error":"Busy"}"#.utf8),status:429))
        XCTAssertNil(WorkerClient.freePPRLimitError(Data("not JSON".utf8),status:429))
        let secret=Data(#"{"code":"free_ppr_network_limit","error":"Free PPR blocked for test-secret-token"}"#.utf8)
        XCTAssertFalse(WorkerClient.freePPRLimitError(secret,status:429,known:["test-secret-token"])!.localizedDescription.contains("test-secret-token"))
    }
''')
p.write_text(s)
translations={
"GarlicSaves HTTP 429: {0}":"بلغت حد الطلبات في GarlicSaves (429). راجع حسابك لمعرفة موعد إعادة الحصة. رسالة الخادم: {0}",
"Personal Priority limits":"حدود الأولوية الشخصية",
"Monthly Supporter":"داعم شهري",
"Four-month Supporter":"داعم لأربعة أشهر",
"Annual Supporter":"داعم سنوي",
"Per month. Renews until canceled.":"شهريًا. يتجدد حتى الإلغاء.",
"120 days. No automatic renewal.":"120 يومًا دون تجديد تلقائي.",
"365 days. No automatic renewal.":"365 يومًا دون تجديد تلقائي.",
"All three plans include 25 GB of private cloud backups.":"تشمل الخطط الثلاث 25 غيغابايت للنسخ الاحتياطية السحابية الخاصة.",
"A one-time 30-day pass costs $5 and excludes cloud backups.":"تصريح 30 يومًا لمرة واحدة بسعر 5 دولارات دون نسخ سحابي.",
"Up to 15 jobs per minute, including PPR, and 2 active save jobs":"حتى 15 عملية في الدقيقة، بما فيها PPR، وعمليتا تخزين نشطتان.",
"Free transfers currently allow 15 PPR requests per rolling 12 hours.":"يسمح النقل المجاني حاليًا بـ15 طلب PPR خلال كل 12 ساعة متحركة.",
"The free save queue holds up to 500 waiting jobs across all free users.":"يستوعب طابور التخزينات المجاني حتى 500 عملية انتظار مشتركة بين جميع المستخدمين المجانيين.",
"Check GarlicSaves for current allowance, reset time and pricing.":"راجع حساب GarlicSaves لمعرفة الحصة الحالية وموعد تجديدها والأسعار."
}
for locale in ['ar','en']:
    p=root/f'App/Resources/{locale}.lproj/Localizable.strings'
    s=p.read_text()
    for k,v in translations.items():
        if f'"{k}" =' not in s:s+=f'\n"{k}" = "{v if locale=="ar" else k}";'
    p.write_text(s+'\n')
p=root/'App/AppLocalization.swift'
s=p.read_text()
s=replace_once(s,'        "Import failed: {0}",','        "Import failed: {0}",\n        "GarlicSaves HTTP 429: {0}",')
p.write_text(s)
# XCTest: do not attempt querying nonrunning DocumentsApp. The actual
# document picker is still required; no fixtures are imported by a test hook.
p=root/'UITests/UnifiedImportUITests.swift'
s=p.read_text()
start=s.index('    func testSingleSystemPickerImportsZIP()')
end=s.index('\n    func test',start+1)
test=s[start:end]
test=replace_once(test,'        let documents=XCUIApplication(bundleIdentifier:"com.apple.DocumentsApp")','''        let documents=XCUIApplication(bundleIdentifier:"com.apple.DocumentsApp")
        func runningHosts()->[XCUIApplication] {
            [app!,documents].filter { $0.state != .notRunning && $0.state != .unknown }
        }
        let initial=XCTAttachment(screenshot:XCUIScreen.main.screenshot())
        initial.name="Real Files picker immediately after open";initial.lifetime = .keepAlways;add(initial)''')
assert test.count('[app!,documents]')==4
test=test.replace('for host in [app!,documents]','for host in runningHosts()')
test=replace_once(test,'app.debugDescription+"\\nDocuments App:\\n"+documents.debugDescription','app.debugDescription+"\\nDocuments App:\\n"+(runningHosts().contains(where:{$0 === documents}) ? documents.debugDescription : "Not running")')
s=s[:start]+test+s[end:]
p.write_text(s)
assert 'file.tap()' in s and 'dismissNoticeAndCheck("SARC0009")' in s
print("0.4.35 plans, PPR diagnostics, and active-host XCTest guard applied; no change to auth, limits enforcement or upload safety.")
