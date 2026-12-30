"""Selective GarlicTransfer 0.4.37 iOS plan-description backport (GPL-3.0).
Upstream d7499e998fe439f94dd26da69490c68fa72cfc15; v0.4.35 -> v0.4.37
changes to transfer progress/cloud upload capability checks are Tauri desktop,
not iOS. Keep native MAZEN transfer, entitlement enforcement, auth and backups
unchanged. Do not advertise verified cloud access without server verification.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def once(s,a,b):
    assert s.count(a)==1,(a[:80],s.count(a))
    return s.replace(a,b,1)
# Same clarification as the upstream iOS membership card, using MAZEN's
# existing localized plan UI instead of replacing its native auth/card.
clarification="PPR requests and failed jobs do not count toward a pass's successful-job allowance."
minute="PPR requests still count toward the per-minute limit."
check="Check GarlicSaves for current allowance, reset time and pricing."
p=root/'App/SupporterMembershipCard.swift'
s=p.read_text()
s=once(s,f'Text("{check}").font(.caption).foregroundStyle(.secondary)',
    f'Text("{clarification}").font(.caption).foregroundStyle(.secondary)\n                    Text("{minute}").font(.caption).foregroundStyle(.secondary)\n                    Text("{check}").font(.caption).foregroundStyle(.secondary)')
p.write_text(s)
p=root/'App/GarlicTransferApp.swift'
s=p.read_text()
s=once(s,'                Text("A one-time 30-day pass costs $5 and excludes cloud backups.")',
    '                Text("A 24-hour Priority pass costs $3 and allows up to 100 successful API jobs.")\n'
    '                Text("A one-time 30-day pass costs $5 and excludes cloud backups.")\n'
    f'                Text("{clarification}")\n                Text("{minute}")')
p.write_text(s)
translations={
"A 24-hour Priority pass costs $3 and allows up to 100 successful API jobs.":"تصريح أولوية 24 ساعة بسعر 3 دولارات يتيح حتى 100 عملية API ناجحة.",
clarification:"طلبات PPR والعمليات الفاشلة لا تُخصم من حصة العمليات الناجحة للتصريح.",
minute:"طلبات PPR تبقى محسوبة ضمن الحد في الدقيقة."
}
for locale in ["ar","en"]:
    p=root/f'App/Resources/{locale}.lproj/Localizable.strings'
    s=p.read_text()
    for k,v in translations.items():
        assert f'"{k}" =' not in s
        s+=f'\n"{k}" = "{v if locale=="ar" else k}";'
    p.write_text(s+'\n')
# Confirm original rate limit, free PPR diagnostic and console-safety
# regression code are still in the staged native tree.
assert 'Up to 15 jobs per minute, including PPR, and 2 active save jobs' in (root/'App/SupporterMembershipCard.swift').read_text()
assert 'freePPRLimitError' in (root/'Sources/GarlicCore/Worker.swift').read_text()
assert 'testFreePPRLimitSpecificToRejectedPairing' in (root/'Tests/GarlicCoreTests/WorkerTests.swift').read_text()
print("0.4.37 iOS plan wording backport applied; no server, authorization, transfer or cloud entitlement changes.")
