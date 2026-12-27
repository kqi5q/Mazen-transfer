import Foundation

/// Status of an independent, read-only check. A warning does not bypass any
/// existing transfer or encryption validation; blocked/notChecked cannot be
/// presented as a successful check.
public enum SmartSaveDoctorStatus: String, Codable, Hashable, Sendable {
    case passed, warning, blocked, notChecked

    public var label: String {
        switch self {
        case .passed: return "سليم"
        case .warning: return "تنبيه"
        case .blocked: return "مانع"
        case .notChecked: return "لم يُفحص"
        }
    }
}

public struct SmartSaveDoctorCheck: Codable, Hashable, Identifiable, Sendable {
    public let id: String
    public let title: String
    public let status: SmartSaveDoctorStatus
    public let detail: String
    public let action: String?
    public init(id: String, title: String, status: SmartSaveDoctorStatus,
                detail: String, action: String? = nil) {
        self.id = id; self.title = title; self.status = status
        self.detail = detail; self.action = action
    }
}

/// Describes the committed local revision at the instant of the check.
/// No account IDs, credentials, absolute filesystem paths, or save contents.
public struct SmartSaveDoctorReport: Hashable, Sendable {
    public let archiveID: UUID
    public let revision: Int?
    public let fileCount: Int
    public let supportedSARCCount: Int
    public let saveRootCount: Int
    public let ownerCount: Int
    public let canEdit: Bool
    public let canExport: Bool
    /// Local preparation is possible through the existing native handoff.
    /// This does NOT mean the account, remote service, or PS5 was authorized
    /// or that the transfer has started, succeeded, or been tested in game.
    public let canQueueEncryption: Bool
    public let checks: [SmartSaveDoctorCheck]
    public var scope: String {
        "الفحص محلي للنسخة المحفوظة فقط. لم يُختبر حساب GarlicSaves أو الاقتران أو التشفير الفعلي أو تشغيل اللعبة على PS5. لا يُرسل ملف ولا يُعدّل أي شيء."
    }
}
