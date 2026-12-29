import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

enum MazenExtrasError: Error { case invalidFormat, invalidRelease, tooLarge }

struct MazenPortableSettings: Codable, Equatable {
    static let formatID = "mazen-ui-settings-v1"
    static let maxBytes = 16_384
    let format: String
    let language: String
    let appearance: String
    let theme: String
    let accent: Int?
    let gameCovers: Bool
    static let languages = ["auto","ar","en","es","fr","pt-BR","zh-Hans"]
    static let appearances = ["Default","Light","Dark"]
    static let themes = ["Garlic Classic","Spicy Garlic","Chill Onion","Evil Onion","Green Onion","Onion","Neon Green"]
    func validated() throws -> Self {
        guard format == Self.formatID,Self.languages.contains(language),Self.appearances.contains(appearance),Self.themes.contains(theme),accent.map({ (0...0xffffff).contains($0) }) ?? true else { throw MazenExtrasError.invalidFormat }
        return self
    }
    static func decode(_ data: Data) throws -> Self {
        guard data.count <= maxBytes else { throw MazenExtrasError.tooLarge }
        guard let object = try JSONSerialization.jsonObject(with:data) as? [String:Any],
              Set(object.keys).isSubset(of:["format","language","appearance","theme","accent","gameCovers"]) else { throw MazenExtrasError.invalidFormat }
        return try JSONDecoder().decode(Self.self,from:data).validated()
    }
    func encoded() throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted,.sortedKeys]
        return try encoder.encode(validated())
    }
}

struct MazenOfficialUpstream: Identifiable, Equatable {
    let name: String
    let owner: String
    let repo: String
    let installed: String
    var id: String { owner+"/"+repo }
    static let all = [
        Self(name:"Save Garage",owner:"NotHGM",repo:"save-garage",installed:"1.70.0"),
        Self(name:"GarlicTransfer",owner:"earthonion",repo:"GarlicTransfer",installed:"0.4.33")
    ]
    var apiURL: URL { URL(string:"https://api.github.com/repos/\(id)/releases/latest")! }
    var releasesURL: URL { URL(string:"https://github.com/\(id)/releases")! }
    struct Release: Decodable {
        let tag_name: String
        let html_url: String
        let published_at: String?
        let prerelease: Bool
        let draft: Bool
    }
    static func tagValid(_ tag:String) -> Bool {
        tag.utf8.count <= 40 && tag.range(of:"^v?[0-9]{1,4}\\.[0-9]{1,4}\\.[0-9]{1,4}([.+-][A-Za-z0-9.-]{1,20})?$",options:.regularExpression) != nil
    }
    func validatedRelease(_ data: Data) throws -> Release {
        guard data.count <= 2_000_000 else { throw MazenExtrasError.tooLarge }
        let r = try JSONDecoder().decode(Release.self,from:data)
        guard !r.draft,!r.prerelease,Self.tagValid(r.tag_name),
              let link = URL(string:r.html_url),link == releaseURL(r.tag_name),link.scheme == "https",link.host == "github.com",link.user == nil,link.password == nil else { throw MazenExtrasError.invalidRelease }
        return r
    }
    func releaseURL(_ tag:String) -> URL? {
        guard Self.tagValid(tag) else {return nil}
        return releasesURL.appendingPathComponent("tag").appendingPathComponent(tag)
    }
    func newer(_ tag:String) -> Bool? {
        func components(_ s:String) -> [Int]? {
            let t = s.hasPrefix("v") ? String(s.dropFirst()) : s
            guard t.range(of:"^[0-9]+\\.[0-9]+\\.[0-9]+$",options:.regularExpression) != nil else {return nil}
            let n = t.split(separator:".").compactMap{Int($0)}
            return n.count == 3 ? n : nil
        }
        guard let current=components(installed),let remote=components(tag) else {return nil}
        return current.lexicographicallyPrecedes(remote)
    }
}

final class MazenNoRedirect: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
    func urlSession(_ session:URLSession,task:URLSessionTask,willPerformHTTPRedirection response:HTTPURLResponse,newRequest request:URLRequest,completionHandler:@escaping (URLRequest?)->Void) {completionHandler(nil)}
}

struct MazenSearchDestination:Identifiable {
    let id:String
    let en:String
    let ar:String
    let symbol:String
    let keywords:String
    static let all:[Self] = [
        .init(id:"home",en:"Home · PS5 connection",ar:"الرئيسية · الاتصال بالبلايستيشن",symbol:"house",keywords:"pair pairing ps5 connect اقتران سوني"),
        .init(id:"saves",en:"Saves · transfer and encryption",ar:"التخزينات · النقل والتشفير",symbol:"folder",keywords:"decrypt upload download encrypt فك تشفير رفع تنزيل"),
        .init(id:"smart",en:"My saves · open Save Garage",ar:"تخزيناتي · فتح محرر Save Garage",symbol:"gamecontroller",keywords:"zip sarc save garage outfits clothing cars vehicles tint window glass haircut hair hairstyle face skin money weapons stats wardrobe map build import clothes creator download ملابس سيارة سيارات تظليل تضليل زجاج لون شعر حلاقة كاميرا وجه بشرة شخصيات أسلحة فلوس أموال خرائط بناء تعديل حفظ استيراد"),
        .init(id:"activity",en:"Activity · queue and logs",ar:"النشاط · الطابور والسجلات",symbol:"list.bullet.rectangle",keywords:"queue log progress سجل تقدم"),
        .init(id:"appearance",en:"Appearance",ar:"المظهر",symbol:"paintbrush",keywords:"dark light theme لون ثيم"),
        .init(id:"language",en:"Language",ar:"اللغة",symbol:"globe",keywords:"english arabic عربي"),
        .init(id:"background",en:"Background work",ar:"العمل في الخلفية",symbol:"clock.arrow.circlepath",keywords:"background نقل"),
        .init(id:"files",en:"Files and storage",ar:"الملفات والمساحة",symbol:"folder",keywords:"storage مساحة"),
        .init(id:"network",en:"Networking",ar:"الشبكات",symbol:"network",keywords:"wifi internet diagnostics شبكة اتصال"),
        .init(id:"experimental",en:"Experimental features",ar:"الميزات التجريبية",symbol:"flask",keywords:"beta تجريبي"),
        .init(id:"upstreams",en:"Upstream update center",ar:"مركز تحديثات المصادر",symbol:"arrow.triangle.2.circlepath",keywords:"version update garlictransfer savegarage إصدار تحديث"),
        .init(id:"portable",en:"Portable settings",ar:"نقل إعدادات الواجهة",symbol:"square.and.arrow.up.on.square",keywords:"export import preferences تصدير استيراد إعدادات")
    ]
    func matches(_ query:String)->Bool {
        let corpus=(en+" "+ar+" "+keywords).folding(options:[.caseInsensitive,.diacriticInsensitive],locale:nil)
        let terms=query.folding(options:[.caseInsensitive,.diacriticInsensitive],locale:nil).split(whereSeparator:{$0.isWhitespace})
        return terms.allSatisfy{corpus.contains($0)}
    }
}
