import SwiftUI

struct HomeView: View {
    @EnvironmentObject var store: Store

    @State private var index = 0
    @State private var stars = 0
    @State private var showAnswer = false
    @State private var dragOffset: CGSize = .zero
    @State private var isFlyingOut = false
    @State private var showBankList = false
    @State private var finished = false

    private var bank: QuestionBank? { store.currentBank }

    /// 首页只显示还没刷过的题；刷过的进「我的」对应档位，不再出现
    private var queue: [Question] {
        bank?.questions.filter { $0.tier == .unrated } ?? []
    }

    private var currentQuestion: Question? { queue.first }

    var body: some View {
        ZStack {
            AppBackground()
            VStack(spacing: 14) {
                topBar
                if let bank, !bank.questions.isEmpty {
                    if finished || currentQuestion == nil {
                        finishedView(bank: bank)
                    } else if let question = currentQuestion {
                        questionCard(question: question, total: bank.questions.count)
                    }
                } else {
                    emptyView
                }
            }
            .padding(.horizontal, 16)
            .padding(.top, 8)
            .padding(.bottom, 12)
        }
        .sheet(isPresented: $showBankList) {
            BankListView()
        }
        .onChange(of: store.data.currentBankID) { _, _ in
            resetSession()
        }
        .onAppear {
            showAnswer = store.alwaysShowAnswer
        }
    }

    // MARK: - 顶栏

    private var topBar: some View {
        HStack {
            Button {
                showBankList = true
            } label: {
                Label("更换题库", systemImage: "books.vertical.fill")
                    .font(.subheadline.weight(.semibold))
                    .padding(.horizontal, 14)
                    .padding(.vertical, 9)
            }
            .glassCard(cornerRadius: 20)

            Spacer()

            if let bank {
                Text(bank.name)
                    .font(.subheadline.weight(.medium))
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
        }
    }

    // MARK: - 题目卡片

    private func questionCard(question: Question, total: Int) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top) {
                Text("还剩 \(queue.count) 题 · 共 \(total) 题")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                    .padding(.horizontal, 10)
                    .padding(.vertical, 5)
                    .background(Color.white.opacity(0.45), in: Capsule())
                Spacer()
                StarPicker(stars: $stars)
            }

            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    Text(question.stem)
                        .font(.title3)
                        .lineSpacing(6)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .textSelection(.enabled)

                    if !question.answer.isEmpty {
                        if showAnswer {
                            Divider()
                            Text(question.answer)
                                .font(.body)
                                .lineSpacing(5)
                                .foregroundStyle(.primary.opacity(0.85))
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .textSelection(.enabled)
                            Button("隐藏答案解析") {
                                withAnimation { showAnswer = false }
                            }
                            .font(.subheadline.weight(.semibold))
                        } else {
                            Button {
                                withAnimation { showAnswer = true }
                            } label: {
                                Label("显示答案解析", systemImage: "eye.fill")
                                    .font(.subheadline.weight(.semibold))
                                    .padding(.horizontal, 16)
                                    .padding(.vertical, 10)
                            }
                            .glassCard(cornerRadius: 18)
                        }
                    }
                }
                .padding(.vertical, 4)
            }

            HStack {
                Image(systemName: "hand.draw.fill")
                Text(stars == 0 ? "左滑 = 已会，下一题" : "左滑 = 记为\(Tier.fromStars(stars).title)，下一题")
            }
            .font(.footnote)
            .foregroundStyle(.secondary)
            .frame(maxWidth: .infinity)
        }
        .padding(22)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .glassCard(cornerRadius: 32)
        .offset(x: dragOffset.width, y: dragOffset.height * 0.25)
        .rotationEffect(.degrees(Double(dragOffset.width) / 28))
        // simultaneousGesture：与卡片内 ScrollView 共存，纵向滚动不被左滑手势抢走
        .simultaneousGesture(
            DragGesture(minimumDistance: 24)
                .onChanged { value in
                    guard !isFlyingOut else { return }
                    // 只处理横向为主的拖动；纵向交给 ScrollView
                    guard abs(value.translation.width) > abs(value.translation.height) else { return }
                    // 只跟手左滑；右滑给一点阻尼后弹回
                    let x = value.translation.width
                    dragOffset = CGSize(
                        width: x < 0 ? x : x * 0.25,
                        height: value.translation.height)
                }
                .onEnded { value in
                    guard !isFlyingOut else { return }
                    if value.translation.width < -90
                        && abs(value.translation.width) > abs(value.translation.height) {
                        commitAndNext()
                    } else {
                        withAnimation(.spring(response: 0.35, dampingFraction: 0.75)) {
                            dragOffset = .zero
                        }
                    }
                }
        )
    }

    private func commitAndNext() {
        guard let bank, let question = currentQuestion else { return }
        let tier = Tier.fromStars(stars)
        store.setTier(bankID: bank.id, questionID: question.id, tier: tier)

        isFlyingOut = true
        withAnimation(.easeIn(duration: 0.22)) {
            dragOffset = CGSize(width: -520, height: dragOffset.height)
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.24) {
            dragOffset = .zero
            stars = 0
            showAnswer = store.alwaysShowAnswer
            // 题目已记入对应档位并离开队列；队列空了就是刷完
            finished = queue.isEmpty
            isFlyingOut = false
        }
    }

    // MARK: - 完成 / 空状态

    private func finishedView(bank: QuestionBank) -> some View {
        VStack(spacing: 18) {
            Image(systemName: "checkmark.seal.fill")
                .font(.system(size: 64))
                .foregroundStyle(.green)
            Text("这个题库刷完了")
                .font(.title2.weight(.bold))
            Text("已会 \(bank.count(of: .mastered)) 题 · 一星 \(bank.count(of: .one)) 题 · 二星 \(bank.count(of: .two)) 题 · 三星 \(bank.count(of: .three)) 题")
                .font(.subheadline)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
            Text("去「我的」里集中复习标了星的题，或者再刷一遍。")
                .font(.footnote)
                .foregroundStyle(.secondary)

            Button {
                store.resetTiers(bankID: bank.id)
                resetSession()
            } label: {
                Label("再刷一遍", systemImage: "arrow.counterclockwise")
                    .font(.headline)
                    .padding(.horizontal, 22)
                    .padding(.vertical, 12)
            }
            .glassCard(cornerRadius: 22)
        }
        .padding(28)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .glassCard(cornerRadius: 32)
    }

    private var emptyView: some View {
        VStack(spacing: 14) {
            Image(systemName: "tray.fill")
                .font(.system(size: 52))
                .foregroundStyle(.secondary)
            Text("当前题库没有题目")
                .font(.headline)
            Text("去「导入」页导入 PDF / Word / TXT 题库，\n或点左上角更换题库。")
                .font(.subheadline)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
        }
        .padding(28)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .glassCard(cornerRadius: 32)
    }

    private func resetSession() {
        index = 0
        stars = 0
        dragOffset = .zero
        isFlyingOut = false
        finished = false
        showAnswer = store.alwaysShowAnswer
    }
}
