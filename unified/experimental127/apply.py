from pathlib import Path
import subprocess,sys
root=Path(sys.argv[1]).resolve()
patch=Path(__file__).with_name('experimental.patch')
subprocess.run(['patch','--batch','--forward','-d',str(root),'-p1','-i',str(patch)],check=True)

def replace_once(path,old,new):
    file=root/path
    text=file.read_text()
    if text.count(old)!=1:
        raise SystemExit(f'Missing unique beta integration anchor in {path}: {old[:100]!r} (count={text.count(old)})')
    file.write_text(text.replace(old,new,1))

# Contextual MAZEN bubbles follow user-visible transfer/connection states, without
# exposing save names, owner IDs, or account data.
replace_once(Path('App/GarlicTransferApp.swift'),
'''    private var mazenExtrasArabic:Bool {model.uiLocale.language.languageCode?.identifier == "ar"}''',
'''    private var mazenExtrasArabic:Bool {model.uiLocale.language.languageCode?.identifier == "ar"}
    private var companionStatus:String? {
        if model.pairing {return mazenExtrasArabic ? "جارٍ الاقتران بجهاز PS5" : "Pairing with PS5"}
        if model.searching {return mazenExtrasArabic ? "أبحث عن جهاز PS5 قريب" : "Looking for a nearby PS5"}
        if model.uploading {return mazenExtrasArabic ? "جارٍ رفع التخزينة إلى PS5" : "Uploading save to PS5"}
        if model.downloading {return mazenExtrasArabic ? "جارٍ تنزيل التخزينة من PS5" : "Downloading save from PS5"}
        if model.busy {return mazenExtrasArabic ? "أعمل على طلبك الآن" : "Working on your request"}
        if model.selectedConsole == nil {return mazenExtrasArabic ? "ابحث عن PS5 لبدء النقل" : "Find a PS5 to begin"}
        if !model.selectedIsPaired {return mazenExtrasArabic ? "ظهر الجهاز؛ أكمل الاقتران أولًا" : "Console found — pair it first"}
        if !model.backendReady {return mazenExtrasArabic ? "فعّل GarlicSaves أو العامل المحلي" : "Enable GarlicSaves or the local worker"}
        let pending=model.currentBatch(model.operation).filter{$0.phase != "done"}.count
        if pending>0 {return mazenExtrasArabic ? "لديك \\(pending) تخزينات جاهزة للاستكمال" : "\\(pending) save(s) ready to resume"}
        return mazenExtrasArabic ? "كل شيء جاهز؛ اختر تخزينة" : "Ready — choose a save"
    }''')
replace_once(Path('App/GarlicTransferApp.swift'),
'''StudioTabBar(tab:$tab,appearance:studio,arabic:mazenExtrasArabic,hasUpdate:updates.updateAvailable,fallbackTint:accent,status:model.pairing ? (mazenExtrasArabic ? "جارٍ الاقتران" : "Pairing") : model.searching ? (mazenExtrasArabic ? "أبحث عن PS5" : "Finding PS5") : model.busy ? (mazenExtrasArabic ? "جارٍ الشغل" : "Working") : nil)''',
'''StudioTabBar(tab:$tab,appearance:studio,arabic:mazenExtrasArabic,hasUpdate:updates.updateAvailable,fallbackTint:accent,status:companionStatus)''')
replace_once(Path('App/GarlicTransferApp.swift'),
'''        .tint(accent)
        .onChange(of:tab){_,value in''',
'''        .tint(accent)
        .task {
            guard ProcessInfo.processInfo.arguments.contains("--mazen-live-activity-smoke") else{return}
            let marker=FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0].appendingPathComponent("mazen-live-activity-smoke.txt")
            try? FileManager.default.removeItem(at:marker)
            let result=await MazenLiveActivityManager.shared.runSimulatorSmoke()
            try? Data(result.utf8).write(to:marker,options:.atomic)
        }
        .onChange(of:tab){_,value in''')
replace_once(Path('App/GarlicTransferApp.swift'),
'''        task=Task { [weak self] in''',
'''        if !localImport && !localHelperControl {
            MazenLiveActivityManager.shared.start(status:"Starting save transfer",progress:0)
        }
        task=Task { [weak self] in''')

# Feed real queue/transfer progress and lifecycle into ActivityKit. Progress is
# a completed-work fraction, not a fabricated byte counter.
replace_once(Path('App/WorkExecutionLease.swift'),
'''        counts=(max(0,done),max(0,total));detail=subtitle
        #if compiler(>=6.2)''',
'''        counts=(max(0,done),max(0,total));detail=subtitle
        let fraction=counts.1>0 ? Double(min(counts.0,counts.1))/Double(counts.1) : 0
        MazenLiveActivityManager.shared.update(status:subtitle,progress:fraction,completed:counts.0,total:counts.1)
        #if compiler(>=6.2)''')
replace_once(Path('App/WorkExecutionLease.swift'),
'''        lastUpdate=Date()
        #if compiler(>=6.2)''',
'''        lastUpdate=Date()
        let fraction=counts.1>0 ? Double(min(counts.0,counts.1))/Double(counts.1) : 0
        MazenLiveActivityManager.shared.update(status:value,progress:fraction,completed:counts.0,total:counts.1)
        #if compiler(>=6.2)''')
replace_once(Path('App/WorkExecutionLease.swift'),
'''    func finish(success:Bool) {
        token=nil''',
'''    func finish(success:Bool) {
        let fraction=counts.1>0 ? Double(min(counts.0,counts.1))/Double(counts.1) : 0
        MazenLiveActivityManager.shared.finish(success:success,progress:fraction,completed:counts.0,total:counts.1)
        token=nil''')

# Enrich game cards with derived file size/date details; do not persist any metadata.
app=root/'App/GarlicTransferApp.swift'
text=app.read_text()
def app_rep(old,new,expected=1):
    global text
    if text.count(old)!=expected:
        raise SystemExit(f'Missing game-card anchor ({text.count(old)} != {expected}): {old[:100]!r}')
    text=text.replace(old,new)
app_rep('private func gameGroupLabel(_ title:String,id:String,count:Int)->some View {',
        'private func gameGroupLabel(_ title:String,id:String,count:Int,detail:String)->some View {')
app_rep('''                    .font(.caption).foregroundStyle(.secondary)
            }
        }.padding(.vertical,3)
    }
    private func localDate'''.replace('\n+','\n'),
'''                    .font(.caption).foregroundStyle(.secondary)
                Text(detail).font(.caption2).foregroundStyle(.secondary).lineLimit(1)
            }
        }.padding(.vertical,3)
    }
    private func localDate'''.replace('\n+','\n'))
app_rep('''    private func localDate(_ url:URL?)->Date? {
        guard let url else{return nil}
        return try? url.resourceValues(forKeys:[.contentModificationDateKey]).contentModificationDate
    }
'''.replace('\n+','\n'),
'''    private func localDate(_ url:URL?)->Date? {
        guard let url else{return nil}
        return try? url.resourceValues(forKeys:[.contentModificationDateKey]).contentModificationDate
    }
    private func gameGroupDetail(bytes:Double,latest:Date?)->String {
        let size=String(format:"%.1f",bytes/1_048_576)
        let date=latest?.formatted(date:.abbreviated,time:.shortened) ?? (mazenExtrasArabic ? "غير متاح" : "not available")
        return mazenExtrasArabic ? "\\(size) م.ب • آخر نشاط \\(date)" : "\\(size) MiB • activity \\(date)"
    }
    private func gameGroupDetail(_ entries:[DownloadedFile])->String {
        let bytes=entries.reduce(0.0){$0+Double($1.size)}
        let latest=entries.compactMap{localDate(model.downloadedURL($0))}.max()
        return gameGroupDetail(bytes:bytes,latest:latest)
    }
    private func gameGroupDetail(_ entries:[Item])->String {
        let urls=entries.compactMap{model.resultURL($0)}
        let bytes=urls.reduce(0.0){sum,url in sum+Double((try? url.resourceValues(forKeys:[.fileSizeKey]).fileSize) ?? 0)}
        let latest=urls.compactMap{localDate($0)}.max()
        return gameGroupDetail(bytes:bytes,latest:latest)
    }
'''.replace('\n+','\n'))
app_rep('gameGroupLabel(group.title,id:group.id,count:group.entries.count)',
        'gameGroupLabel(group.title,id:group.id,count:group.entries.count,detail:gameGroupDetail(group.entries))',expected=2)
app.write_text(text)

# Clarify that PiP is separate; ActivityKit starts automatically for real work.
replace_once(Path('App/MazenStudio.swift'),
'''systemImage:"moon.zzz.fill").font(.caption).foregroundStyle(.secondary)
            Button {enableBackground()}''',
'''systemImage:"moon.zzz.fill").font(.caption).foregroundStyle(.secondary)
            Text(l("تظهر حالة النقل تلقائيًا في Live Activity والجزيرة الديناميكية عند بدء نقل فعلي، إذا كان الجهاز وإعدادات iOS يدعمانها.","Live Activity and Dynamic Island progress appears automatically during a real transfer when supported by the device and iOS settings."))
                .font(.caption).foregroundStyle(.secondary)
            Button {enableBackground()}''')
replace_once(Path('App/MazenStudio.swift'),
'''l("تشغيل النافذة الصغيرة والجزيرة الديناميكية","Start floating window and Dynamic Island")''',
'''l("تشغيل النافذة العائمة (PiP)","Start floating window (PiP)")''')
print('Experimental MAZEN features and ActivityKit integration applied.')
