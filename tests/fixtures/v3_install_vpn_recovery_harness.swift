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

    static func main() {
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

        func advice(_ code: Int, domain: String = "LiveContainerRefresh.Network") -> String {
            LiveContainerVPNInstallRecoveryPolicy.advice(NSError(domain: domain, code: code))
        }
        precondition(advice(1).contains("Wi-Fi") && advice(3).contains("could not open LocalDevVPN"))
        precondition(advice(4).contains("did not return") && advice(2) == details.recommendedAction)
        precondition(advice(3, domain: "other") == details.recommendedAction)
        print("V3_INSTALL_VPN_RECOVERY_PASS")
    }
}
