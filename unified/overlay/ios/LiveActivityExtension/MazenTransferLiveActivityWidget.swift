import ActivityKit
import SwiftUI
import WidgetKit

struct MazenTransferLiveActivityWidget: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: MazenTransferAttributes.self) { context in
            VStack(alignment: .leading, spacing: 9) {
                HStack(spacing: 8) {
                    Image(systemName: "arrow.triangle.2.circlepath")
                        .foregroundStyle(.cyan)
                    Text("MAZEN-ST").font(.headline)
                    Spacer(minLength: 8)
                    Text(context.state.progress, format: .percent.precision(.fractionLength(0)))
                        .font(.subheadline.monospacedDigit().weight(.semibold))
                }
                Text(context.state.status)
                    .font(.subheadline)
                    .lineLimit(2)
                ProgressView(value: context.state.progress)
                    .tint(.cyan)
                if context.state.total > 0 {
                    Text("\(context.state.completed) / \(context.state.total)")
                        .font(.caption2.monospacedDigit())
                        .foregroundStyle(.secondary)
                }
            }
            .padding(14)
            .activityBackgroundTint(Color(red: 0.04, green: 0.07, blue: 0.13))
            .activitySystemActionForegroundColor(.white)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    Image(systemName: "arrow.triangle.2.circlepath")
                        .foregroundStyle(.cyan)
                }
                DynamicIslandExpandedRegion(.trailing) {
                    Text(context.state.progress, format: .percent.precision(.fractionLength(0)))
                        .font(.subheadline.monospacedDigit().weight(.bold))
                }
                DynamicIslandExpandedRegion(.center) {
                    Text("MAZEN-ST").font(.headline).lineLimit(1)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    VStack(alignment: .leading, spacing: 5) {
                        Text(context.state.status).font(.caption).lineLimit(1)
                        ProgressView(value: context.state.progress).tint(.cyan)
                    }
                }
            } compactLeading: {
                Image(systemName: "arrow.triangle.2.circlepath").foregroundStyle(.cyan)
            } compactTrailing: {
                Text(context.state.progress, format: .percent.precision(.fractionLength(0)))
                    .font(.caption2.monospacedDigit())
            } minimal: {
                Image(systemName: "arrow.triangle.2.circlepath").foregroundStyle(.cyan)
            }
            .keylineTint(.cyan)
        }
    }
}

@main struct MazenTransferActivityWidgetBundle: WidgetBundle {
    var body: some Widget {
        MazenTransferLiveActivityWidget()
    }
}
