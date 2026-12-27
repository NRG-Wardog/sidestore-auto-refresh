
@MainActor
final class UIDevice {
    static let current = UIDevice()
    let systemVersion = "27.2"
}

@MainActor
final class V3ServiceBridge {
    static let shared = V3ServiceBridge()
    static let authSessionLifetime: TimeInterval = 600
    static func strictBool(_ value: Any?) -> Bool? { V3WireContract.strictBool(value) }
    static func strictInt(_ value: Any?) -> Int? { V3WireContract.strictInt(value) }
    static func authSnapshot(_ value: [String: Any]) -> V3AuthServiceSnapshot? { V3WireContract.authSnapshot(value) }
    var snapshot: [String: Any] = [:]
    var starts: [[String: Any]] = []
    var terminalState = "authenticatedProvisioningIncomplete"
    var signInReport: [String: Any]?
    // What a sign-in that starts now ends with.
    var ending: [String: Any] = [:]
    private var endings: [String: [String: Any]] = [:]
    func reconcileAuthSessionOwnership(sessionID: String, authenticationActive: Bool) {}
    func confirmAuthSessionUnavailable(sessionID: String) {}
    func request(operation: String, target: String = "", payload: [String: Any] = [:],
                 requestDeadline: Date? = nil) async throws -> [String: Any] {
        var envelope: [String: Any] = ["version": 1, "id": UUID().uuidString,
            "operation": operation, "target": target, "deadline": Date().addingTimeInterval(20)]
        if !payload.isEmpty { envelope["payload"] = payload }
        precondition(V3WireContract.encodeRequest(envelope) != nil, "real host request failed wire schema: \(operation)")
        let reply: [String: Any]
        switch operation {
        case "snapshot": reply = snapshot
        case "authBegin":
            starts.append(payload); endings[target] = ending
            reply = ["session": target, "state": "working", "revision": 0]
        case "authPoll", "authCancel":
            reply = ["session": target, "state": terminalState, "authenticated": true,
                "resumable": false, "revision": 1, "message": "Provisioning was deferred."]
                .merging(signInReport.map { ["signInReport": $0] } ?? [:]) { $1 }.merging(endings[target] ?? [:]) { $1 }
        default: fatalError("Unexpected IO: \(operation)")
        }
        let bytes = try PropertyListSerialization.data(fromPropertyList: reply, format: .binary, options: 0)
        return try PropertyListSerialization.propertyList(from: bytes, format: nil) as! [String: Any]
    }
}

@MainActor
final class Button {
    static var captured: [Button] = []
    let title: String
    let action: () -> Void
    var isDisabled = false
    init(_ title: String, action: @escaping () -> Void) {
        self.title = title; self.action = action
        Self.captured.append(self)
    }
    @discardableResult func disabled(_ value: Bool) -> Button { isDisabled = value; return self }
    static func render(auth: V3AuthStore) -> [Button] {
        captured = []
        let recovery = auth.provisioningRecoveryActions
        __PRODUCTION_BUTTON_BRANCH__
        return captured
    }
}

@main
struct RecoveryStoreHarness {
    @MainActor static func main() async throws {
        let bridge = V3ServiceBridge.shared
        bridge.snapshot = ["authenticated": true, "credentialRoutePresent": true,
            "provisioningIncomplete": true, "provisioningRetryAvailable": false,
            "provisioningReauthenticationAvailable": true, "authenticationActive": false,
            "identityStable": true, "identityStamp": "service-A:1", "team": "Saved team",
            "provisioningState": "unknown", "accountRecoveryProtocol": 1]
        let oldPeer = V3AuthStore()
        bridge.snapshot.removeValue(forKey: "accountRecoveryProtocol")
        let oldPeerRead = await oldPeer.reconcile(force: true)
        precondition(oldPeerRead && Button.render(auth: oldPeer).isEmpty,
            "old peer must never receive a new recovery payload")
        bridge.snapshot["accountRecoveryProtocol"] = 1
        let store = V3AuthStore()
        let first = await store.reconcile(force: true)
        precondition(first && store.isSignedIn && store.hasProvisioningProblem)
        precondition(store.state == "authenticatedProvisioningIncomplete")
        precondition(Button.render(auth: store).count == 1)
        // Local Finish Later never erases the authoritative account warning.
        store.finishProvisioningLater()
        precondition(store.provisioningFinishedLater && store.hasProvisioningProblem)
        precondition(Button.render(auth: store).count == 1)
        let reloaded = await store.reconcile(force: true)
        precondition(reloaded && store.hasProvisioningProblem && !store.provisioningFinishedLater)
        // Real UI closure -> real store start -> real request producer.
        let button = Button.render(auth: store)[0]
        precondition(!button.isDisabled)
        bridge.signInReport = ["version": 1, "step": 5, "seconds": 3]
        button.action(); button.action()
        for _ in 0..<100 where bridge.starts.isEmpty { await Task.yield() }
        precondition(bridge.starts.count == 1, "double tap dispatched two sign-ins")
        precondition(bridge.starts[0]["provisioningLogin"] as? Bool == true)
        precondition(store.isSignedIn, "reauthentication erased the saved signed-in fact")
        // Server Finish Later is a terminal reply, distinct from local dismissal.
        try await Task.sleep(nanoseconds: 1_200_000_000)
        precondition(store.hasProvisioningProblem && !store.provisioningFinishedLater)
        // The service's report reaches the store. What a person copies starts with it, and the
        // technical details follow unchanged; without a report they are all there is.
        let failure: [String: Any] = ["stage": "authentication", "kind": "anisetteIdentityRefused", "retryable": false]
        let details = V3AuthStore.failureDetails(from: failure), copied = store.diagnostics(for: failure)
        precondition(store.signInReport?.step == .finishing && !details.isEmpty)
        precondition(copied.hasPrefix("SIGN-IN REPORT\n") && copied.contains("\nTime: 3 seconds\n") && copied.contains(", iOS 27.2\n"), copied)
        precondition(copied.hasSuffix("\n\nTECHNICAL DETAILS\n" + details), copied)
        precondition(oldPeer.signInReport == nil && oldPeer.diagnostics(for: failure) == details)
        bridge.signInReport = nil
        let afterTerminal = await store.reconcile(force: true)
        precondition(afterTerminal && Button.render(auth: store).count == 1)
        let fresh = V3AuthStore()
        let reopened = await fresh.reconcile(force: true)
        precondition(reopened && fresh.hasProvisioningProblem && Button.render(auth: fresh).count == 1)
        // Another owner and a durable recovery hold each remove the live action.
        bridge.snapshot["authenticationActive"] = true
        bridge.snapshot["authenticationSessionID"] = UUID().uuidString
        bridge.snapshot["provisioningReauthenticationAvailable"] = false
        let other = await fresh.reconcile(force: true)
        precondition(other && Button.render(auth: fresh).isEmpty)
        bridge.snapshot["authenticationActive"] = false
        bridge.snapshot.removeValue(forKey: "authenticationSessionID")
        bridge.snapshot["provisioningRecoveryRequiresReconciliation"] = true
        let blocked = await fresh.reconcile(force: true)
        precondition(blocked && !fresh.canBegin && Button.render(auth: fresh).isEmpty)
        // Account change/new identity does not inherit the old dismissal.
        bridge.snapshot["provisioningRecoveryRequiresReconciliation"] = false
        bridge.snapshot["provisioningReauthenticationAvailable"] = true
        bridge.snapshot["identityStamp"] = "service-A:2"
        let changed = await fresh.reconcile(force: true)
        precondition(changed && fresh.hasProvisioningProblem && Button.render(auth: fresh).count == 1)
        // The next sign-in starts without the report of the last one.
        precondition(store.signInReport != nil)
        Button.render(auth: store)[0].action()
        precondition(store.state == "working" && store.signInReport == nil)
        try await wayOut()
        print("V3_AUTH_RECOVERY_STORE_PASS")
    }

    // What was asked last, and what came of it, decides what the page offers after a failed sign-in.
    @MainActor static func wayOut() async throws {
        typealias Asked = [(provider: String, outcome: String)]
        let bridge = V3ServiceBridge.shared
        for _ in 0..<100 { await Task.yield() }  // The sign-in from before goes out first.
        bridge.signInReport = ["version": 1, "step": 2, "seconds": 3]
        for key in ["authenticated", "credentialRoutePresent", "provisioningIncomplete", "provisioningReauthenticationAvailable"] {
            bridge.snapshot[key] = false
        }
        func signIn(_ store: V3AuthStore) async {
            let starts = bridge.starts.count
            precondition(store.canBegin)
            store.begin()
            for _ in 0..<100 where bridge.starts.count == starts { await Task.yield() }
            // The ordinary sign-in: it names no provider.
            precondition(bridge.starts.count == starts + 1 && Set(bridge.starts[starts].keys) == ["session", "sessionDeadline"])
        }
        func attempt(_ kind: String, _ asked: Asked, _ retryable: Bool? = nil) async -> (store: V3AuthStore, failure: [String: Any], asked: Asked) {
            var failure: [String: Any] = ["stage": "authentication", "kind": kind]
            failure["retryable"] = retryable
            bridge.ending = ["state": "failed", "authenticated": false, "failure": failure,
                             "diagnosticProviderResults": asked.map { ["provider": $0.provider, "outcome": $0.outcome] }]
            let store = V3AuthStore()
            await signIn(store)
            return (store, failure, asked)
        }
        // On-Device or a configured server was asked last, and what it gave Apple did not work.
        let named = [await attempt("anisetteIdentityNotAccepted", [("onDevice", "providerRejectedInit")]),
                     await attempt("anisetteIdentityRefused", [("remoteMac", "stopped"), ("onDevice", "providerRejectedInit")]),
                     await attempt("anisette", [("remoteServer", "providerUnavailable")]),
                     await attempt("anisetteFailure", [("onDevice", "providerUnavailable")])]
        // Remote Mac itself, an answer about the account, and a failure that must not be tried again.
        let own = [await attempt("anisetteIdentityNotAccepted", []),
                   await attempt("anisetteIdentityNotAccepted", [("onDevice", "providerRejectedInit"), ("remoteMac", "stopped")]),
                   await attempt("invalidCredentials", [("onDevice", "stopped")]),
                   await attempt("unknown", [("onDevice", "stopped")]),
                   await attempt("anisetteIdentityNotAccepted", [("onDevice", "providerRejectedInit")], false)]
        for _ in 0..<100 where (named + own).contains(where: { $0.store.state != "failed" }) { try await Task.sleep(nanoseconds: 100_000_000) }
        let started = bridge.starts.count, remoteMac = "Use Remote Mac, the app's normal way to sign in. The app asks for your password again. You do not need to reset anything."
        for (store, failure, asked) in named {
            precondition(store.state == "failed" && store.diagnosticProviderResults.count == asked.count)
            precondition(store.terminalFailureAction == .beginNewSignIn(title: "Sign In with Remote Mac") && store.terminalFailureGuidance == remoteMac)
            precondition(store.diagnostics(for: failure).contains("\nWhat to do: " + remoteMac + "\n"))
        }
        for (store, failure, asked) in own {
            let kind = failure["kind"] as? String, retryable = failure["retryable"] as? Bool
            precondition(store.state == "failed" && store.diagnosticProviderResults.count == asked.count)
            precondition(store.terminalFailureAction == V3AuthTerminalFailureActionPolicy.resolve(kind: kind, retryable: retryable) &&
                         store.terminalFailureGuidance == V3AuthTerminalFailureActionPolicy.guidance(kind: kind, retryable: retryable))
            precondition((store.terminalFailureAction == .blocked) == (retryable == false) && !store.diagnostics(for: failure).contains("Use Remote Mac"))
        }
        // Nobody is signed in with Remote Mac without asking for it: only the button starts that.
        try await Task.sleep(nanoseconds: 300_000_000)
        precondition(bridge.starts.count == started)
        await signIn(named[0].store)
    }
}
