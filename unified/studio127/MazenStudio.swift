import SwiftUI
import UIKit

/// The only saved values are local appearance preferences. Never changes save bytes or networking.
struct StudioMascot: Identifiable, Equatable {
    let id: Int
    let name: String
    let arabic: String
    let base: UInt32
    let accent: UInt32
    let lightAccent: UInt32
    var asset: String { "StudioMascot\(id)" }
    var icon: String { "StudioIcon\(id)" }
    var preview: String { "StudioPreview\(id)" }
    static let all: [Self] = [
        .init(id:1,name:"Shadow",arabic:"شادو",base:0x171020,accent:0xb49aef,lightAccent:0x6d34b1),
        .init(id:4,name:"Nova",arabic:"نوفا",base:0x0a182d,accent:0x85d1ff,lightAccent:0x176594),
        .init(id:7,name:"Dune",arabic:"ديون",base:0x24170e,accent:0xf1c48c,lightAccent:0x8d5019),
        .init(id:8,name:"Frost",arabic:"فروست",base:0x0b2127,accent:0x90e0dd,lightAccent:0x277877),
        .init(id:9,name:"Tide",arabic:"تايد",base:0x102721,accent:0x7ce0bd,lightAccent:0x247258),
        .init(id:10,name:"Sage",arabic:"سيج",base:0x17251b,accent:0xd6c27f,lightAccent:0x716124),
        .init(id:11,name:"Orbit",arabic:"أوربت",base:0x2b101d,accent:0xf5abc0,lightAccent:0xa03b5f),
        .init(id:12,name:"Ember",arabic:"إمبر",base:0x281a11,accent:0xffc585,lightAccent:0x935719),
        .init(id:13,name:"Mist",arabic:"ميست",base:0x2b253b,accent:0xd7c9ff,lightAccent:0x7462a4),
        .init(id:14,name:"Jade",arabic:"جيد",base:0x102b24,accent:0x99e3be,lightAccent:0x276c52),
        .init(id:15,name:"Noir",arabic:"نوار",base:0x18191c,accent:0xe5d9bf,lightAccent:0x76624a),
        .init(id:16,name:"Coral",arabic:"كورال",base:0x29152f,accent:0xffaf9f,lightAccent:0xab454a)
    ]
    static func resolve(_ id:Int) -> Self { all.first(where:{$0.id == id}) ?? all[0] }
    static func color(_ hex:UInt32) -> Color {
        Color(red:Double((hex>>16)&255)/255,green:Double((hex>>8)&255)/255,blue:Double(hex&255)/255)
    }
    func tint(_ scheme:ColorScheme) -> Color { Self.color(scheme == .dark ? accent : lightAccent) }
    func background(_ scheme:ColorScheme) -> Color { scheme == .dark ? Self.color(base) : Color(uiColor:.systemGroupedBackground) }
    func surface(_ scheme:ColorScheme) -> Color {
        scheme == .dark ? Self.color(base).mixSafe(with:.white,amount:0.085) : Color(uiColor:.secondarySystemGroupedBackground)
    }
}
private extension Color {
    func mixSafe(with other:Color,amount:Double) -> Color {
        var r:CGFloat=0,g:CGFloat=0,b:CGFloat=0,a:CGFloat=0
        var r2:CGFloat=0,g2:CGFloat=0,b2:CGFloat=0,a2:CGFloat=0
        guard UIColor(self).getRed(&r,green:&g,blue:&b,alpha:&a),
              UIColor(other).getRed(&r2,green:&g2,blue:&b2,alpha:&a2) else{return self}
        let f=CGFloat(amount)
        return Color(red:Double(r*(1-f)+r2*f),green:Double(g*(1-f)+g2*f),blue:Double(b*(1-f)+b2*f))
    }
}

@MainActor final class StudioAppearance: ObservableObject {
    @Published private(set) var id = UserDefaults.standard.object(forKey:"mazen.studio.id") as? Int ?? 1
    @Published var enabled = UserDefaults.standard.object(forKey:"mazen.studio.enabled") as? Bool ?? true {didSet{UserDefaults.standard.set(enabled,forKey:"mazen.studio.enabled")}}
    @Published var followsTheme = UserDefaults.standard.object(forKey:"mazen.studio.theme") as? Bool ?? true {didSet{UserDefaults.standard.set(followsTheme,forKey:"mazen.studio.theme")}}
    @Published var followsIcon = UserDefaults.standard.object(forKey:"mazen.studio.icon") as? Bool ?? true {didSet{UserDefaults.standard.set(followsIcon,forKey:"mazen.studio.icon")}}
    @Published var iconStatus:String?
    @Published private(set) var changingIcon=false
    var mascot:StudioMascot { StudioMascot.resolve(id) }
    var activeTheme:StudioMascot? { enabled && followsTheme ? mascot : nil }
    func choose(_ value:StudioMascot) {
        id=value.id
        UserDefaults.standard.set(id,forKey:"mazen.studio.id")
        enabled=true
        // Only ask iOS for icon changes from explicit user selections, not on launch.
        if followsIcon { changeIcon(value.icon) }
    }
    func changeIcon(_ name:String?) {
        guard !changingIcon else{return}
        let app=UIApplication.shared
        guard app.supportsAlternateIcons else{
            iconStatus="unsupported";return
        }
        guard app.alternateIconName != name else {iconStatus="unchanged";return}
        changingIcon=true
        app.setAlternateIconName(name) { [weak self] error in
            Task { @MainActor in
                self?.changingIcon=false
                self?.iconStatus = error == nil ? "changed" : "failed"
            }
        }
    }
}

struct StudioBackdrop: View {
    let mascot:StudioMascot
    @Environment(\.colorScheme) private var scheme
    var body:some View {
        ZStack {
            mascot.background(scheme)
            RadialGradient(colors:[mascot.tint(scheme).opacity(scheme == .dark ? 0.16 : 0.07),.clear],
                           center:.topTrailing,startRadius:0,endRadius:390)
        }.ignoresSafeArea()
    }
}

/// The real TabView remains responsible for the five independent navigation stacks.
/// This custom bar only changes selection. It reserves its own height so content stays tappable.
@MainActor struct StudioTabBar:View {
    @Binding var tab:MobileTab
    @ObservedObject var appearance:StudioAppearance
    let arabic:Bool
    let hasUpdate:Bool
    let fallbackTint:Color
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var phase
    @Namespace private var flight
    @State private var peek=false
    private func title(_ key:MobileTab)->String {
        switch key {
        case .home:return arabic ? "الرئيسية" : "Home"
        case .saves:return arabic ? "النقل" : "Saves"
        case .smart:return arabic ? "تخزيناتي" : "My saves"
        case .activity:return arabic ? "النشاط" : "Activity"
        case .settings:return arabic ? "الإعدادات" : "Settings"
        }
    }
    private func symbol(_ key:MobileTab)->String {
        switch key {
        case .home:return "house"
        case .saves:return "folder"
        case .smart:return "gamecontroller"
        case .activity:return "list.bullet.rectangle"
        case .settings:return "gearshape"
        }
    }
    var body:some View {
        let mascot=appearance.mascot
        let tint=appearance.activeTheme?.tint(scheme) ?? fallbackTint
        HStack(spacing:0) {
            ForEach(MobileTab.allCases,id:\.self) { key in
                Button {
                    if reduceMotion {tab=key}
                    else {withAnimation(.spring(response:0.38,dampingFraction:0.82)){tab=key}}
                } label:{
                    VStack(spacing:2) {
                        ZStack(alignment:.bottom) {
                            // Reserved area keeps the companion above the icon rather than over its label.
                            Color.clear.frame(height:61)
                            if tab == key {
                                Image(mascot.asset)
                                    .resizable().scaledToFit().frame(width:42,height:37)
                                    .matchedGeometryEffect(id:"companion",in:flight)
                                    .offset(y:peek && !reduceMotion && phase == .active ? -30 : -25)
                                    .accessibilityHidden(true).allowsHitTesting(false)
                            }
                            Image(systemName:symbol(key)).font(.system(size:19,weight:tab == key ? .semibold : .regular))
                                .foregroundStyle(tab == key ? tint : Color.secondary)
                                .frame(width:48,height:32)
                                .background {
                                    if tab == key {
                                        RoundedRectangle(cornerRadius:11).fill(tint.opacity(scheme == .dark ? 0.19 : 0.10))
                                            .overlay(RoundedRectangle(cornerRadius:11).strokeBorder(tint.opacity(0.4),lineWidth:1))
                                    }
                                }
                            if key == .settings && hasUpdate {
                                Circle().fill(.red).frame(width:7,height:7).offset(x:18,y:-25)
                            }
                        }
                        Text(title(key)).font(.caption2.weight(tab == key ? .semibold : .regular))
                            .foregroundStyle(tab == key ? tint : Color.secondary)
                            .lineLimit(1).minimumScaleFactor(0.65)
                    }.frame(maxWidth:.infinity).padding(.bottom,4).contentShape(Rectangle())
                }.buttonStyle(.plain)
                    .accessibilityLabel(title(key))
                    .accessibilityIdentifier("studio-tab-"+key.rawValue)
                    .accessibilityAddTraits(tab==key ? .isSelected : [])
            }
        }.padding(.horizontal,4)
            .background {
                Rectangle().fill(.ultraThinMaterial)
                    .overlay(alignment:.top){Rectangle().fill(tint.opacity(0.22)).frame(height:1)}
                    .ignoresSafeArea(edges:.bottom)
            }
            .accessibilityElement(children:.contain)
            .task(id:"\(phase == .active)-\(tab.rawValue)-\(reduceMotion)") {
                peek=false
                guard phase == .active,!reduceMotion else{return}
                while !Task.isCancelled {
                    try? await Task.sleep(for:.seconds(12))
                    if Task.isCancelled {return}
                    withAnimation(.easeInOut(duration:0.32)){peek=true}
                    try? await Task.sleep(for:.milliseconds(650))
                    if Task.isCancelled {return}
                    withAnimation(.easeInOut(duration:0.32)){peek=false}
                }
            }
    }
}

@MainActor struct StudioSettingsView:View {
    @ObservedObject var appearance:StudioAppearance
    let arabic:Bool
    @Environment(\.colorScheme) private var scheme
    private func l(_ ar:String,_ en:String)->String {arabic ? ar : en}
    private var status:String {
        switch appearance.iconStatus {
        case "unsupported":return l("تغيير أيقونة الشاشة الرئيسية غير متاح في بيئة التثبيت الحالية. الثيم والشخصية يعملان داخل التطبيق.","Home screen icon changes are unavailable in this installation. The in-app theme and mascot still work.")
        case "failed":return l("تعذّر تبديل الأيقونة من النظام. يمكنك المحاولة مجددًا؛ لم تتغير التخزينات.","iOS could not change the icon. You may retry; your saves were not changed.")
        case "changed":return l("أكد iOS تغيير الأيقونة.","iOS confirmed the icon change.")
        case "unchanged":return l("الأيقونة المحددة مفعّلة بالفعل.","This home screen icon is already selected.")
        default:return l("تبديل أيقونة الشاشة الرئيسية يعتمد على دعم iOS وطريقة التثبيت.","Home screen icon switching depends on iOS and the installation method.")
        }
    }
    var body:some View {
        ScrollView {
            VStack(alignment:.leading,spacing:18) {
                HStack(spacing:16) {
                    Image(appearance.mascot.preview).resizable().scaledToFit().frame(width:82,height:82).clipShape(RoundedRectangle(cornerRadius:19))
                    VStack(alignment:.leading,spacing:4) {
                        Text("MAZEN Studio").font(.title2.bold())
                        Text(l("هوية شخصية • 12 تصميمًا","Personal identity • 12 designs")).font(.subheadline).foregroundStyle(.secondary)
                    }
                }
                Toggle(l("الشخصية المتحركة","Animated companion"),isOn:$appearance.enabled).accessibilityIdentifier("studio-enable")
                Toggle(l("غيّر الثيم مع الشخصية","Match theme to companion"),isOn:$appearance.followsTheme).accessibilityIdentifier("studio-theme")
                Toggle(l("غيّر أيقونة التطبيق عند الاختيار","Match app icon on selection"),isOn:$appearance.followsIcon).accessibilityIdentifier("studio-icon")
                Text(status).font(.caption).foregroundStyle(.secondary).accessibilityIdentifier("studio-icon-status")
                HStack {
                    Button(l("تطبيق الأيقونة","Apply icon")){appearance.changeIcon(appearance.mascot.icon)}
                    Spacer()
                    Button(l("الأيقونة الأصلية","Original icon")){appearance.changeIcon(nil)}
                }.buttonStyle(.bordered).disabled(appearance.changingIcon)
                LazyVGrid(columns:[GridItem(.adaptive(minimum:100),spacing:11)],spacing:11) {
                    ForEach(StudioMascot.all) { mascot in
                        Button {
                            appearance.choose(mascot)
                        } label:{
                            VStack(spacing:8) {
                                Image(mascot.preview).resizable().scaledToFit().frame(width:78,height:78).clipShape(RoundedRectangle(cornerRadius:17))
                                Text(arabic ? mascot.arabic:mascot.name).font(.caption.weight(.semibold)).foregroundStyle(.primary).lineLimit(1)
                                HStack(spacing:5) {
                                    Circle().fill(mascot.tint(scheme)).frame(width:10,height:10)
                                    Text("#\(mascot.id)").font(.caption2).foregroundStyle(.secondary)
                                    if appearance.id==mascot.id { Image(systemName:"checkmark.circle.fill").foregroundStyle(mascot.tint(scheme)) }
                                }
                            }.padding(9).frame(maxWidth:.infinity)
                                .background(RoundedRectangle(cornerRadius:18).fill(mascot.surface(scheme)))
                                .overlay(RoundedRectangle(cornerRadius:18).strokeBorder(mascot.tint(scheme).opacity(appearance.id==mascot.id ? 1:0.18),lineWidth:appearance.id==mascot.id ? 2:1))
                        }.buttonStyle(.plain)
                            .accessibilityLabel("\(mascot.name) #\(mascot.id)")
                            .accessibilityAddTraits(appearance.id==mascot.id ? .isSelected:[])
                            .accessibilityIdentifier("studio-mascot-\(mascot.id)")
                            .disabled(appearance.changingIcon)
                    }
                }
                Text(l("يمكن إيقاف الشخصية واسترجاع الواجهة السابقة في أي وقت. لن تتغير التخزينات أو إعدادات الاقتران.","Turn off the companion to restore the previous interface. Saves and pairing are unchanged.")).font(.caption).foregroundStyle(.secondary)
            }.padding(16)
        }.background{if let mascot=appearance.activeTheme {StudioBackdrop(mascot:mascot)}}
            .navigationTitle(l("الشخصيات والثيمات","Companions & themes"))
    }
}

private struct StudioMascotKey:EnvironmentKey {
    static let defaultValue:StudioMascot? = nil
}
extension EnvironmentValues {
    var studioMascot:StudioMascot? {
        get {self[StudioMascotKey.self]}
        set {self[StudioMascotKey.self]=newValue}
    }
}
