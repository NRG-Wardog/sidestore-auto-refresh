// Test doubles for the OS APIs. These verify our Swift types and coordinator
// behavior, NOT iOS delivery, transport, signing, or physical-device execution.
import Foundation

/// A macOS runner has no App Group entitlement, so the real container lookup
/// reports every group unavailable and the scheduler would correctly refuse to
/// run anything. This answers the same question with a real directory, so the
/// harness exercises the shared-store path the app actually takes on device.
final class HarnessContainerFileManager: FileManager {
    static var roots: [String: URL] = [:]
    static func install() {
        V3SharedAppGroup.containerFileManager = HarnessContainerFileManager()
    }
    override func containerURL(forSecurityApplicationGroupIdentifier identifier: String) -> URL? {
        if let existing = HarnessContainerFileManager.roots[identifier] { return existing }
        let root = URL(fileURLWithPath: NSTemporaryDirectory(), isDirectory: true)
            .appendingPathComponent("v3-harness-store-\(getpid())", isDirectory: true)
            .appendingPathComponent(identifier.replacingOccurrences(of: "/", with: "_"),
                                    isDirectory: true)
        try? FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        HarnessContainerFileManager.roots[identifier] = root
        return root
    }
}
@MainActor enum LiveContainerNetworkPreflight {
    static var error: Error?
    static var checks = 0
    static var runIDs: [String] = []
    static func recordResumedAdmission(runID: String) { runIDs.append(runID) }
    enum Disposition {
        case tunnelInterfaceObserved(activationAttempted: Bool)
        case deferredToOwnedProbe

        var activationAttempted: Bool {
            if case .tunnelInterfaceObserved(let attempted) = self { return attempted }
            return false
        }

        var ledgerStatus: String {
            switch self {
            case .tunnelInterfaceObserved: return "passed"
            case .deferredToOwnedProbe: return "deferred_to_owned_probe"
            }
        }
    }

    static func check(allowForegroundActivation: Bool, scheduledBackground: Bool, runID: String,
                      ownsRun: @escaping @MainActor () -> Bool) async throws -> Disposition {
        guard ownsRun() else { throw CancellationError() }
        checks += 1
        runIDs.append(runID)
        if let error { throw error }
        return .tunnelInterfaceObserved(activationAttempted: false)
    }
    static func enableInForeground(runID: String) async throws {
        // These are OS-effect doubles, not a second implementation of retry policy.
        if let error { throw error }
    }
    static func settleAfterActivation(ownsRun: @escaping @MainActor () -> Bool) async throws {
        guard ownsRun() else { throw CancellationError() }
    }
    static func consumePendingReturn() -> Bool { false }
}
class BGTask {
    var expirationHandler: (() -> Void)?
    var completions: [Bool] = []
    func setTaskCompleted(success: Bool) { completions.append(success) }
}
class BGProcessingTask: BGTask {}
class BGAppRefreshTask: BGTask {}
class BGTaskRequest { let identifier: String; var earliestBeginDate: Date?; init(identifier: String) { self.identifier = identifier } }
class BGProcessingTaskRequest: BGTaskRequest { var requiresNetworkConnectivity = false; var requiresExternalPower = false }
class BGAppRefreshTaskRequest: BGTaskRequest {}
class BGTaskScheduler {
    static let shared = BGTaskScheduler()
    var requests: [BGTaskRequest] = []
    var reject = false
    var handlers: [String: (BGTask) -> Void] = [:]
    var cancelled: [String] = []
    func register(forTaskWithIdentifier identifier: String, using queue: DispatchQueue?, launchHandler: @escaping (BGTask) -> Void) -> Bool {
        handlers[identifier] = launchHandler
        return true
    }
    func submit(_ request: BGTaskRequest) throws {
        if reject { throw NSError(domain: "BGTaskSchedulerErrorDomain", code: 3) }
        requests.append(request)
    }
    func cancel(taskRequestWithIdentifier identifier: String) { cancelled.append(identifier) }
}
/// The placement rule itself is compiled from the maintained source. Only the
/// Objective-C helper that reads this app's own URL scheme is a double.
enum LCUtils {
    static var scheme: String? = "livecontainer"
    static func appUrlScheme() -> String? { scheme }
}
@MainActor class UIApplication {
    static let shared = UIApplication()
    static let openSettingsURLString = "app-settings:"
    var openedURLs: [URL] = []
    func open(_ url: URL) async -> Bool { openedURLs.append(url); return true }
}
enum UNAuthorizationStatus { case notDetermined, denied, authorized, provisional }
struct UNAuthorizationOptions: OptionSet {
    let rawValue: Int
    static let alert = Self(rawValue: 1); static let sound = Self(rawValue: 2)
}
struct UNNotificationSettings { var authorizationStatus: UNAuthorizationStatus = .authorized }
struct UNNotificationSound { static let `default` = Self() }
class UNMutableNotificationContent {
    var title = ""; var body = ""; var sound: UNNotificationSound?; var userInfo: [AnyHashable: Any] = [:]
    func mutableCopy() -> Any {
        let copy = UNMutableNotificationContent()
        copy.title = title; copy.body = body; copy.sound = sound; copy.userInfo = userInfo
        return copy
    }
}
class UNTimeIntervalNotificationTrigger { init(timeInterval: TimeInterval, repeats: Bool) {} }
public class UNNotificationRequest {
    let identifier: String; let content: UNMutableNotificationContent; let trigger: UNTimeIntervalNotificationTrigger?
    init(identifier: String, content: UNMutableNotificationContent, trigger: UNTimeIntervalNotificationTrigger?) { self.identifier = identifier; self.content = content; self.trigger = trigger }
}
@MainActor class UNUserNotificationCenter {
    static let shared = UNUserNotificationCenter()
    static func current() -> UNUserNotificationCenter { shared }
    var requests: [UNNotificationRequest] = []
    var settings = UNNotificationSettings()
    var onAdd: (@MainActor (UNNotificationRequest) -> Void)?
    func notificationSettings() async -> UNNotificationSettings { settings }
    func requestAuthorization(options: UNAuthorizationOptions) async throws -> Bool { true }
    func getNotificationSettings(_ completion: (UNNotificationSettings) -> Void) { completion(UNNotificationSettings()) }
    func add(_ request: UNNotificationRequest, withCompletionHandler completion: ((Error?) -> Void)? = nil) {
        requests.append(request)
        onAdd?(request)
        completion?(nil)
    }
    var removed: [String] = []
    func removePendingNotificationRequests(withIdentifiers identifiers: [String]) { removed += identifiers }
}
class FakeAppInfo { func bundlePath() -> String? { nil }; func bundleIdentifier() -> String { "test.guest" } }
struct FakeGuest { var appInfo = FakeAppInfo() }
class FakeModel { var apps: [FakeGuest] = []; var hiddenApps: [FakeGuest] = [] }
class DataManager { static let shared = DataManager(); var model = FakeModel() }
func checkCodeSignature(_ path: UnsafePointer<CChar>) -> Bool { true }
@MainActor
enum LiveContainerRefreshBridge {
    static var calls = 0
    static var fails = false
    // Synthetic producer observations, decoded and adjudicated by the real owner.
    static let renewedEvidence: [String: Any] = ["version": 1,
        "mutationDispatched": true, "installAcknowledged": true,
        "profileStore": "matched", "renewal": "extended", "certificate": "valid"]
    static var verificationEvidence: [String: Any]? = renewedEvidence
    static func successfulResult(_ bundleID: String) -> [String: Any] {
        var result: [String: Any] = ["bundle_id": bundleID, "success": true]
        if let verificationEvidence { result["verification"] = verificationEvidence }
        return result
    }
    static var incomplete = false
    static var uncertain = false
    static var resultFailure: CombinedFailure.Stage?
    static var resultRetryable: Bool?
    static var staleFailure = false
    static var malformedFailure = false
    static func refreshAllApps(runID: UUID) async throws {
        calls += 1
        if uncertain {
            LiveContainerAutoRefreshScheduler.defaults.set(runID.uuidString, forKey: "liveContainerAutoRefreshUncertainMutationRunID")
            throw NSError(domain: "test.refresh", code: 42, userInfo: [NSLocalizedDescriptionKey: "completion timed out"])
        }
        if fails { throw NSError(domain: "test.refresh", code: 42, userInfo: [NSLocalizedDescriptionKey: "transport failed"]) }
        let defaults = LiveContainerAutoRefreshScheduler.defaults
        if let stage = resultFailure {
            let run = defaults.string(forKey: "liveContainerAutoRefreshExpectedRunID")!
            var wire = CombinedFailure(operation: "refresh", stage: stage, id: staleFailure ? UUID().uuidString : run,
                underlying: NSError(domain: "DeviceGatewayError", code: 77), retryable: resultRetryable).wire
            if malformedFailure { wire["stage"] = "SECRET_TOKEN" }
            defaults.set(["version": 2, "schema": "LiveContainerRefreshManifestV2",
                          "run_id": run, "requested_ids": ["spotify"], "expected_ids": ["spotify"],
                          "skipped_ids": [], "results": [
                ["bundle_id": "spotify", "success": false, "failure": wire, "error": "SECRET_TOKEN private-server-response"] as [String: Any]]],
                forKey: "liveContainerAutoRefreshVerification")
            return
        }
        defaults.set(["version": 2, "schema": "LiveContainerRefreshManifestV2",
                      "run_id": defaults.string(forKey: "liveContainerAutoRefreshExpectedRunID") ?? "",
                      "requested_ids": incomplete ? ["spotify", "other"] : ["spotify"],
                      "expected_ids": incomplete ? ["spotify", "other"] : ["spotify"],
                      "skipped_ids": [],
                      "results": [successfulResult("spotify")]],
                     forKey: "liveContainerAutoRefreshVerification")
    }
}
@MainActor
enum LiveContainerAutoRefreshAlarmProvider {
    static var withdrawals = 0
    static func cancelIfAvailable() {}
    static func scheduleIfAvailable(deadline: Date) async {}
    static func withdrawInSecondaryContainer() { withdrawals += 1 }
}
