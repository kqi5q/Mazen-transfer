import UIKit
import UserNotifications

@MainActor enum MazenTransferNotices {
    static let key="mazen.transfer.notifications"
    static func request() async -> Bool {
        (try? await UNUserNotificationCenter.current().requestAuthorization(options:[.alert,.sound])) ?? false
    }
    static func post(_ body:String,arabic:Bool) {
        guard UserDefaults.standard.bool(forKey:key),UIApplication.shared.applicationState != .active else{return}
        let content=UNMutableNotificationContent()
        content.title="MAZEN-ST";content.body=body;content.sound = .default
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier:UUID().uuidString,content:content,trigger:nil)){_ in}
    }
}
