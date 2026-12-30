import Foundation
import Combine

/// 本地数据存储：全部数据以 JSON 存在 Documents 目录。
/// Bundle ID 固定（com.saomale.app），覆盖安装升级不会丢数据。
final class Store: ObservableObject {
    @Published var pendingImportURL: URL?
    @Published var data: AppData {
        didSet { save() }
    }

    private let fileURL: URL

    init() {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        fileURL = docs.appendingPathComponent("saomale-data.json")
        if let raw = try? Data(contentsOf: fileURL),
           let decoded = try? JSONDecoder().decode(AppData.self, from: raw),
           !decoded.banks.isEmpty {
            data = decoded
        } else {
            data = AppData.sample
        }
        // 首次启动（或数据损坏）时把示例题库落盘
        save()
    }

    private func save() {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        guard let raw = try? encoder.encode(data) else { return }
        try? raw.write(to: fileURL, options: .atomic)
    }

    // MARK: - 当前题库

    var currentBank: QuestionBank? {
        if let id = data.currentBankID,
           let bank = data.banks.first(where: { $0.id == id }) {
            return bank
        }
        return data.banks.first
    }

    func switchBank(to id: UUID) {
        data.currentBankID = id
    }

    func renameBank(id: UUID, to name: String) {
        let trimmed = name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty,
              let idx = data.banks.firstIndex(where: { $0.id == id }) else { return }
        data.banks[idx].name = trimmed
    }

    func deleteBank(id: UUID) {
        data.banks.removeAll { $0.id == id }
        if data.currentBankID == id {
            data.currentBankID = data.banks.first?.id
        }
        // 删光了就恢复示例题库，避免空状态无路可走
        if data.banks.isEmpty {
            data = AppData.sample
        }
    }

    @discardableResult
    func addBank(name: String, questions: [Question]) -> QuestionBank {
        let bank = QuestionBank(name: name, questions: questions)
        data.banks.append(bank)
        data.currentBankID = bank.id
        return bank
    }

    // MARK: - 题目档位

    func setTier(bankID: UUID, questionID: UUID, tier: Tier) {
        guard let b = data.banks.firstIndex(where: { $0.id == bankID }),
              let q = data.banks[b].questions.firstIndex(where: { $0.id == questionID }) else { return }
        data.banks[b].questions[q].tier = tier
    }

    func resetTiers(bankID: UUID) {
        guard let b = data.banks.firstIndex(where: { $0.id == bankID }) else { return }
        for i in data.banks[b].questions.indices {
            data.banks[b].questions[i].tier = .unrated
        }
    }

    var alwaysShowAnswer: Bool {
        get { data.alwaysShowAnswer }
        set { data.alwaysShowAnswer = newValue }
    }
}
