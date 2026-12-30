import SwiftUI
import UniformTypeIdentifiers

struct ImportView: View {
    @EnvironmentObject var store: Store
    @Binding var selectedTab: Int

    @State private var showFilePicker = false
    @State private var isParsing = false
    @State private var errorMessage: String?
    @State private var preview: PreviewData?

    struct PreviewData: Identifiable {
        let id = UUID()
        var bankName: String
        var questions: [Question]
    }

    // .data = 所有文件可单选（.item 是抽象类，能看不能点）；
    // 真正的格式校验在 DocumentParser 里按扩展名做。
    private var allowedTypes: [UTType] {
        [.data]
    }

    var body: some View {
        ZStack {
            AppBackground()
            ScrollView {
                VStack(spacing: 18) {
                    VStack(spacing: 12) {
                        Image(systemName: "doc.text.magnifyingglass")
                            .font(.system(size: 56))
                            .foregroundStyle(.blue)
                        Text("导入题库")
                            .font(.title2.weight(.bold))
                        Text("选择 PDF / Word(.docx) / TXT 文件，\n也可以在微信/QQ 里长按文件 → 用其他应用打开 → 扫码了。")
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                            .multilineTextAlignment(.center)

                        Button {
                            showFilePicker = true
                        } label: {
                            if isParsing {
                                HStack(spacing: 10) {
                                    ProgressView()
                                    Text("正在解析切题…")
                                }
                                .font(.headline)
                                .padding(.horizontal, 26)
                                .padding(.vertical, 14)
                            } else {
                                Label("选择文件导入", systemImage: "folder.fill")
                                    .font(.headline)
                                    .padding(.horizontal, 26)
                                    .padding(.vertical, 14)
                            }
                        }
                        .glassCard(cornerRadius: 24)
                        .disabled(isParsing)
                    }
                    .padding(26)
                    .frame(maxWidth: .infinity)
                    .glassCard(cornerRadius: 32)

                    VStack(alignment: .leading, spacing: 10) {
                        Label("切题规则", systemImage: "scissors")
                            .font(.headline)
                        Text("· 识别行首题号：1. / 1、/ 1) / （1）/ 一、\n· 「答案：」「解析：」「【答案】」后面的内容自动拆到答案区\n· 切完先预览：可以删掉误切的题、合并相邻题，确认后再保存\n· 扫描版 PDF（图片）提取不到文字，请用文字版文件\n· 全部在手机本地解析，不联网、不上传")
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                            .lineSpacing(5)
                    }
                    .padding(22)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .glassCard(cornerRadius: 28)
                }
                .padding(16)
            }
        }
        .fileImporter(isPresented: $showFilePicker,
                      allowedContentTypes: allowedTypes,
                      allowsMultipleSelection: false) { result in
            switch result {
            case .success(let urls):
                if let url = urls.first {
                    parseFile(url)
                }
            case .failure(let error):
                errorMessage = error.localizedDescription
            }
        }
        .sheet(item: $preview) { data in
            ImportPreviewView(bankName: data.bankName, questions: data.questions) {
                selectedTab = 0
            }
        }
        .onChange(of: store.pendingImportURL) { _, url in
            if let url { store.pendingImportURL = nil; parseFile(url) }
        }
        .onAppear {
            if let url = store.pendingImportURL {
                store.pendingImportURL = nil; parseFile(url)
            }
        }
        .alert("导入失败", isPresented: Binding(
            get: { errorMessage != nil },
            set: { if !$0 { errorMessage = nil } }
        )) {
            Button("知道了", role: .cancel) { errorMessage = nil }
        } message: {
            Text(errorMessage ?? "")
        }
    }

    private func parseFile(_ url: URL) {
        isParsing = true
        let defaultName = url.deletingPathExtension().lastPathComponent
        Task.detached(priority: .userInitiated) {
            let accessed = url.startAccessingSecurityScopedResource()
            defer { if accessed { url.stopAccessingSecurityScopedResource() } }
            do {
                let questions = try DocumentParser.parse(url: url)
                await MainActor.run {
                    isParsing = false
                    preview = PreviewData(bankName: defaultName, questions: questions)
                }
            } catch {
                await MainActor.run {
                    isParsing = false
                    errorMessage = (error as? LocalizedError)?.errorDescription
                        ?? error.localizedDescription
                }
            }
        }
    }
}

// MARK: - 导入预览：删题 / 合并相邻题 / 改题库名 / 确认保存

struct ImportPreviewView: View {
    @EnvironmentObject var store: Store
    @Environment(\.dismiss) var dismiss

    @State var bankName: String
    @State var questions: [Question]
    var onSaved: () -> Void

    var body: some View {
        NavigationStack {
            ZStack {
                AppBackground()
                VStack(spacing: 12) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("题库名称")
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(.secondary)
                        TextField("题库名称", text: $bankName)
                            .font(.headline)
                            .padding(12)
                            .background(Color.white.opacity(0.5),
                                        in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                        Text("共切出 \(questions.count) 道题。左滑可删除误切的题，点「合并下一题」把切碎的题拼回去。")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    .padding(.horizontal, 16)
                    .padding(.top, 12)

                    List {
                        ForEach(Array(questions.enumerated()), id: \.element.id) { pair in
                            let idx = pair.offset
                            let question = pair.element
                            VStack(alignment: .leading, spacing: 8) {
                                Text("第 \(idx + 1) 题")
                                    .font(.caption.weight(.bold))
                                    .foregroundStyle(.blue)
                                Text(question.stem)
                                    .font(.subheadline)
                                    .lineLimit(6)
                                if !question.answer.isEmpty {
                                    Text(question.answer)
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                        .lineLimit(3)
                                }
                                if idx + 1 < questions.count {
                                    Button {
                                        mergeWithNext(at: idx)
                                    } label: {
                                        Label("合并下一题", systemImage: "arrow.triangle.merge")
                                            .font(.caption.weight(.semibold))
                                    }
                                    .buttonStyle(.bordered)
                                }
                            }
                            .padding(.vertical, 4)
                            .listRowBackground(Color.white.opacity(0.35))
                        }
                        .onDelete { offsets in
                            questions.remove(atOffsets: offsets)
                        }
                    }
                    .scrollContentBackground(.hidden)
                }
            }
            .navigationTitle("导入预览")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存题库") {
                        let name = bankName.trimmingCharacters(in: .whitespacesAndNewlines)
                        store.addBank(name: name.isEmpty ? "未命名题库" : name,
                                      questions: questions)
                        dismiss()
                        onSaved()
                    }
                    .fontWeight(.bold)
                    .disabled(questions.isEmpty)
                }
            }
        }
    }

    private func mergeWithNext(at idx: Int) {
        guard questions.indices.contains(idx),
              questions.indices.contains(idx + 1) else { return }
        let next = questions[idx + 1]
        questions[idx].stem += "\n" + next.stem
        if !next.answer.isEmpty {
            questions[idx].answer = questions[idx].answer.isEmpty
                ? next.answer
                : questions[idx].answer + "\n" + next.answer
        }
        questions.remove(at: idx + 1)
    }
}
