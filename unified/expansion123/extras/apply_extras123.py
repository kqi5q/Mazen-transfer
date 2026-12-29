#!/usr/bin/env python3
"""Add the Build123 UI-only extras after the preceding native overlays."""
from pathlib import Path
import shutil, sys
root=Path(sys.argv[1])
app=root/'App'
if not app.is_dir(): raise SystemExit('Expected prepared ios root containing App')
source=app/'GarlicTransferApp.swift'
s=source.read_text()
def replace(a,b):
    global s
    if s.count(a)!=1: raise SystemExit('Missing or duplicated extras123 anchor '+repr(a[:100]))
    s=s.replace(a,b,1)
replace('private enum SettingsPage:Hashable {case updates,garlicSaves,localWorker,accounts,appearance,network,language,background,files,experimental,about}', 'private enum SettingsPage:Hashable {case updates,garlicSaves,localWorker,accounts,appearance,network,language,background,files,experimental,about,upstreams,portable}\n    @State private var showMazenGlobalSearch=false\n    private var mazenExtrasArabic:Bool {model.uiLocale.language.languageCode?.identifier == "ar"}')
replace('        .sheet(item:$accountEditor) { draft in AccountEditorView(draft:draft,model:model) }', '''        .sheet(isPresented:$showMazenGlobalSearch) {
            MazenGlobalSearchView(arabic:mazenExtrasArabic,onSelect:openMazenSearch)
        }
        .sheet(item:$accountEditor) { draft in AccountEditorView(draft:draft,model:model) }''')
replace('    private func openSettings(_ page:SettingsPage)', '''    private func openMazenSearch(_ id:String) {
        if let target=MobileTab(rawValue:id) {tab=target;return}
        switch id {
        case "appearance":openSettings(.appearance)
        case "language":openSettings(.language)
        case "background":openSettings(.background)
        case "files":openSettings(.files)
        case "network":openSettings(.network)
        case "experimental":openSettings(.experimental)
        case "upstreams":openSettings(.upstreams)
        case "portable":openSettings(.portable)
        default:break
        }
    }
    private func openSettings(_ page:SettingsPage)''')
replace('                panel {\n                    if usesEBT { EBTRadar', '''                Button {showMazenGlobalSearch=true} label:{
                    Label(mazenExtrasArabic ? "بحث في أقسام التطبيق" : "Search app sections",systemImage:"magnifyingglass").frame(maxWidth:.infinity)
                }.buttonStyle(.bordered)
                panel {
                    if usesEBT { EBTRadar''')
replace('                NavigationLink(value:SettingsPage.about)', '''                Button {showMazenGlobalSearch=true} label:{
                    Label(mazenExtrasArabic ? "بحث في أقسام التطبيق" : "Search app sections",systemImage:"magnifyingglass")
                }
                NavigationLink(value:SettingsPage.upstreams) {
                    Label(mazenExtrasArabic ? "مركز تحديثات المصادر" : "Upstream update center",systemImage:"arrow.triangle.2.circlepath")
                }
                NavigationLink(value:SettingsPage.portable) {
                    Label(mazenExtrasArabic ? "نقل إعدادات الواجهة" : "Portable settings",systemImage:"square.and.arrow.up.on.square")
                }
                NavigationLink(value:SettingsPage.about)''')
replace('        case .updates: AppUpdatesView(monitor:updates)', '''        case .upstreams: MazenOfficialUpdatesView(arabic:mazenExtrasArabic)
        case .portable: MazenPortableSettingsView(model:model,arabic:mazenExtrasArabic)
        case .updates: AppUpdatesView(monitor:updates)''')
source.write_text(s)
for name in ('MazenExtrasCore.swift','MazenExtras.swift'):
    shutil.copyfile(Path(__file__).with_name(name),app/name)
