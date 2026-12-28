import Foundation

// The operation screen of the app without its layout. SCREEN CODE below is the app's own source.
// Its answers are built by the code of the service; only the way between the two is a stand-in.
@propertyWrapper struct State<Value> {
    private final class Box { var value: Value; init(_ value: Value) { self.value = value } }
    private let box: Box
    init(wrappedValue: Value) { box = Box(wrappedValue) }
    var wrappedValue: Value { get { box.value } nonmutating set { box.value = newValue } }
}
extension State where Value: ExpressibleByNilLiteral { init() { self.init(wrappedValue: nil) } }

@MainActor final class V3ServiceBridge {
    static let shared = V3ServiceBridge()
    nonisolated static func strictBool(_ value: Any?) -> Bool? { V3WireContract.strictBool(value) }
    struct NoAnswer: Error {}
    /// What the service answers about the operation, one after the other; the last one stays.
    /// None: it was started again meanwhile and does not know the operation any more.
    var answers: [[String: Any]] = []
    /// The device check releases this record once.
    var journal: String?
    var reachable = true
    /// The answer to the start gets lost.
    var startIsAnswered = true
    var asked: [String] = [], retired: [String] = []

    func request(operation: String, target: String = "", payload: [String: Any]? = nil) async throws -> [String: Any] {
        asked.append(operation)
        guard reachable else { throw NoAnswer() }
        switch operation {
        case "opRecoveryPrepare":
            journal = payload?["session"] as? String
            return ["session": journal!, "phase": "prepared"]
        case "opStart":
            guard startIsAnswered else { throw NoAnswer() }
            return ["session": journal!, "state": "working"]
        case "opRecoveryReconcile":
            guard payload?["userConfirmed"] as? Bool == true, journal == target else { throw NoAnswer() }
            journal = nil
            return ["session": target, "reconciled": true]
        case "opPoll", "opCancel":
            guard var reply = answers.first else { throw NoAnswer() }
            if answers.count > 1 { answers.removeFirst() }
            reply["session"] = target
            return reply
        default: preconditionFailure("\(operation) does more than look")
        }
    }
    func retireReconciledOperationService(sessionID: String) { retired.append(sessionID) }
    func hasUncertainOperationSession(_ sessionID: String) -> Bool { journal == sessionID }
    func forgetSettledOperationSession(_ sessionID: String) {}
    func acknowledgeDirectRecoveryAfterSuccess(_ reply: [String: Any], operation: String) async -> Bool { true }
}

@MainActor final class V3SideStoreStatusStore {
    var signInPresented = false, operationRecoveryDestination: String?, error = ""
    var outcomes: [String] = [], cleaned: [String] = []
    func reload() {}
    func installBackendStartRequested(attemptID: UUID?, operationID: UUID, sessionID: String) {}
    func installBackendStarted(attemptID: UUID?, operationID: UUID, sessionID: String) {}
    func prepareInstallRetry(attemptID: UUID?) {}
    func installTerminal(attemptID: UUID?, operationID: UUID, outcome: String) { outcomes.append(outcome) }
    func resetInstallUI(attemptID: UUID, outcome: String, preserveRecoveryDestination: Bool = false) -> String? { "file" }
    func cleanupStagedIPA(_ token: String, allowLocalFallback: Bool) async -> Bool { cleaned.append(token); return true }
}

enum V3VPNApp { static let isInstalled = true, isConnected = true }
enum LiveContainerAutoRefreshScheduler { static let defaults = UserDefaults.standard, activeRunKey = "none" }
@MainActor enum LiveContainerNetworkPreflight {
    static func enableInForeground(runID: String, resumesRefresh: Bool) async throws { preconditionFailure("no VPN problem here") }
    static func settleAfterActivation(ownsRun: @MainActor () -> Bool) async throws { preconditionFailure("no VPN problem here") }
}

// SCREEN CODE

extension V3OperationSheet {
    /// The word next to "Status" and the button at the top; the test compares both with the layout.
    var shownStatus: String { reconciling ? "Checking result..." : unconfirmedResult ?? statusText }
    var topButton: String { isRunning ? "Cancel" : completionAwaitingSettlement ? "Reconcile" : "Done" }
    var texts: [String] { [message, whatToDo] }
    var id: String { attempt.sessionID ?? attempt.generation.uuidString }

    /// Starts the operation the way the screen does and waits until the service answered.
    func run() async {
        V3ServiceBridge.shared.asked = []
        V3ServiceBridge.shared.retired = []
        start()
        await wait { !isRunning }
    }
    /// The operation ends with this reply.
    func ends(_ answer: (String) -> [String: Any]) {
        let generation = attempt.begin(), reply = answer(id)
        V3ServiceBridge.shared.journal = id
        V3ServiceBridge.shared.answers = [reply]
        V3ServiceBridge.shared.asked = []
        V3ServiceBridge.shared.retired = []
        apply(reply, generation: generation, sessionID: id)
    }
    /// "I checked; restart SideStore".
    func check() async {
        let asked = V3ServiceBridge.shared.asked.count
        confirmUncertainOperationAfterDeviceCheck()
        await wait { V3ServiceBridge.shared.asked.count >= asked + 2 && !reconciling }
        precondition(V3ServiceBridge.shared.asked.dropFirst(asked).elementsEqual(["opRecoveryReconcile", "opPoll"]))
    }
    func done() async {
        precondition(topButton == "Done", topButton)
        acknowledgeAndDismiss()
        await wait { closed.value }
    }
    func wait(_ until: () -> Bool) async {
        for _ in 0..<5000 {
            if until() { return }
            try? await Task.sleep(nanoseconds: 1_000_000)
        }
        preconditionFailure("stuck: \(shownStatus) / \(texts) / \(topButton)")
    }
    func expectClosed(_ name: String, status expected: String) {
        precondition(shownStatus == expected, "\(name): \(shownStatus)")
        precondition(topButton == "Done" && !showsReconciliationAction, "\(name): no way out of this screen")
        precondition(message.hasPrefix("You checked this device, so this attempt is closed."), "\(name): \(message)")
        // Then the reason that SideStore gave, or that it gave none. It is said once.
        let reason = failureContext.currentFailure == nil ? "SideStore could not confirm the result itself." : failureContext.whatHappened
        precondition(message.contains("\n" + reason) && message.components(separatedBy: " could not confirm ").count <= 2, "\(name): \(message)")
        precondition(whatToDo == "Tap Done. If the app is missing or does not open, start again.", "\(name): \(whatToDo)")
        for claim in ["was installed", "was updated", "was renewed", "successfully"] {
            precondition(!message.contains(claim), "\(name): \(message)")
        }
        // Closed, but neither done nor repeated.
        precondition(!retryAllowed && !resultConfirmed && steps?.steps == nil, name)
        precondition(V3ServiceBridge.shared.retired == [id], "\(name): the bridge still refuses every operation")
    }
    func expectLocked(_ name: String, _ text: String) {
        precondition(topButton == "Reconcile" && !retryAllowed, "\(name): \(topButton)")
        precondition(whatToDo.hasPrefix(text), "\(name): \(whatToDo)")
        precondition(V3ServiceBridge.shared.retired.isEmpty, "\(name): work may still go on")
    }
}

@MainActor final class Flag { var value = false }

@main @MainActor struct DeviceCheckHarness {
    static let refused = "v1|o=pipeline|b=installationDispatch|a=yes|d=yes|k=no|v=unknown|r=blocked|x=reconcileDevice"
    static let unanswered: [String: Any] = ["version": 1, "mutationDispatched": true, "installAcknowledged": false,
                                            "profileStore": "unavailable", "renewal": "unknown", "certificate": "unknown"]
    static var shown: [String] = []

    static func screen(_ operation: String = "install", recovering: String? = nil) -> V3OperationSheet {
        let closed = Flag()
        return V3OperationSheet(displayLocale: Locale(identifier: "en"), status: V3SideStoreStatusStore(),
            dismiss: { precondition(!closed.value); closed.value = true }, closed: closed,
            request: V3OperationRequest(operation: operation, target: "", title: "Install Example",
                                        installAttemptID: UUID(), recoverySessionID: recovering))
    }
    /// As the service answers when the phone was asked to install the app and gave no good answer.
    static func reply(_ operation: String, _ state: String, id: String,
                      settled: Bool = true, evidence: [String: Any]? = nil) -> [String: Any] {
        var end: [String: Any] = ["state": state]
        if state == "failed" {
            end["failure"] = CombinedFailure(operation: operation, stage: .installation, code: .failed, id: id,
                retryable: false, installContext: V3InstallEvidence(encoded: refused)!).wire
        }
        let terminal = V3OperationTerminalResponse()
        terminal.finishOrResolve(V3DirectInstallEvidencePolicy.applying(end, kind: operation,
            observations: [evidence ?? unanswered], operationStarted: true), backendSettled: settled)
        return terminal.reply(sessionID: id, backendSettled: settled)!
    }

    static func main() async {
        let bridge = V3ServiceBridge.shared
        // The phone refuses the app at the last step, gives no answer, or the installation is cancelled
        // too late. SideStore keeps answering "unknown", so only the person can close this.
        for operation in ["install", "installURL", "installSharedIPA", "update", "refreshApp"] {
            for state in ["failed", "completed", "cancelled"] {
                let name = operation + " " + state, sheet = screen(operation)
                sheet.ends { reply(operation, state, id: $0) }
                sheet.expectLocked(name, "Check on the Home Screen whether the app is there and opens. Then tap Reconcile")
                let status = sheet.shownStatus
                precondition(status == (operation == "refreshApp" ? "Renewal not confirmed" : "Result not confirmed"), "\(name): \(status)")
                shown += sheet.texts
                let reason = sheet.failureContext.currentFailure?.whatHappened
                precondition(state != "failed" || sheet.failureContext.currentFailure?.requiresReconciliation == true, name)
                await sheet.check()
                sheet.expectClosed(name, status: status)
                // The reason of the failure stays readable.
                precondition((reason != nil) == (state == "failed"), name)
                if let reason { precondition(sheet.message.hasSuffix("\n" + reason), "\(name): \(sheet.message)") }
                shown += sheet.texts
                // An answer that was still on its way does not open the question again.
                sheet.apply(reply(operation, state, id: sheet.id), generation: sheet.attempt.generation, sessionID: sheet.id)
                sheet.expectClosed(name + " later", status: status)
                await sheet.done()
                precondition(!bridge.asked.contains("opCancel") && sheet.status.outcomes.last == "unknown", name)
                precondition(sheet.status.cleaned == (operation == "installSharedIPA" ? ["file"] : []), name)
            }
        }
        // While SideStore still works, the check does not free anything. It does so later on, also when
        // the first check was the one that SideStore accepted.
        let busy = screen()
        for state in ["completed", "cancelled", "failed"] {
            busy.ends { reply("install", state, id: $0, settled: false) }
            busy.expectLocked("busy " + state, "SideStore has not finished this yet.")
            shown += busy.texts
        }
        await busy.check()
        busy.expectLocked("busy", "SideStore is still working on this.")
        shown += busy.texts
        bridge.answers = [reply("install", "failed", id: busy.id)]
        await busy.check()
        busy.expectClosed("busy, then settled", status: "Result not confirmed")
        await busy.done()
        // Cancelled during the installation, and SideStore cannot say yet whether that stopped it.
        let stopped = screen()
        bridge.answers = [["state": "cancelling", "backendSettled": false]]
        stopped.start()
        await stopped.wait { stopped.attempt.sessionID != nil }
        bridge.retired = []
        stopped.cancelAttempt()
        await stopped.wait { !stopped.isRunning && !stopped.isTransitioning }
        stopped.expectLocked("cancelled", "SideStore has not finished this yet.")
        precondition(stopped.shownStatus == "Checking result...", stopped.shownStatus)
        shown += stopped.texts
        bridge.answers = [reply("install", "cancelled", id: stopped.id)]
        await stopped.check()
        stopped.expectClosed("cancelled, then settled", status: "Result not confirmed")
        precondition(stopped.status.outcomes.last == "unknown")
        shown += stopped.texts
        await stopped.done()
        // Cancelled before SideStore had begun, or after that but before anything was sent to the phone.
        // Only then there is a Retry button, and only then the text may name it.
        for begun in [false, true] {
            let early = screen()
            bridge.answers = [["state": "working", "backendSettled": false]]
            early.start()
            await early.wait { early.attempt.sessionID != nil }
            var end: [String: Any] = ["state": "cancelled", "stopConfirmed": true]
            if begun {
                let nothingSent: [String: Any] = ["version": 1, "mutationDispatched": false, "installAcknowledged": false,
                                                  "profileStore": "unavailable", "renewal": "unknown", "certificate": "unknown"]
                end = V3DirectInstallEvidencePolicy.applying(end, kind: "install", observations: [nothingSent], operationStarted: true)
            }
            end["backendSettled"] = true
            early.cancelAttempt()
            bridge.answers = [end]
            await early.wait { !early.isRunning && !early.isTransitioning }
            precondition(early.shownStatus == "Cancelled" && early.message == "The operation was cancelled.", "\(early.texts)")
            precondition(early.topButton == "Done" && early.retryAllowed == begun, "\(begun): \(early.topButton)")
            precondition(early.whatToDo.contains("Retry") == begun && !early.whatToDo.isEmpty, early.whatToDo)
            shown += early.texts
            await early.done()
        }
        // No answer to the start. It may have begun all the same, and the check names that attempt.
        for begun in [false, true] {
            let lost = screen()
            bridge.startIsAnswered = false
            bridge.answers = begun ? [["state": "working", "backendSettled": false]] : []
            await lost.run()
            lost.expectLocked("no answer to the start", "Check on the Home Screen whether the app is there and opens.")
            shown += lost.texts
            await lost.check()
            if begun {
                lost.expectLocked("it had begun", "SideStore is still working on this.")
                bridge.answers = [reply("install", "failed", id: lost.id)]
                await lost.check()
            }
            lost.expectClosed("no answer to the start", status: "Result not confirmed")
            shown += lost.texts
            await lost.done()
        }
        bridge.startIsAnswered = true
        // Without any attempt there is nothing to ask SideStore about, and the check alone closes it.
        let nothing = screen()
        bridge.asked = []
        bridge.retired = []
        (nothing.state, nothing.needsDeviceConfirmation) = ("failed", true)
        precondition(nothing.topButton == "Reconcile")
        nothing.confirmUncertainOperationAfterDeviceCheck()
        precondition(nothing.shownStatus == "Result not confirmed" && nothing.message.hasPrefix("You checked this device,"), nothing.message)
        precondition(bridge.asked.isEmpty && bridge.retired.isEmpty)
        shown += nothing.texts
        await nothing.done()
        // SideStore was started again and does not know the operation any more.
        let gone = screen()
        gone.ends { reply("install", "failed", id: $0) }
        bridge.answers = []
        await gone.check()
        gone.expectClosed("started again", status: "Result not confirmed")
        await gone.done()
        // Without an accepted check nothing is freed, whatever the reason.
        let silent = screen()
        silent.ends { reply("install", "completed", id: $0) }
        bridge.reachable = false
        await silent.check()
        silent.expectLocked("no answer", "SideStore could not close this attempt yet.")
        shown += silent.texts
        bridge.reachable = true
        bridge.journal = nil
        await silent.check()
        silent.expectLocked("not accepted", "SideStore could not close this attempt yet.")
        // The whole way, as the screen itself goes it: the connection ends during the installation.
        // What the service knows afterwards counts, and only a failure allows another attempt.
        var good = unanswered
        good.merge(["installAcknowledged": true, "profileStore": "matched", "renewal": "extended", "certificate": "valid"]) { $1 }
        for (answer, status, text) in [
            (nil, "Result not confirmed", "You checked this device, so this attempt is closed."),
            (reply("install", "completed", id: "", evidence: good), "Completed", "The app was installed."),
            (["state": "completed", "backendSettled": true], "Result not confirmed", "The installation finished, but SideStore could not confirm"),
            (["state": "failed", "backendSettled": true], "Failed", "The operation ended without completing.")
        ] as [([String: Any]?, String, String)] {
            let lost = screen()
            bridge.answers = []
            await lost.run()
            lost.expectLocked("connection lost", "Check on the Home Screen whether the app is there and opens.")
            precondition(lost.shownStatus == "Result not confirmed", lost.shownStatus)
            shown += lost.texts
            bridge.answers = answer.map { [$0] } ?? []
            await lost.check()
            precondition(lost.shownStatus == status && lost.message.hasPrefix(text), "\(lost.shownStatus) \(lost.message)")
            precondition(lost.topButton == "Done" && lost.retryAllowed == (status == "Failed"), text)
            precondition(bridge.retired == [lost.id] && !bridge.asked.contains("opCancel"), text)
            if answer == nil { lost.expectClosed(text, status: status) }
            shown += lost.texts
            await lost.done()
        }
        // The next attempt of the same screen starts with nothing checked.
        let again = screen()
        again.ends { reply("install", "failed", id: $0) }
        await again.check()
        again.startedGeneration = nil
        bridge.answers = [reply("install", "failed", id: again.id)]
        again.startAttempt(generation: again.attempt.begin())
        precondition(!again.deviceCheckAccepted && !again.deviceCheckConfirmedForCompletion)
        again.task?.cancel()

        let bundle = Bundle(path: CommandLine.arguments[1])!
        for language in V3AppLanguage.allCases {
            let missing = V3Localization.prose("not a text of this app", language: language, bundle: bundle)
            for text in Set(shown) where !text.isEmpty {
                let translated = V3Localization.prose(text, language: language, bundle: bundle)
                precondition(!translated.contains(missing), "\(language) \(text)")
                precondition(language == .english || translated != text, "\(language) \(text)")
            }
        }
        print("V3_DEVICE_CHECK PASS \(Set(shown).count)")
    }
}
