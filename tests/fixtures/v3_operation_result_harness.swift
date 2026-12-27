import Foundation

/// Everything the operation screen keeps about a finished operation. The code below is the app's own.
final class FinishedOperation {
    struct Request { let operation, title: String }
    struct Context { mutating func reset() {} }
    let request: Request
    var state = "working", connectingVPN = false, failureContext = Context()
    var terminalBackendSettled: Bool?, directRenewalOutcome: V3RefreshRenewalOutcome?
    var profileMutationObserved = false, resultConfirmed = false, needsDeviceConfirmation = false
    var deviceCheckConfirmedForCompletion = false, retryBlocked = false
    var message = "", whatToDo = "", technicalDetails = "", uncertainSessionID: String?, recoveryDestination: String?
    init(_ operation: String) { request = Request(operation: operation, title: "Install Example") }
    // SCREEN CODE
}

extension FinishedOperation {
    func received(_ reply: [String: Any]) {
        state = reply["state"] as! String
        applyCompletionSettlement(reply, sessionID: reply["session"] as! String)
    }
    var status: String { unconfirmedResult ?? (state == "completed" ? "Completed" : state) }
    var steps: String? { stepState }
}

// What a person reads after an install or a renewal, over the replies the service builds.
@main struct OperationResultHarness {
    static let installs = ["install", "installURL", "installSharedIPA", "update"]

    static func evidence(_ renewal: String, certificate: String = "valid", store: String = "matched",
                         acknowledged: Bool = true, reason: String? = nil) -> [String: Any] {
        var value: [String: Any] = ["version": 1, "mutationDispatched": true, "installAcknowledged": acknowledged,
                                    "profileStore": store, "renewal": renewal, "certificate": certificate]
        value["reason"] = reason
        return value
    }
    static func reply(_ operation: String, _ evidence: [[String: Any]], settled: Bool = true) -> [String: Any] {
        let terminal = V3OperationTerminalResponse()
        terminal.finishOrResolve(V3DirectInstallEvidencePolicy.applying(["state": "completed"], kind: operation,
            observations: evidence, operationStarted: true), backendSettled: settled)
        return terminal.reply(sessionID: "11111111-1111-1111-1111-111111111111", backendSettled: settled)!
    }
    static func finished(_ operation: String, _ evidence: [[String: Any]]) -> FinishedOperation {
        let screen = FinishedOperation(operation)
        screen.received(reply(operation, evidence))
        return screen
    }

    static func main() {
        for operation in installs {
            // A first install has no earlier expiration to compare with, and a good one is a success all the same.
            for (renewal, reason) in [("unknown", "baselineUnavailable"), ("extended", nil), ("unchanged", "expiryUnchanged")] {
                let screen = finished(operation, [evidence(renewal, reason: reason)])
                precondition(screen.status == "Completed" && screen.steps == "completed", "\(operation) \(renewal) \(screen.status)")
                precondition(screen.message == (operation == "update" ? "The app was updated." : "The app was installed."))
                precondition(screen.whatToDo.hasPrefix("You can open it from the Home Screen."))
                precondition(!screen.needsDeviceConfirmation && screen.technicalDetails.isEmpty)
            }
            // Finished, but this device did not show the result. It is never called installed or completed,
            // and the screen says in plain words which of three things is known.
            let notSeen = "The installation finished, but SideStore could not confirm the app's signature and expiration date."
            let different = "The installation finished, but the signature or expiration date on this device is not the expected one."
            let noAnswer = "SideStore sent the app to this device, but got no answer about the result."
            let unproven: [(String, String, [[String: Any]])] = [
                ("certificate not checked", notSeen, [evidence("unknown", certificate: "unknown", reason: "certificateUnknown")]),
                ("certificate not valid", different, [evidence("unknown", certificate: "invalid", reason: "certificateRevoked")]),
                ("profile not read", notSeen, [evidence("unknown", store: "unavailable", reason: "readbackUnavailable")]),
                ("other profile", different, [evidence("unknown", store: "mismatch", reason: "profileMismatch")]),
                ("shorter than before", different, [evidence("shortened", reason: "expiryShortened")]),
                ("no answer to the installation", noAnswer, [evidence("unknown", store: "unavailable", acknowledged: false)]),
                ("nothing observed", notSeen, []), ("two answers", notSeen, [evidence("extended"), evidence("extended")])]
            for (name, words, observed) in unproven {
                let screen = finished(operation, observed)
                precondition(screen.message == words, "\(operation) \(name): \(screen.message)")
                // The next step is on the screen as well: look at the phone, or start the install again.
                precondition(screen.whatToDo == (screen.needsDeviceConfirmation ? V3DeviceCheck.first
                    : "Open the app from the Home Screen. If it does not open, install it again."), "\(operation) \(name): \(screen.whatToDo)")
                precondition(screen.status == "Result not confirmed" && screen.steps == nil, "\(operation) \(name) \(screen.status)")
                for claim in ["was installed", "was updated", "completed", "successfully"] {
                    precondition(!screen.message.contains(claim), "\(operation) \(name): \(screen.message)")
                }
                precondition(!screen.message.isEmpty && !screen.whatToDo.isEmpty, name)
                precondition(screen.technicalDetails.contains("result_evidence="), name)
            }
            // The answer about SideStore's own cleanup may come later. Until then nothing is ticked off.
            let early = FinishedOperation(operation)
            early.received(reply(operation, [evidence("unknown")], settled: false))
            precondition(early.steps == nil && early.needsDeviceConfirmation && early.whatToDo == V3DeviceCheck.waiting, operation)
            early.received(reply(operation, [evidence("unknown")]))
            precondition(early.status == "Completed" && early.steps == "completed" && !early.needsDeviceConfirmation, operation)
            // Proof that arrives later replaces the doubt.
            let late = FinishedOperation(operation)
            late.received(reply(operation, [], settled: false))
            precondition(late.status == "Result not confirmed" && late.steps == nil, operation)
            late.received(reply(operation, [evidence("unknown")]))
            precondition(late.status == "Completed" && late.steps == "completed", operation)
        }

        // The renewal of one app succeeds only with a later expiration date on this device.
        let renewed = finished("refreshApp", [evidence("extended")])
        precondition(renewed.status == "Completed" && renewed.steps == "completed" && renewed.technicalDetails.isEmpty)
        precondition(renewed.message == "The app was renewed, and this device has its new expiration date.")
        for (observed, status) in [([evidence("unchanged", reason: "expiryUnchanged")], "Installed; expiration unchanged"),
                                   ([evidence("unknown", reason: "baselineUnavailable")], "Renewal not confirmed"),
                                   ([evidence("extended", certificate: "unknown", reason: "certificateUnknown")], "Renewal not confirmed"),
                                   ([evidence("shortened", reason: "expiryShortened")], "Renewal not confirmed"), ([], "Renewal not confirmed")] {
            let screen = finished("refreshApp", observed)
            precondition(screen.status == status && screen.steps == nil, "\(status) \(screen.status)")
            precondition(!screen.message.contains("was renewed") && !screen.message.contains("successfully"), screen.message)
        }
        // Everything else keeps its own words.
        let backup = finished("backup", [])
        precondition(backup.status == "Completed" && backup.message == "Install Example completed successfully.")
        print("V3_OPERATION_RESULT PASS")
    }
}
