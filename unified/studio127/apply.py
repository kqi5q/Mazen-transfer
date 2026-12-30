from pathlib import Path
import sys,shutil,subprocess
root=Path(sys.argv[1]); here=Path(__file__).parent
shutil.copyfile(here/'MazenStudio.swift',root/'App/MazenStudio.swift')
shutil.copyfile(here/'StudioMotion.swift',root/'App/StudioMotion.swift')
shutil.copyfile(here/"StudioUITests.swift",root/"UITests/StudioUITests.swift")
p=root/'App/GarlicTransferApp.swift';s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1, (a[:100],s.count(a))
 s=s.replace(a,b,1)
rep('private enum MobileTab: String, Hashable { case home, saves, smart, activity, settings }','enum MobileTab: String, Hashable, CaseIterable { case home, saves, smart, activity, settings }')
rep('    @StateObject private var updates=UpdateMonitor()','    @StateObject private var updates=UpdateMonitor()\n    @StateObject private var studio=StudioAppearance()')
rep('case updates,garlicSaves,localWorker,accounts,appearance,network,language,background,files,experimental,about,upstreams,portable','case updates,garlicSaves,localWorker,accounts,appearance,network,language,background,files,experimental,about,upstreams,portable,studio')
rep('    private var accent:Color {\n        if usesEBT','    private var accent:Color {\n        if let mascot=studio.activeTheme {return mascot.tint(colorScheme)}\n        if usesEBT')
rep('    private var surface:Color {\n        if usesEBT','    private var surface:Color {\n        if let mascot=studio.activeTheme {return mascot.surface(colorScheme)}\n        if usesEBT')
rep('    private var background:Color {\n        if usesEBT','    private var background:Color {\n        if let mascot=studio.activeTheme {return mascot.background(colorScheme)}\n        if usesEBT')
rep('    private var usesCustomSurfaces:Bool {\n        if usesEBT','    private var usesCustomSurfaces:Bool {\n        if studio.activeTheme != nil {return true}\n        if usesEBT')
rep('private var usesEBT:Bool {model.activeSkin?.definition.usesNativeEBTLayout == true}','private var usesEBT:Bool {studio.activeTheme == nil && model.activeSkin?.definition.usesNativeEBTLayout == true}')
rep('NavigationStack { home }.tabItem','NavigationStack { studioTabContent(home) }.tabItem')
rep('NavigationStack { saves }.tabItem','NavigationStack { studioTabContent(saves) }.tabItem')
rep('NavigationStack { UnifiedLibraryView(model:model,onEncryptionQueued:{model.operation = .encrypt;tab = .saves}) }.tabItem','''NavigationStack {
                studioTabContent(UnifiedLibraryView(model:model,onEncryptionQueued:{model.operation = .encrypt;tab = .saves}))
                    .environment(\\.studioMascot,studio.activeTheme)
            }.tabItem''')
rep('NavigationStack { activity }.tabItem','NavigationStack { studioTabContent(activity) }.tabItem')
rep('settings.navigationDestination(for:SettingsPage.self){page in settingsDestination(page)}','''studioTabContent(settings)
                    .navigationDestination(for:SettingsPage.self){page in
                        studioTabContent(settingsDestination(page))
                    }''')
rep('    var body: some View {\n        TabView(selection:$tab) {','''    @ViewBuilder private func studioTabContent<V:View>(_ content:V)->some View {
        if studio.enabled { content.toolbar(.hidden,for:.tabBar) }
        else { content }
    }
    var body: some View {
        TabView(selection:$tab) {''')
rep('        .tint(accent)\n        .onChange(of:tab)','''        // A TabView caches the hidden toolbar preference on iOS 26. Rebuild
        // just its controller when changing modes; model and selection stay outside.
        .id(studio.enabled)
        .safeAreaInset(edge:.bottom,spacing:0) {
            if studio.enabled {
                StudioTabBar(tab:$tab,appearance:studio,arabic:mazenExtrasArabic,hasUpdate:updates.updateAvailable,fallbackTint:accent)
            }
        }
        .tint(accent)
        .onChange(of:tab)''')
rep('                if usesEBT {\n                    EBTBrand(logo:model.activeSkin?.mascot)','''                if let mascot=studio.activeTheme {
                    Button {openSettings(.studio)} label:{
                        HStack(spacing:16) {
                            VStack(alignment:.leading,spacing:6) {
                                Text("MAZEN ST").font(.system(.largeTitle,design:.rounded).weight(.bold)).foregroundStyle(.primary)
                                Text("STUDIO  /  "+mascot.name.uppercased()).font(.caption.weight(.semibold)).tracking(2).foregroundStyle(accent)
                                Text(mazenExtrasArabic ? "مساحتك الخاصة للتخزينات" : "Your personal save workspace").font(.caption).foregroundStyle(.secondary)
                            }
                            Spacer(minLength:0)
                            Image(mascot.preview).resizable().scaledToFit().frame(width:76,height:76)
                                .clipShape(RoundedRectangle(cornerRadius:18))
                                .accessibilityHidden(true)
                        }.padding(15).frame(maxWidth:.infinity,alignment:.leading)
                        .background(RoundedRectangle(cornerRadius:24).fill(surface))
                        .overlay(RoundedRectangle(cornerRadius:24).strokeBorder(accent.opacity(0.28),lineWidth:1))
                    }.buttonStyle(.plain).accessibilityIdentifier("studio-hero")
                } else if usesEBT {
                    EBTBrand(logo:model.activeSkin?.mascot)''')
rep('        .background { if usesEBT { EBTBackdrop().ignoresSafeArea() } else { background.ignoresSafeArea() } }','''        .background {
            if let mascot=studio.activeTheme { StudioBackdrop(mascot:mascot) }
            else if usesEBT { EBTBackdrop().ignoresSafeArea() } else { background.ignoresSafeArea() }
        }''')
rep('                NavigationLink(value:SettingsPage.appearance) {','''                NavigationLink(value:SettingsPage.studio) {
                    Label(mazenExtrasArabic ? "الشخصيات والثيمات" : "Companions & themes",systemImage:"sparkles")
                }.accessibilityIdentifier("studio-settings")
                NavigationLink(value:SettingsPage.appearance) {''')
rep('        case .upstreams: MazenOfficialUpdatesView','        case .studio: StudioSettingsView(appearance:studio,arabic:mazenExtrasArabic)\n        case .upstreams: MazenOfficialUpdatesView')
rep('ColorPicker("Custom Theme Color",selection:Binding(get:{accent},set:{model.setCustomAccent($0)}),supportsOpacity:false)','''ColorPicker("Custom Theme Color",selection:Binding(get:{studio.activeTheme == nil ? accent : model.effectiveAccent},set:{studio.followsTheme=false;model.setCustomAccent($0)}),supportsOpacity:false)''')
rep('            model.setTheme(theme)','            studio.followsTheme=false\n            model.setTheme(theme)')
rep('Button {model.selectSkin(skin.id)} label:{','Button {studio.followsTheme=false;model.selectSkin(skin.id)} label:{')
p.write_text(s)
# Native library styling plus editor outer UI. Web editor keeps its own accessible palette.
p=root/'App/UnifiedGarage.swift';s=p.read_text()
needle='@Environment(\\.locale) private var locale\n    private func l(_ ar:String,_ en:String)->String'
pos=s.index('@MainActor struct UnifiedLibraryView')
assert needle in s[pos:]
s=s[:pos]+s[pos:].replace(needle,'@Environment(\\.locale) private var locale\n    @Environment(\\.studioMascot) private var studioMascot\n    @Environment(\\.colorScheme) private var studioScheme\n    private func l(_ ar:String,_ en:String)->String',1)
# Scope native library rows and background to the studio palette; leave embedded 3D canvas intact.
fragment=s[pos:]
assert fragment.count("        ScrollViewReader { scroll in\n        List {")==1
fragment=fragment.replace("        ScrollViewReader { scroll in\n        List {","        ScrollViewReader { scroll in\n        List {\n            Group {",1)
anchor='            }\n        }\n        .disabled(library.busy)\n        }\n        .navigationTitle(l("تخزيناتي","My saves"))'
assert fragment.count(anchor)==1
fragment=fragment.replace(anchor,'            }\n            }.listRowBackground(studioMascot?.surface(studioScheme))\n        }\n        .scrollContentBackground(studioMascot == nil ? .automatic : .hidden)\n        .background { if let mascot=studioMascot { StudioBackdrop(mascot:mascot) } }\n        .disabled(library.busy)\n        }\n        .navigationTitle(l("تخزيناتي","My saves"))',1)
s=s[:pos]+fragment
p.write_text(s)
# Accessible new tab locator without weakening the existing import/restore assertions.
p=root/'UITests/UnifiedImportUITests.swift';s=p.read_text()
a='let smart=app.tabBars.buttons.matching(NSPredicate(format:"label CONTAINS[c] %@ OR label CONTAINS %@", "My saves","تخزيناتي")).firstMatch'
assert s.count(a)==1
s=s.replace(a,'let smart=app.buttons["studio-tab-smart"].exists ? app.buttons["studio-tab-smart"] : app.tabBars.buttons.matching(NSPredicate(format:"label CONTAINS[c] %@ OR label CONTAINS %@", "My saves","تخزيناتي")).firstMatch')
p.write_text(s)
p=root/'project.yml';s=p.read_text()
a='        ASSETCATALOG_COMPILER_APPICON_NAME: AppIcon'
assert s.count(a)==1
s=s.replace(a,a+'\n        ASSETCATALOG_COMPILER_ALTERNATE_APPICON_NAMES: "'+' '.join('StudioIcon'+str(n) for n in [1,4,7,8,9,10,11,12,13,14,15,16])+'"\n        ASSETCATALOG_COMPILER_INCLUDE_ALL_APPICON_ASSETS: YES')
p.write_text(s)
subprocess.run([sys.executable,str(here/'library128.py'),str(root)],check=True)
print('Studio 128 native integration applied.')
