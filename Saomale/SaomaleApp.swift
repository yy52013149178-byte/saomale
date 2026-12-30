import SwiftUI

@main
struct SaomaleApp: App {
    @StateObject private var store = Store()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(store)
                .onOpenURL { url in store.pendingImportURL = url }
        }
    }
}

struct ContentView: View {
    @EnvironmentObject var store: Store
    @State private var selectedTab = 0

    var body: some View {
        TabView(selection: $selectedTab) {
            HomeView()
                .tabItem { Label("首页", systemImage: "house.fill") }
                .tag(0)
            ImportView(selectedTab: $selectedTab)
                .tabItem { Label("导入", systemImage: "square.and.arrow.down.fill") }
                .tag(1)
            MineView()
                .tabItem { Label("我的", systemImage: "person.crop.circle.fill") }
                .tag(2)
        }
        // 液态玻璃底栏：半透明材质 + 高光顶边
        .toolbarBackground(.ultraThinMaterial, for: .tabBar)
        .toolbarBackground(.visible, for: .tabBar)
        .onChange(of: store.pendingImportURL) { _, url in
            if url != nil { selectedTab = 1 }
        }
    }
}
