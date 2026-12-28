import Foundation

@main
struct InstallVPNRecoveryHarness {
    static let session = "11111111-1111-1111-1111-111111111111"
    static let notDispatched = "v1|o=pipeline|b=unknown|a=no|d=no|k=no|v=unknown|r=notRequired|x=reloadStatus"
    static let dispatched = "v1|o=pipeline|b=installationDispatch|a=yes|d=yes|k=no|v=unknown|r=blocked|x=reconcileDevice"

    static func failure(operation: String = "install", kind: String = "noVPN", reason: String? = "vpnUnavailable",
                        step: CombinedFailure.SourceStep = .refreshReadiness, retryable: Bool? = nil,
                        evidence: String? = notDispatched) -> CombinedFailure {
        var context = ["refresh_failure_kind": kind]
        context["refresh_readiness_reason"] = reason
        let source = CombinedFailure(operation: operation, stage: .command, code: .failed, id: session,
            retryable: retryable, sourceStep: step, signingContext: context,
            installContext: evidence.map { V3InstallEvidence(encoded: $0)! })
        // The host only ever sees the encoded service reply.
        let data = try! PropertyListSerialization.data(fromPropertyList: source.wire, format: .binary, options: 0)
        let wire = try! PropertyListSerialization.propertyList(from: data, format: nil) as! [String: Any]
        return CombinedFailure.decode(wire, expectedID: session)!
    }

    static func permits(_ failure: CombinedFailure = failure(), request: String = "installSharedIPA",
                        session: String = session, settled: Bool? = true, unknown: Bool = false,
                        attempted: Bool = false, cancelled: Bool = false, refresh: String? = nil) -> Bool {
        LiveContainerVPNInstallRecoveryPolicy.permitsRecovery(failure: failure, requestOperation: request,
            sessionID: session, backendSettled: settled, outcomeUnknown: unknown,
            activationAlreadyAttempted: attempted, cancellationRequested: cancelled, activeRefreshRunID: refresh)
    }

    /// How one refresh with one hand-off to LocalDevVPN ends when that hand-off fails.
    @MainActor static func ending(_ handOff: Error) async -> (runs: Int, error: Error?) {
        var runs = 0
        do {
            try await LiveContainerVPNRefreshRecoveryPolicy.run(
                attempt: { runs += 1; throw failure(operation: "refresh", evidence: nil) }, mayRecover: { _ in true },
                activate: { throw handOff }, settle: {}, prepareRetry: {})
        } catch { return (runs, error) }
        return (runs, nil)
    }

    @MainActor static func handOffs() async {
        // LocalDevVPN did not open: what stopped the refresh is still the reason, and it says what to do.
        let notOpened = await ending(NSError(domain: "LiveContainerRefresh.Network", code: 3))
        precondition(notOpened.runs == 1 && (notOpened.error as? CombinedFailure)?.signingContext["refresh_failure_kind"] == "noVPN")
        // Any other end of the hand-off says more than the first failure does.
        for (domain, code) in [("LiveContainerRefresh.Network", 1), ("LiveContainerRefresh.Network", 2),
                               ("LiveContainerRefresh.Network", 4), ("other", 3)] {
            let ended = await ending(NSError(domain: domain, code: code))
            let native = ended.error.map { $0 as NSError }
            precondition(ended.runs == 1 && native?.domain == domain && native?.code == code, "\(domain) \(code)")
        }
        let cancelled = await ending(CancellationError())
        precondition(cancelled.runs == 1 && cancelled.error is CancellationError)
    }

    static func main() async {
        await handOffs()
        // The three readiness observations that a connected VPN can resolve.
        precondition(permits())
        precondition(permits(failure(kind: "invalidVPN", reason: "peerProbeFailed")))
        precondition(permits(failure(kind: "noDevice", reason: "peerAddressUnavailable")))
        precondition(permits(failure(operation: "update"), request: "update"))
        precondition(permits(refresh: ""))
        for request in ["install", "installURL"] { precondition(permits(request: request)) }

        // Every other device error stays a plain failure.
        precondition(!permits(failure(kind: "noDevice", reason: nil)))
        precondition(!permits(failure(kind: "invalidPairingFile", reason: nil)))
        precondition(!permits(failure(kind: "noVPN", reason: "peerProbeFailed")))
        precondition(!permits(failure(step: .certificateValidation)))
        precondition(!permits(failure(retryable: false)))
        // Never after a possible mutation, twice, against the user, or mid-refresh.
        precondition(!permits(failure(evidence: dispatched)))
        precondition(!permits(failure(evidence: nil)))
        precondition(!permits(settled: false) && !permits(settled: nil) && !permits(unknown: true))
        precondition(!permits(attempted: true) && !permits(cancelled: true))
        precondition(!permits(refresh: "22222222-2222-2222-2222-222222222222"))
        precondition(!permits(session: "22222222-2222-2222-2222-222222222222"))
        for request in ["legacyReplacement", "delete", "remove", "refreshApp", "restore"] {
            precondition(!permits(request: request))
        }
        // The reason stays out of operations that do not own this recovery.
        precondition(failure(operation: "delete", evidence: nil).signingContext["refresh_readiness_reason"] == nil)

        // If the VPN step does not help, the screen says why and offers Retry.
        let details = V3OperationFailureDetails(failure())
        precondition(details.whatHappened.hasPrefix(
            "SideStore could not find a usable local VPN connection, so the installation did not start."))
        precondition(details.recommendedAction == "LocalDevVPN is not connected. Turn it on, then try again.")
        precondition(details.retryDisposition == .allowed && details.recoveryDestination == "connection")
        // The failure kind alone does not prove that the VPN stopped the install.
        for kind in ["noVPN", "invalidVPN"] {
            precondition(!failure(kind: kind, reason: nil).message.contains("local VPN connection"))
        }
        precondition(V3OperationFailureDetails(failure(evidence: dispatched)).retryDisposition == .blocked)
        precondition(V3OperationFailureDetails(failure(retryable: false)).retryDisposition == .blocked)
        print("V3_INSTALL_VPN_RECOVERY_PASS")
    }
}
