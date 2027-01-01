import ActivityKit
import Foundation

@MainActor final class MazenLiveActivityManager {
    static let shared = MazenLiveActivityManager()

    private var active: Activity<MazenTransferAttributes>?
    private(set) var lastError: String?

    @discardableResult
    func start(status: String, progress: Double, completed: Int = 0, total: Int = 0) -> Activity<MazenTransferAttributes>? {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            lastError = "Live Activities are disabled in iOS Settings."
            return nil
        }
        if let previous = active {
            Task { await previous.end(nil, dismissalPolicy: .immediate) }
        }
        let attributes = MazenTransferAttributes(startedAt: Date(), operation: "PS5 save transfer")
        let state = makeState(status: status, progress: progress, completed: completed, total: total)
        do {
            let activity = try Activity.request(
                attributes: attributes,
                content: ActivityContent(state: state, staleDate: Date().addingTimeInterval(60 * 60)),
                pushType: nil
            )
            active = activity
            lastError = nil
            return activity
        } catch {
            lastError = error.localizedDescription
            return nil
        }
    }

    func update(status: String, progress: Double, completed: Int, total: Int) {
        guard let activity = active ?? Activity<MazenTransferAttributes>.activities.first else { return }
        let content = ActivityContent(
            state: makeState(status: status, progress: progress, completed: completed, total: total),
            staleDate: Date().addingTimeInterval(60 * 60)
        )
        Task { await activity.update(content) }
    }

    func finish(success: Bool, progress: Double, completed: Int, total: Int) {
        guard let activity = active ?? Activity<MazenTransferAttributes>.activities.first else { return }
        let finalStatus = success ? localized("Completed", arabic: "اكتمل النقل") : localized("Stopped — open MAZEN-ST", arabic: "توقف النقل — افتح MAZEN-ST")
        let content = ActivityContent(
            state: makeState(status: finalStatus, progress: success ? 1 : progress, completed: completed, total: total),
            staleDate: Date().addingTimeInterval(60 * 60)
        )
        active = nil
        Task { await activity.end(content, dismissalPolicy: .after(Date().addingTimeInterval(success ? 20 : 90))) }
    }

    /// Simulator smoke path: exercises ActivityKit request, update, query, and end.
    func runSimulatorSmoke() async -> String {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            return "SKIP: Live Activities are disabled by the current iOS runtime."
        }
        guard let activity = start(status: "Starting Live Activity", progress: 0.1, completed: 1, total: 10) else {
            return "FAIL: ActivityKit request failed: \(lastError ?? "unknown error")"
        }
        let updated = ActivityContent(
            state: makeState(status: "Live Activity updated", progress: 0.7, completed: 7, total: 10),
            staleDate: Date().addingTimeInterval(60)
        )
        await activity.update(updated)
        let isRunning = Activity<MazenTransferAttributes>.activities.contains { $0.id == activity.id }
        let ended = ActivityContent(
            state: makeState(status: "Live Activity ended", progress: 1, completed: 10, total: 10),
            staleDate: Date()
        )
        await activity.end(ended, dismissalPolicy: .immediate)
        active = nil
        return isRunning ? "PASS: ActivityKit request/update/end" : "FAIL: ActivityKit activity was not queryable after request."
    }

    private func makeState(status: String, progress: Double, completed: Int, total: Int) -> MazenTransferAttributes.ContentState {
        MazenTransferAttributes.ContentState(
            status: localizedStatus(status),
            progress: min(1, max(0, progress.isFinite ? progress : 0)),
            completed: max(0, completed),
            total: max(0, total)
        )
    }

    private func localizedStatus(_ value: String) -> String {
        let lower = value.lowercased()
        if lower.contains("complete") || lower.contains("finished") {
            return localized("Transfer completed", arabic: "اكتمل النقل")
        }
        if lower.contains("pause") || lower.contains("stop") || lower.contains("fail") || lower.contains("error") || lower.contains("expir") {
            return localized("Transfer paused — open MAZEN-ST", arabic: "توقف النقل — افتح MAZEN-ST")
        }
        if lower.contains("upload") || lower.contains("encrypt") {
            return localized("Uploading save", arabic: "جارٍ رفع التخزينة")
        }
        if lower.contains("download") || lower.contains("receiv") {
            return localized("Downloading save", arabic: "جارٍ تنزيل التخزينة")
        }
        if lower.contains("queue") || lower.contains("process") {
            return localized("Processing saves", arabic: "جارٍ معالجة التخزينات")
        }
        return localized("Transfer in progress", arabic: "جارٍ نقل التخزينة")
    }

    private func localized(_ english: String, arabic: String) -> String {
        Locale.preferredLanguages.first?.lowercased().hasPrefix("ar") == true ? arabic : english
    }
}
