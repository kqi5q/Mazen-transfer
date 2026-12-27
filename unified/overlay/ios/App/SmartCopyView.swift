import SwiftUI
import GarlicCore
import Foundation

struct SmartCopyRequest: Encodable, Sendable {
    let action: String
    let source: Data
    let target: Data
    let sourceSHA256: String
    let targetSHA256: String
    let selection: [String]?
}

struct SmartCopyChoice: Decodable, Identifiable, Sendable {
    let id: String
    let title: String
    let detail: String
    let kind: String
}

struct SmartCopyComparison: Decodable, Sendable {
    struct Row: Decodable, Sendable {
        let domain: String
        let label: String
        let before: String
        let after: String
    }
    let rows: [Row]
    let unavailable: [String]
    let scope: String
}

struct SmartCopyInspection: Decodable, Sendable {
    let choices: [SmartCopyChoice]
    let outfitRoom: [String: Int]
    let vehicleRoom: Int
    let warnings: [String]
    let comparison: SmartCopyComparison
}

struct SmartCopyPreview: Decodable, Sendable {
    let output: Data
    let sourceSHA256: String
    let targetSHA256: String
    let outputSHA256: String
    let summary: [String]
    let warnings: [String]
    let comparison: SmartCopyComparison
}

@MainActor
struct SmartCopyView: View {
    @ObservedObject var library: UnifiedLibraryModel
    @Environment(\.locale) private var locale
    @Environment(\.dismiss) private var dismiss
    @State private var sourceID = ""
    @State private var targetID = ""
    @State private var inspection: SmartCopyInspection?
    @State private var originalComparison: SmartCopyComparison?
    @State private var selected = Set<String>()
    @State private var pending: SmartCopyPreview?
    @State private var pendingSource: SmartSaveSlot?
    @State private var pendingTarget: SmartSaveSlot?
    @State private var error = ""
    @State private var working = false
    @State private var confirmed = false
    @State private var complete = false

    private struct Choice: Identifiable {
        let archiveName: String
        let slot: SmartSaveSlot
        var id: String { slot.id }
        var label: String { archiveName + " / " + slot.relativePath }
    }
    private var slots: [Choice] {
        library.archives.flatMap { archive in
            archive.slots.filter { $0.supported && $0.name.hasPrefix("SARC") }.map { Choice(archiveName: archive.name, slot: $0) }
        }
    }
    private var source: SmartSaveSlot? { slots.first { $0.id == sourceID }?.slot }
    private var target: SmartSaveSlot? { slots.first { $0.id == targetID }?.slot }
    private func l(_ ar: String, _ en: String) -> String { locale.language.languageCode?.identifier == "ar" ? ar : en }

    private func clear() {
        inspection = nil
        originalComparison = nil
        selected.removeAll()
        pending = nil
        pendingSource = nil; pendingTarget = nil
        error = ""
        complete = false
    }
    private func checkPair() async {
        guard let source, let target, source.id != target.id, !working else { return }
        working = true; defer { working = false }
        clear()
        do {
            let value = try await library.inspectCopy(source: source, target: target)
            guard sourceID == source.id, targetID == target.id else { return }
            inspection = value
        } catch { self.error = error.localizedDescription }
    }
    private func compareOriginal() async {
        guard let source, !working else { return }
        working = true; defer { working = false }
        clear()
        do {
            let value = try await library.compareOriginalCopy(source)
            guard sourceID == source.id else { return }
            originalComparison = value
        } catch { self.error = error.localizedDescription }
    }

    private func prepare() async {
        guard let source, let target, source.id != target.id, !selected.isEmpty, selected.count <= 20, !working else { return }
        working = true; defer { working = false }
        pending = nil; error = ""
        do {
            let value = try await library.previewCopy(source: source, target: target, selection: selected.sorted())
            guard sourceID == source.id, targetID == target.id else { return }
            pendingSource = source; pendingTarget = target; pending = value
        } catch { self.error = error.localizedDescription }
    }
    private func commit() async {
        guard let source = pendingSource, let target = pendingTarget, let pending, !working else { return }
        working = true; defer { working = false }
        error = ""
        do {
            try await library.commitCopy(source: source, target: target, proposal: pending)
            self.pending = nil
            inspection = nil
            selected.removeAll()
            complete = true
        } catch { self.error = error.localizedDescription; self.pending = nil }
    }
    private func comparison(_ value: SmartCopyComparison, before: String, after: String) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(l("المقارنة حسب الحقول المدعومة فقط: الملابس المحفوظة، المركبات والأموال.", "Only supported saved outfits, vehicle details and money fields are compared.")).font(.caption).foregroundStyle(.secondary)
            ForEach(Array(value.rows.enumerated()), id: \.offset) { index, row in
                VStack(alignment: .leading, spacing: 4) {
                    Text(row.label).font(.caption.bold())
                    Text(before + ": " + row.before).font(.caption)
                    Text(after + ": " + row.after).font(.caption).foregroundStyle(row.before == row.after ? Color.secondary : Color.accentColor)
                }
            }
            if !value.unavailable.isEmpty {
                Text(l("غير متاح للتحقق: ", "Unavailable to compare: ") + value.unavailable.joined(separator: ", "))
                    .font(.caption).foregroundStyle(.orange)
            }
        }
    }

    var body: some View {
        NavigationStack {
            List {
                Section(l("اختر التخزينة المصدر والوجهة", "Choose source and destination")) {
                    Picker(l("المصدر", "Source"), selection: $sourceID) {
                        Text(l("اختر تخزينة", "Choose a save")).tag("")
                        ForEach(slots.filter { $0.id != targetID }) { Text($0.label).tag($0.id) }
                    }.accessibilityIdentifier("smart-copy-source")
                    Picker(l("الوجهة", "Destination"), selection: $targetID) {
                        Text(l("اختر تخزينة", "Choose a save")).tag("")
                        ForEach(slots.filter { $0.id != sourceID }) { Text($0.label).tag($0.id) }
                    }.accessibilityIdentifier("smart-copy-target")
                    Text(l("تُنسخ فقط الأطقم المحفوظة والمركبات القابلة للمشاركة إلى خانات فارغة. لن يتغير المصدر أو تُستبدل مركبات موجودة. حقائب وصناديق السيارة لا تُنسخ.", "Only supported saved outfits and shareable parked cars are copied into empty slots. Source and existing cars stay unchanged. Car cargo is not copied.")).font(.caption).foregroundStyle(.secondary)
                    Button { Task { await checkPair() } } label: {
                        Label(l("فحص ومقارنة التخزينتين", "Inspect and compare saves"), systemImage: "list.bullet.rectangle")
                    }.disabled(source == nil || target == nil || working || library.hasActive)
                    Button { Task { await compareOriginal() } } label: {
                        Label(l("مقارنة أصل المصدر بنسخته الحالية","Compare source original / current"),systemImage:"clock.arrow.circlepath")
                    }.disabled(source == nil || working || library.hasActive)
                      .accessibilityIdentifier("smart-copy-compare-original")
                    if library.hasActive {
                        Text(l("أغلق محرر التخزينة الحالية بعد حفظها أولًا.", "Save and close the current editor first.")).foregroundStyle(.orange)
                    }
                }
                if let originalComparison {
                    Section(l("مقارنة النسخة الأصلية والحالية (للقراءة فقط)", "Original / current comparison (read-only)")) {
                        comparison(originalComparison,before:l("الأصلية","Original"),after:l("الحالية","Current"))
                    }
                }
                if complete {
                    Section {
                        Label(l("تم حفظ النسخة المعدّلة وحدها كإصدار جديد. الأصل محفوظ.", "Copied to a new destination revision. Original preserved."), systemImage: "checkmark.seal.fill").foregroundStyle(.green)
                    }
                }
                if let inspection {
                    Section(l("مقارنة المصدر والوجهة (للقراءة فقط)", "Source / destination comparison (read-only)")) {
                        DisclosureGroup(l("عرض الفروقات المدعومة", "Show supported differences")) {
                            comparison(inspection.comparison, before: l("المصدر", "Source"), after: l("الوجهة", "Destination"))
                        }
                        ForEach(Array(inspection.warnings.enumerated()), id: \.offset) { _, warning in
                            Text(warning).font(.caption).foregroundStyle(.orange)
                        }
                    }
                    Section(l("العناصر المتاحة للنسخ", "Available copy items")) {
                        Text(l("الخانات الفارغة: ", "Free slots: ") + "Lucia: \(inspection.outfitRoom["lucia"] ?? 0) • Jason: \(inspection.outfitRoom["jason"] ?? 0) • " + l("مركبات: ", "Vehicles: ") + String(inspection.vehicleRoom)).font(.caption)
                        if inspection.choices.isEmpty { Text(l("لا توجد عناصر مدعومة تناسب الوجهة.", "No compatible items fit the destination.")).foregroundStyle(.secondary) }
                        ForEach(inspection.choices) { choice in
                            Toggle(isOn: Binding(get: { selected.contains(choice.id) }, set: { value in
                                if value && selected.count < 20 { selected.insert(choice.id) }
                                else { selected.remove(choice.id) }
                                pending = nil; error = ""
                            })) {
                                VStack(alignment: .leading, spacing: 4) {
                                    Label(choice.title, systemImage: choice.kind == "outfit" ? "tshirt" : "car")
                                    Text(choice.detail).font(.caption).foregroundStyle(.secondary)
                                }
                            }.accessibilityIdentifier("smart-copy-item-" + choice.id)
                        }
                        Button { Task { await prepare() } } label: {
                            Label(l("معاينة النسخ المحدد (\(selected.count))", "Preview selected copies (\(selected.count))"), systemImage: "doc.on.doc")
                        }.disabled(selected.isEmpty || working)
                    }
                }
                if let pending {
                    Section(l("المعاينة قبل الحفظ", "Preview before saving")) {
                        ForEach(Array(pending.summary.enumerated()), id: \.offset) { _, line in
                            Label(line, systemImage: "checkmark.circle")
                        }
                        ForEach(Array(pending.warnings.enumerated()), id: \.offset) { _, line in
                            Text(line).font(.caption).foregroundStyle(.orange)
                        }
                        DisclosureGroup(l("عرض فرق الوجهة قبل وبعد", "Show destination before / after")) {
                            comparison(pending.comparison, before: l("قبل", "Before"), after: l("بعد", "After"))
                        }
                        Button { confirmed = true } label: {
                            Label(l("تأكيد النسخ إلى الوجهة", "Confirm copy to destination"), systemImage: "checkmark.shield")
                        }.buttonStyle(.borderedProminent).disabled(working).accessibilityIdentifier("smart-copy-confirm")
                    }
                }
                if working { Section { ProgressView(l("جارٍ الفحص…", "Checking…")) } }
                if !error.isEmpty { Section { Text(error).foregroundStyle(.orange).font(.caption).textSelection(.enabled) } }
            }
            .navigationTitle(l("نقل الأطقم والمركبات", "Copy outfits and vehicles"))
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(l("إغلاق", "Close")) { dismiss() }.disabled(working) } }
            .disabled(working)
            .interactiveDismissDisabled(working)
            .onChange(of: sourceID) { _, _ in clear() }
            .onChange(of: targetID) { _, _ in clear() }
            .confirmationDialog(l("حفظ التعديلات في الوجهة فقط؟", "Save only to the destination?"), isPresented: $confirmed, titleVisibility: .visible) {
                Button(l("حفظ نسخة جديدة", "Save new revision")) { Task { await commit() } }
                Button(l("إلغاء", "Cancel"), role: .cancel) {}
            } message: {
                Text(l("سيكون الأصل محفوظًا. لن تُغيَّر تخزينة المصدر أو أي ملفات أخرى.", "The original is kept. Source and all other files stay unchanged."))
            }
        }
    }
}
