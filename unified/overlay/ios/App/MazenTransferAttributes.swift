import ActivityKit
import Foundation

/// Minimal, privacy-preserving state shared by MAZEN-ST and its Live Activity extension.
/// Never include save names, account identifiers, pairing data, or file contents here.
struct MazenTransferAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        let status: String
        let progress: Double
        let completed: Int
        let total: Int
    }

    let startedAt: Date
    let operation: String
}
