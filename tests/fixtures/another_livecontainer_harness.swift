// LiveContainer2 follows the folder with the shared apps. The followed code is the app's own; the types
// around it are small stand-ins that keep the same names and read real folders.
import Foundation

protocol LCAppModelDelegate: AnyObject {}
final class Page: LCAppModelDelegate {}

enum V3ContainerPlacement { nonisolated(unsafe) static var isSecondary = true }

enum LCPath {
    nonisolated(unsafe) static var docPath = URL(fileURLWithPath: "/nowhere")
    nonisolated(unsafe) static var lcGroupDocPath = URL(fileURLWithPath: "/nowhere")
    static var lcGroupBundlePath: URL { lcGroupDocPath.appendingPathComponent("Applications") }
}

struct LCContainer: Equatable { let folderName: String }

final class LCAppInfo {
    var relativeBundlePath: String!
    var isShared = false
    private let path: String
    private let saved: NSMutableDictionary
    init?(bundlePath: String) {
        path = bundlePath
        saved = NSMutableDictionary(dictionary: read(bundlePath + "/LCAppInfo.plist") ?? [:])
    }
    var isHidden: Bool { saved["isHidden"] as? Bool ?? false }
    var is32bitEmulator: Bool { saved["emulator"] as? Bool ?? false }
    var dataUUID: String? { saved["LCDataUUID"] as? String }
    var containers: [LCContainer] {
        (saved["LCContainers"] as? [[String: Any]] ?? []).map { LCContainer(folderName: $0["folderName"] as? String ?? "ERROR") }
    }
    func bundlePath() -> String! { path }
    func info() -> NSMutableDictionary! { saved }
}

final class LCAppModel {
    let appInfo: LCAppInfo
    weak var delegate: LCAppModelDelegate?
    var isAppRunning = false
    var isSigningInProgress = false
    var uiContainers: [LCContainer]
    var uiDefaultDataFolder: String?
    var uiSelectedContainer: LCContainer?
    init(appInfo: LCAppInfo, delegate: LCAppModelDelegate? = nil) {
        self.appInfo = appInfo
        self.delegate = delegate
        uiContainers = appInfo.containers
        uiDefaultDataFolder = appInfo.dataUUID
        uiSelectedContainer = uiContainers.first { $0.folderName == uiDefaultDataFolder }
    }
}

final class SharedModel {
    var apps: [LCAppModel] = []
    var hiddenApps: [LCAppModel] = []
    var arm32EmuApps: [LCAppModel] = []
    var appListDelegate: LCAppModelDelegate?
}

func read(_ path: String) -> [String: Any]? {
    guard let data = FileManager.default.contents(atPath: path) else { return nil }
    return try? PropertyListSerialization.propertyList(from: data, options: [], format: nil) as? [String: Any]
}

func expect(_ condition: Bool, _ what: String, line: UInt = #line) {
    guard condition else {
        print("ANOTHER_LIVECONTAINER FAIL line \(line): \(what)")
        exit(1)
    }
}

@main
struct Harness {
    static let files = FileManager.default

    /// As LiveContainer saves an app: its own Info.plist and what LiveContainer remembers next to it.
    static func put(_ name: String, info: [String: Any]?, saved: [String: Any] = [:]) throws {
        let folder = LCPath.lcGroupBundlePath.appendingPathComponent(name)
        try files.createDirectory(at: folder, withIntermediateDirectories: true)
        for (file, content) in [("Info.plist", info), ("LCAppInfo.plist", saved)] {
            guard let content else { continue }
            try PropertyListSerialization.data(fromPropertyList: content, format: .xml, options: 0)
                .write(to: folder.appendingPathComponent(file))
        }
    }
    static func take(_ name: String) throws { try files.removeItem(at: LCPath.lcGroupBundlePath.appendingPathComponent(name)) }
    static func ready(_ identifier: String) -> [String: Any] { ["CFBundleIdentifier": identifier] }
    static func names(_ apps: [LCAppModel]) -> [String] { apps.map { $0.appInfo.relativeBundlePath } }

    /// The list as LiveContainer reads it when it starts.
    static func start(_ model: SharedModel, with name: String) {
        let info = LCAppInfo(bundlePath: LCPath.lcGroupBundlePath.appendingPathComponent(name).path)!
        info.relativeBundlePath = name
        info.isShared = true
        model.apps.append(LCAppModel(appInfo: info))
    }

    @MainActor
    static func followsTheFolder(_ root: URL) throws {
        LCPath.docPath = root.appendingPathComponent("own")
        LCPath.lcGroupDocPath = root.appendingPathComponent("group/LiveContainer")
        try put("one.app", info: ready("one"))
        let model = SharedModel(), page = Page()
        start(model, with: "one.app")
        model.appListDelegate = page
        let first = model.apps[0]

        // Sharing an app in the first LiveContainer shows it here after the return, once.
        try put("two.app", info: ready("two"))
        try put("hidden.app", info: ready("hidden"), saved: ["isHidden": true])
        try put("emulator.app", info: ready("emulator"), saved: ["emulator": true])
        try Data("x".utf8).write(to: LCPath.lcGroupBundlePath.appendingPathComponent("notes.txt"))
        model.followSharedApps()
        model.followSharedApps()
        expect(names(model.apps) == ["one.app", "emulator.app", "two.app"], "new shared apps: \(names(model.apps))")
        expect(names(model.hiddenApps) == ["hidden.app"], "a hidden app stays hidden: \(names(model.hiddenApps))")
        expect(names(model.arm32EmuApps) == ["emulator.app"], "the 32-bit emulator: \(names(model.arm32EmuApps))")
        expect(model.apps[0] === first, "an app that is already listed is not replaced")
        expect(model.apps.dropFirst().allSatisfy { $0.appInfo.isShared && $0.delegate === page }, "a new app belongs to the page")

        // The first LiveContainer still copies or signs the app: not yet, and not half of it.
        try put("copying.app", info: nil)
        try put("signing.app", info: ["CFBundleIdentifier": "helper", "LCBundleIdentifier": "signing"])
        model.followSharedApps()
        expect(model.apps.count == 3 && model.hiddenApps.count == 1, "an app in the middle of signing waits")
        try put("signing.app", info: ready("signing"))
        model.followSharedApps()
        expect(names(model.apps).last == "signing.app" && model.apps.count == 4, "a signed app appears")

        // An app of this LiveContainer alone is never in that folder and stays.
        let own = LCAppInfo(bundlePath: root.path)!
        own.relativeBundlePath = "own.app"
        model.apps.append(LCAppModel(appInfo: own))

        // Converted back in the first LiveContainer. What runs or is being signed stays until that is over.
        for name in ["two.app", "hidden.app", "emulator.app", "signing.app"] { try take(name) }
        model.apps[2].isAppRunning = true
        model.apps[3].isSigningInProgress = true
        model.followSharedApps()
        expect(names(model.apps) == ["one.app", "two.app", "signing.app", "own.app"], "busy apps stay: \(names(model.apps))")
        expect(model.hiddenApps.isEmpty && model.arm32EmuApps.isEmpty, "gone in every list")
        model.apps[1].isAppRunning = false
        model.apps[2].isSigningInProgress = false
        model.followSharedApps()
        expect(names(model.apps) == ["one.app", "own.app"], "afterwards they are gone: \(names(model.apps))")

        // A shared app with the same folder name as an own one is another app.
        try put("own.app", info: ready("own"))
        model.followSharedApps()
        expect(names(model.apps) == ["one.app", "own.app", "own.app"], "both are listed: \(names(model.apps))")
        try take("own.app")
        model.followSharedApps()
        expect(names(model.apps) == ["one.app", "own.app"] && !model.apps[1].appInfo.isShared, "only the shared one goes")

        // Nothing is known about a folder that cannot be read, so nothing changes.
        try files.moveItem(at: LCPath.lcGroupBundlePath, to: root.appendingPathComponent("away"))
        model.followSharedApps()
        expect(names(model.apps) == ["one.app", "own.app"], "an unreadable folder removes nothing")
        try files.moveItem(at: root.appendingPathComponent("away"), to: LCPath.lcGroupBundlePath)

        // The first LiveContainer changes the folder itself, and without an App Group there is none.
        try put("two.app", info: ready("two"))
        V3ContainerPlacement.isSecondary = false
        model.followSharedApps()
        expect(model.apps.count == 2, "the first LiveContainer keeps its own list")
        V3ContainerPlacement.isSecondary = true
        LCPath.docPath = LCPath.lcGroupDocPath
        model.followSharedApps()
        expect(model.apps.count == 2, "its own folder is not a shared one")
        LCPath.docPath = root.appendingPathComponent("own")
        model.followSharedApps()
        expect(model.apps.count == 3, "the same app is found once both are right")
    }

    /// The other LiveContainer opened the app first and gave it a data folder.
    static func keepsTheData() throws {
        try put("game.app", info: ready("game"))
        let info = LCAppInfo(bundlePath: LCPath.lcGroupBundlePath.appendingPathComponent("game.app").path)!
        let app = LCAppModel(appInfo: info)
        info.info()["remark"] = "changed here"
        for saved in [[:], ["LCContainers": [[String: Any]]()], ["LCContainers": [["folderName": "", "name": "x"]]]] as [[String: Any]] {
            try put("game.app", info: ready("game"), saved: saved)
            app.adoptDataFolders()
            expect(app.uiContainers.isEmpty && app.uiSelectedContainer == nil, "no data folder yet")
            expect(info.info()["remark"] as? String == "changed here", "and nothing to take over")
        }
        try put("game.app", info: ready("game"), saved: [
            "LCDataUUID": "B", "LCContainers": [["folderName": "A", "name": "A"], ["folderName": "B", "name": "B"]]])
        app.adoptDataFolders()
        expect(app.uiContainers.map(\.folderName) == ["A", "B"], "the data folders of the other one")
        expect(app.uiDefaultDataFolder == "B" && app.uiSelectedContainer?.folderName == "B", "its chosen one")
        expect(app.appInfo.containers.count == 2, "and they are saved with the app from now on")
    }

    static func answersLinks() {
        for link in ["https://example.com/a.ipa", "HTTP://example.com/a.ipa", "sidestore://install?url=x", "SideStore://source",
                     "livecontainer2://source?url=x", "livecontainer2://Setup", "livecontainer2://refresh",
                     "livecontainer2://livecontainer-launch?bundle-name=builtinSideStore",
                     "livecontainer2://livecontainer-launch?open-url=eA==&bundle-name=builtinSideStore"] {
            expect(V3SecondaryContainerGuide.belongsToFirst(URL(string: link)!), "SideStore: \(link)")
        }
        for link in ["livecontainer2://livecontainer-launch?bundle-name=two.app", "livecontainer2://open-web-page?url=eA==",
                     "livecontainer2://open-url?url=eA==", "livecontainer2://certificate?cert=x", "livecontainer2://",
                     "file:///tmp/a.ipa", "livecontainer2://livecontainer-relaunch"] {
            expect(!V3SecondaryContainerGuide.belongsToFirst(URL(string: link)!), "own: \(link)")
        }
    }

    /// An update of LiveContainer does not change its copies, so each one says which build it is from.
    static func noticesAnOlderCopy() {
        let name = "test.another-livecontainer.\(UUID().uuidString)", store = UserDefaults(suiteName: name)!
        defer { store.removePersistentDomain(forName: name) }
        let both = ["livecontainer", "livecontainer2", "livecontainer3"]
        typealias Copy = V3ContainerBuilds.Copy
        func older(_ build: String? = "new") -> [Copy] { V3ContainerBuilds.older(than: build, installed: both, in: store) }
        // Nobody has opened these yet, or they are from before copies said it. Opening them tells which.
        let two = Copy(name: "LiveContainer2", isFromAnotherBuild: false)
        expect(older() == [two, Copy(name: "LiveContainer3", isFromAnotherBuild: false)], "\(older())")
        expect(two.title == "Open LiveContainer2 once" && two.advice.contains("If this notice stays, install it again above"), two.advice)
        V3ContainerBuilds.remember("old", for: "livecontainer2", in: store)
        V3ContainerBuilds.remember("new", for: "LiveContainer3", in: store)
        let old = Copy(name: "LiveContainer2", isFromAnotherBuild: true)
        expect(older() == [old], "\(older())")
        expect(old.title == "LiveContainer2 may be from an earlier version" && old.advice.contains("Install it again above, then open it once."), old.advice)
        expect(V3ContainerBuilds.older(than: "new", installed: ["livecontainer", "livecontainer3"], in: store).isEmpty, "only installed ones")
        V3ContainerBuilds.remember("new", for: "livecontainer2", in: store)
        expect(older().isEmpty, "installed again and opened")
        // Without a number of its own build, nothing can be compared.
        for build in [nil, ""] {
            expect(older(build).isEmpty, "unknown build")
            V3ContainerBuilds.remember(build, for: "livecontainer2", in: store)
        }
        V3ContainerBuilds.remember("new", for: nil, in: store)
        V3ContainerBuilds.remember("new", for: "livecontainer", in: store)
        expect(store.dictionary(forKey: V3ContainerBuilds.key) as? [String: String]
            == ["livecontainer2": "new", "livecontainer3": "new"], "nothing else is written")
    }

    @MainActor
    static func main() throws {
        let root = URL(fileURLWithPath: CommandLine.arguments[1])
        noticesAnOlderCopy()
        try followsTheFolder(root)
        try keepsTheData()
        answersLinks()
        expect(V3SharedAppFolder.change(listed: ["a.app"], busy: [], folder: ["a.app", ".DS_Store"])
            == .init(added: [], removed: []), "nothing to do")
        for guide in V3SharedAppGuide.allCases {
            let data = try JSONSerialization.data(withJSONObject: ["title": guide.title, "steps": guide.steps] as [String: Any])
            print("GUIDE \(guide) \(String(decoding: data, as: UTF8.self))")
        }
        print("ANOTHER_LIVECONTAINER PASS")
    }
}
