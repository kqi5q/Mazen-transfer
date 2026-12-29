import Foundation

@main
struct ExtrasTests {
    static func main() throws {
        let original=MazenPortableSettings(format:MazenPortableSettings.formatID,language:"ar",appearance:"Dark",theme:"Chill Onion",accent:0x34ff76,gameCovers:false)
        let roundTrip=try MazenPortableSettings.decode(original.encoded())
        precondition(roundTrip==original)
        let invalid = [
            #"{"format":"mazen-ui-settings-v1","language":"ar","appearance":"Dark","theme":"Chill Onion","gameCovers":true,"session":"secret"}"#,
            #"{"format":"mazen-ui-settings-v1","language":"not-real","appearance":"Dark","theme":"Chill Onion","gameCovers":true}"#,
            #"{"format":"mazen-ui-settings-v1","language":"ar","appearance":"Dark","theme":"Chill Onion","gameCovers":true,"accent":16777216}"#,
            #"{"format":"mazen-ui-settings-v1","language":"ar","appearance":"Dark","theme":"Chill Onion","gameCovers":"true"}"#
        ]
        for fixture in invalid {
            precondition((try? MazenPortableSettings.decode(Data(fixture.utf8))) == nil)
        }
        precondition((try? MazenPortableSettings.decode(Data(repeating:32,count:16_385)))==nil)
        let official=MazenOfficialUpstream.all[0]
        func json(_ url:String,_ tag:String="v1.70.1",_ pre:Bool=false)->Data {
            Data(#"{"tag_name":"\#(tag)","html_url":"\#(url)","published_at":"2026-12-29T00:00:00Z","prerelease":\#(pre),"draft":false}"#.utf8)
        }
        let good="https://github.com/NotHGM/save-garage/releases/tag/v1.70.1"
        precondition((try? official.validatedRelease(json(good))) != nil)
        precondition((try? official.validatedRelease(json(good,"v1.70.1",true))) == nil)
        for bad in [good.replacingOccurrences(of:"https://",with:"http://"),good.replacingOccurrences(of:"github.com/",with:"github.com.evil.com/"), good+"?id=secret",good.replacingOccurrences(of:"NotHGM",with:"Other"),"https://github.com@evil.com/NotHGM/save-garage/releases/tag/v1.70.1"] {
            precondition((try? official.validatedRelease(json(bad))) == nil)
        }
        precondition(official.newer("1.71.0")==true && official.newer("1.69.9")==false && official.newer("1.70.0")==false)
        for query in ["تظليل","شعر","tint","hair","سيارات"] {
            let matches=MazenSearchDestination.all.filter{$0.matches(query)}
            precondition(matches.contains(where:{$0.id=="smart"}))
        }
        precondition(MazenSearchDestination.all.filter{$0.matches("does-not-exist")}.isEmpty)
        precondition(Set(MazenSearchDestination.all.map(\.id)).count==MazenSearchDestination.all.count)
        print("MAZEN extras: settings roundtrip, schema, oversized input, release link identity, stable tag and version checks passed.")
    }
}
