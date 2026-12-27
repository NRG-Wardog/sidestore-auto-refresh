import Foundation

// Compiled with the pinned model. Every failure is encoded and decoded as the service sends it.
@main struct ConnectionGuideHarness {
    static let id = "11111111-1111-1111-1111-111111111111"
    static let untouched = "v1|o=pipeline|b=unknown|a=no|d=no|k=no|v=unknown|r=notRequired|x=reloadStatus"
    static let dispatched = "v1|o=pipeline|b=installationDispatch|a=yes|d=yes|k=no|v=unknown|r=blocked|x=reconcileDevice"

    static func received(_ source: CombinedFailure) -> CombinedFailure {
        let data = try! PropertyListSerialization.data(fromPropertyList: source.wire, format: .binary, options: 0)
        let wire = try! PropertyListSerialization.propertyList(from: data, format: nil) as! [String: Any]
        return CombinedFailure.decode(wire, expectedID: id)!
    }
    static func readiness(_ kind: String, _ reason: String? = nil, operation: String = "install",
                          step: CombinedFailure.SourceStep = .refreshReadiness, retryable: Bool? = nil,
                          evidence: String? = untouched) -> CombinedFailure {
        var context = ["refresh_failure_kind": kind]
        context["refresh_readiness_reason"] = reason
        let failure = received(CombinedFailure(operation: operation, stage: .command, code: .failed, id: id,
            retryable: retryable, sourceStep: step, signingContext: context,
            installContext: evidence.map { V3InstallEvidence(encoded: $0)! }))
        precondition(failure.signingContext["refresh_failure_kind"] == kind, "lost on the way: \(kind)")
        return failure
    }
    static func stopped(_ step: CombinedFailure.SourceStep?, boundary: String = "unknown") -> CombinedFailure {
        let sent = ["transport", "installationDispatch"].contains(boundary) ? "yes" : "no"
        let end = sent == "yes" ? "r=blocked|x=reconcileDevice" : "r=notRequired|x=reloadStatus"
        return received(CombinedFailure(operation: "install", stage: .command, code: .failed, id: id, sourceStep: step,
            installContext: V3InstallEvidence(encoded: "v1|o=pipeline|b=\(boundary)|a=\(sent)|d=\(sent)|k=no|v=unknown|\(end)")))
    }
    static func problem(_ failure: CombinedFailure, app: Bool = true, vpn: Bool = true) -> V3ConnectionProblem? {
        V3ConnectionProblem(failure, vpnAppInstalled: app, vpnConnected: vpn)
    }
    static func marks(_ steps: V3OperationSteps, _ state: String) -> [V3SignInReport.Mark] {
        steps.steps.map { steps.mark($0, state: state) }
    }

    static func problems() {
        // What the service found, and what the person reads: with a VPN connected, with LocalDevVPN
        // installed but off, and with neither. iOS always has tunnels of its own, so the service also
        // says "the VPN does not work" when there is none.
        let found: [(kind: String, reason: String?, on: V3ConnectionProblem, off: V3ConnectionProblem, none: V3ConnectionProblem)] = [
            ("noConnection", nil, .wifi, .wifi, .wifi),
            ("noVPN", "vpnUnavailable", .vpnOff, .vpnOff, .vpnAppMissing), ("noVPN", nil, .vpnOff, .vpnOff, .vpnAppMissing),
            ("invalidVPN", "peerProbeFailed", .vpnSettings, .vpnOff, .vpnAppMissing),
            ("invalidVPN", nil, .vpnSettings, .vpnOff, .vpnAppMissing),
            ("noDevice", "peerAddressUnavailable", .vpnSettings, .vpnOff, .vpnAppMissing),
            ("noDevice", nil, .notReady, .notReady, .notReady),
            ("pairingNotComplete", nil, .pairingMissing, .pairingMissing, .pairingMissing),
            ("invalidPairingFile", nil, .pairingRejected, .pairingRejected, .pairingRejected),
            ("minimuxerNotStarted", nil, .notReady, .notReady, .notReady), ("notReachable", nil, .notReady, .notReady, .notReady),
            ("timedOut", nil, .notReady, .notReady, .notReady)]
        for (kind, reason, on, off, none) in found {
            for operation in ["install", "update", "refresh"] {
                let failure = readiness(kind, reason, operation: operation,
                                        evidence: operation == "refresh" ? nil : untouched)
                precondition(problem(failure) == on && problem(failure, vpn: false) == off, kind + " " + operation)
                precondition(problem(failure, app: false, vpn: false) == none, kind + " " + operation)
                // Another VPN app that is connected can have the wrong settings just as well.
                precondition(problem(failure, app: false) == (on == .vpnOff ? .vpnAppMissing : on), kind + " " + operation)
                // The screen offers another try for exactly these; an explained problem is never a blocked one.
                precondition([.allowed, .unknown, .prerequisite].contains(V3OperationFailureDetails(failure).retryDisposition))
            }
        }
        // Refresh All checks Wi-Fi and the VPN on its own before it starts.
        for (cause, off, none) in [(CombinedFailure.SafeCause.wifiUnavailable, V3ConnectionProblem.wifi, V3ConnectionProblem.wifi),
                                   (.localDevVPNUnavailable, .vpnOff, .vpnAppMissing)] {
            let failure = received(CombinedFailure(operation: "refresh", stage: .network, code: .failed, id: id,
                                                   retryable: true, safeCause: cause))
            precondition(problem(failure, vpn: false) == off && problem(failure, app: false, vpn: false) == none, cause.rawValue)
            // With a VPN connected, "the VPN is off" would be wrong. The failure keeps its own message.
            for app in [true, false] { precondition(problem(failure, app: app) == (cause == .wifiUnavailable ? .wifi : nil)) }
        }
        // A missing pairing file stops Refresh All before anything starts, and the service reports a
        // rejected one. Both say "do not try again", because the file comes first.
        for status in ["Pairing file required", "Pairing file invalid"] {
            let refused = V3RefreshPrerequisite.evaluate(statusConnected: true, pairingStatus: status).failure(correlationID: id)!
            precondition(problem(received(refused)) == .pairingMissing && problem(received(refused), app: false, vpn: false) == .pairingMissing)
        }
        func rejected(at step: CombinedFailure.SourceStep?, evidence: String? = untouched) -> CombinedFailure {
            received(CombinedFailure(operation: evidence == nil ? "refresh" : "install", stage: .pairing, code: .failed, id: id,
                retryable: false, safeCause: .invalidPairingFile, sourceStep: step,
                installContext: evidence.map { V3InstallEvidence(encoded: $0)! }))
        }
        for vpn in [true, false] {
            precondition(problem(rejected(at: .refreshReadiness), vpn: vpn) == .pairingRejected)
            precondition(problem(rejected(at: .refreshReadiness, evidence: nil), vpn: vpn) == .pairingRejected)
        }
        precondition(problem(rejected(at: .provisioningProfileInstallation, evidence: nil)) == nil, "not before the first step")
        precondition(problem(rejected(at: .refreshReadiness, evidence: dispatched)) == nil, "something may have changed")
        // Nothing of this after a possible change on the device, or when a retry is ruled out.
        precondition(problem(readiness("noVPN", "vpnUnavailable", evidence: dispatched)) == nil)
        precondition(problem(readiness("noVPN", "vpnUnavailable", retryable: false)) == nil)
        // A refresh whose answer got lost may have changed something, whatever else it says.
        for code in [CombinedFailure.Code.timedOut, .interrupted] {
            precondition(problem(received(CombinedFailure(operation: "refresh", stage: .command, code: code, id: id,
                sourceStep: .refreshReadiness, signingContext: ["refresh_failure_kind": "timedOut"]))) == nil, code.rawValue)
        }
        // The same word from a later step means something else: by then the app may have been touched.
        for step in [CombinedFailure.SourceStep.provisioningProfileInstallation, .refreshApplication, .certificateValidation] {
            for kind in ["timedOut", "notReachable", "noVPN"] {
                precondition(problem(readiness(kind, operation: "refresh", step: step, evidence: nil)) == nil, "\(kind) \(step)")
                precondition(problem(readiness(kind, step: step)) == nil, "install \(kind) \(step)")
            }
        }
        // Nothing of this for any other failure; that one keeps its own message.
        precondition(problem(stopped(.provisioningProfileFetch)) == nil && problem(stopped(nil)) == nil)
        precondition(problem(received(CombinedFailure(operation: "install", stage: .command, code: .failed, id: id,
            sourceStep: .refreshReadiness, installContext: V3InstallEvidence(encoded: untouched)!))) == nil)
        for cause in [CombinedFailure.SafeCause.certificateUnavailable, .operationInProgress, .networkUnavailable] {
            precondition(problem(received(CombinedFailure(operation: "install", stage: .command, code: .failed, id: id,
                                                          safeCause: cause))) == nil, cause.rawValue)
        }
    }

    static func afterOpeningTheVPNApp() {
        func left(_ before: V3ConnectionProblem, _ code: Int, domain: String = "LiveContainerRefresh.Network") -> V3ConnectionProblem {
            before.afterActivation(NSError(domain: domain, code: code))
        }
        for before in [V3ConnectionProblem.vpnOff, .vpnAppMissing, .vpnSettings] {
            precondition(left(before, 1) == .wifi && left(before, 2) == .vpnOff)
            precondition(left(before, 3) == before, "it did not open")
            precondition(left(before, 2, domain: "other") == before)
            precondition(before.afterActivation(CancellationError()) == before)
        }
        // It opened, so it is installed; a wrong setting stays the likely reason.
        precondition(left(.vpnAppMissing, 4) == .vpnOff && left(.vpnOff, 4) == .vpnOff && left(.vpnSettings, 4) == .vpnSettings)
    }

    static func guidance() {
        for problem in V3ConnectionProblem.allCases {
            precondition(!problem.title.isEmpty && problem.message.hasSuffix("."))
            // Every list ends with the way back, and never points at a button that is not there: the pairing
            // file has its own page, and an app that was closed has nothing to come back to.
            let pairing = [.pairingMissing, .pairingRejected].contains(problem)
            precondition(problem.canTryAgain == !pairing && (problem.recoveryDestination == "pairing") == pairing)
            for installed in [true, false] {
                let steps = problem.steps(vpnAppInstalled: installed)
                precondition(!steps.isEmpty && Set(steps).count == steps.count)
                let closes = steps.contains { $0.hasPrefix("Close this app completely") }
                precondition(closes == (problem == .notReady || problem == .vpnSettings && !installed), "\(problem) \(installed)")
                for next in V3ConnectionNextStep.allCases {
                    let last: [V3ConnectionNextStep] = closes ? [] : pairing ? [.startAgain] : [next]
                    precondition(problem.steps(vpnAppInstalled: installed, then: next) == steps + last.map(\.rawValue), "\(problem) \(next)")
                }
                let links = problem.links(vpnAppInstalled: installed)
                precondition(Set(links.map(\.rawValue)).count == links.count)
                // An app that is not there cannot be opened, and nobody is sent to a store page for one they have.
                precondition(installed || problem == .vpnOff || !links.contains(.localDevVPN))
                precondition(!installed || problem == .vpnAppMissing || !links.contains(.wireGuard))
                for connected in [true, false] {
                    precondition(problem.diagnostics(vpnAppInstalled: installed, vpnConnected: connected)
                        == "connection_problem=\(problem.rawValue) localdevvpn_installed=\(installed ? "yes" : "no")"
                            + " vpn_connected=\(connected ? "yes" : "no")")
                }
            }
        }
        precondition(V3ConnectionProblem.vpnAppMissing.links(vpnAppInstalled: false) == [.wireGuard, .guide])
        precondition(V3ConnectionProblem.vpnOff.links(vpnAppInstalled: true) == [.localDevVPN, .guide])
        precondition(V3ConnectionProblem.vpnSettings.links(vpnAppInstalled: true) == [.guide, .localDevVPN])
        precondition(V3ConnectionProblem.vpnSettings.links(vpnAppInstalled: false) == [.guide])
        // People who already use WireGuard for this only have to turn it on.
        precondition(V3ConnectionProblem.vpnAppMissing.steps(vpnAppInstalled: false)[0].contains("WireGuard"))
        // WireGuard needs its helper in this app; nobody with LocalDevVPN is bothered with it.
        for installed in [true, false] {
            let steps = V3ConnectionProblem.vpnSettings.steps(vpnAppInstalled: installed)
            precondition(steps.contains { $0.contains("WireGuard EMP") } == !installed)
            precondition(steps[0] == "Turn off every other VPN." && steps[1].contains("the two addresses"))
        }
        // A VPN has an IPv4 address of its own. The tunnels of iOS have none, and other interfaces are no VPN.
        precondition(V3VPNTunnel.isVPN(interface: "utun4", isUp: true, family: AF_INET))
        precondition(!V3VPNTunnel.isVPN(interface: "utun0", isUp: true, family: AF_INET6))
        precondition(!V3VPNTunnel.isVPN(interface: "utun4", isUp: false, family: AF_INET))
        for name in ["en0", "pdp_ip0", "ipsec0", "lo0", "awdl0"] {
            precondition(!V3VPNTunnel.isVPN(interface: name, isUp: true, family: AF_INET), name)
        }
        for link in V3ConnectionLink.allCases {
            for language in V3AppLanguage.allCases {
                precondition(URL(string: link.address(language: language)) != nil)
                if link == .guide { print("GUIDE \(language.rawValue) \(link.address(language: language))") }
            }
            if link != .guide { print("LINK \(link.rawValue) \(link.address(language: .english))") }
        }
    }

    static func goingOnByItself() {
        let start = Date(timeIntervalSince1970: 1_000_000)
        func at(_ seconds: TimeInterval) -> Date { start.addingTimeInterval(seconds) }
        for problem in V3ConnectionProblem.allCases {
            let waits = V3VPNReturn(problem: problem, vpnConnected: false, now: start) != nil
            precondition(waits == [.vpnAppMissing, .vpnOff].contains(problem) && waits == problem.needsVPN, "\(problem)")
            // Only where another try is possible on the same screen, and never past the VPN.
            precondition(!waits || problem.canTryAgain && !problem.isBeyondTheVPN)
            // A VPN that was on all the time did not help, so it is no reason to try again.
            precondition(V3VPNReturn(problem: problem, vpnConnected: true, now: start) == nil)
        }
        precondition(V3VPNReturn(problem: nil, vpnConnected: false, now: start) == nil, "nothing failed")
        let vpn = V3VPNReturn(problem: .vpnAppMissing, vpnConnected: false, now: start)!
        for seconds in [0, 1, 599.9] as [TimeInterval] {
            precondition(vpn.next(vpnConnected: false, appActive: true, now: at(seconds)) == .wait)
            precondition(vpn.next(vpnConnected: false, appActive: false, now: at(seconds)) == .wait)
            // The person is still in the VPN app: iOS would cut off what starts now.
            precondition(vpn.next(vpnConnected: true, appActive: false, now: at(seconds)) == .wait)
            precondition(vpn.next(vpnConnected: true, appActive: true, now: at(seconds)) == .goOn)
        }
        // Ten minutes later, or with a clock that was set back, nothing starts without a tap.
        for seconds in [600, 86_400, -1] as [TimeInterval] {
            for connected in [true, false] {
                precondition(vpn.next(vpnConnected: connected, appActive: true, now: at(seconds)) == .stop)
            }
        }
    }

    /// The setup guide where LocalDevVPN is missing: nobody is told to enable an app they cannot get.
    static func setupWithAnyVPN() {
        for connected in [true, false] {
            for item in V3SetupOutstandingItem.allCases {
                precondition(item.shownTitle(vpnAppInstalled: true, vpnConnected: connected) == item.title)
                let shown = item.shownTitle(vpnAppInstalled: false, vpnConnected: connected)
                precondition(!shown.contains("LocalDevVPN") && (item == .tunnel || shown == item.title), shown)
            }
            for copy in V3SetupConnectionCopy.allCases {
                let row = V3SetupStepState(state: "failed", detail: copy.rawValue)
                precondition(row.forAnyVPN(vpnAppInstalled: true, vpnConnected: connected) == row)
                let shown = row.forAnyVPN(vpnAppInstalled: false, vpnConnected: connected)
                // Only the words change, and only where they name the missing app.
                precondition(shown.state == row.state && !shown.detail.contains("LocalDevVPN"), shown.detail)
                precondition(shown == row || copy.rawValue.contains("LocalDevVPN"), shown.detail)
            }
        }
        func detail(_ copy: V3SetupConnectionCopy, connected: Bool) -> String {
            V3SetupStepState(detail: copy.rawValue).forAnyVPN(vpnAppInstalled: false, vpnConnected: connected).detail
        }
        let needed = V3SetupOutstandingItem.tunnel
        precondition(needed.shownTitle(vpnAppInstalled: false, vpnConnected: false) == "VPN app needed")
        precondition(needed.shownTitle(vpnAppInstalled: false, vpnConnected: true) == "Check Wi-Fi and the VPN")
        precondition(detail(.notDetected, connected: false) == "VPN app needed")
        precondition(detail(.vpnNotReady, connected: false) == "VPN app needed")
        precondition(detail(.vpnNotReady, connected: true) == "The VPN is on, but it does not work")
        // A VPN that is on proves nothing yet, whichever app it belongs to.
        precondition(detail(.detected, connected: true).hasPrefix("Not checked."))
    }

    static func steps() {
        for operation in ["delete", "remove", "restore", "backup", "legacyReplacement", "enableJIT", ""] {
            precondition(V3OperationSteps(operation: operation) == nil, operation)
        }
        // An install, phase by phase. A phase that fits several steps moves nothing, and nothing goes back.
        for operation in ["install", "installSharedIPA", "update"] {
            var install = V3OperationSteps(operation: operation)!
            precondition(marks(install, "working") == [.current, .waiting, .waiting, .waiting, .waiting])
            let reached: [(V3OperationPhase, V3OperationSteps.Step)] = [
                (.working, .connection), (.preparing, .app), (.downloadingIPA, .app), (.verifying, .app),
                (.preparingInstallation, .app), (.preparingSigning, .signingFiles), (.fetchingProvisioningProfile, .signingFiles),
                (.preparing, .signingFiles), (.signing, .signature), (.preparingInstallation, .signature),
                (.transferringToDevice, .install), (.installing, .install), (.cleaningUp, .install), (.working, .install)]
            for (phase, step) in reached {
                install.advance(to: phase)
                precondition(install.current == step, "\(operation) \(phase)")
            }
            precondition(marks(install, "working") == [.done, .done, .done, .done, .current])
            precondition(marks(install, "stopped") == [.done, .done, .done, .done, .stopped])
            precondition(marks(install, "completed") == Array(repeating: .done, count: 5))
        }
        // An app from a link is downloaded before the connection is checked, so that comes first here too.
        var link = V3OperationSteps(operation: "installURL")!
        precondition(link.steps == [.download, .connection, .preparation, .signingFiles, .signature, .install])
        for phase in [V3OperationPhase.working, .downloadingIPA] {
            link.advance(to: phase)
            precondition(marks(link, "working") == [.current, .waiting, .waiting, .waiting, .waiting, .waiting], "\(phase)")
        }
        var notReached = link, notDownloaded = link
        notReached.stop(at: readiness("noVPN", "vpnUnavailable"), problem: .vpnOff)
        precondition(marks(notReached, "stopped") == [.done, .stopped, .waiting, .waiting, .waiting, .waiting])
        notDownloaded.stop(at: stopped(nil), problem: nil)
        precondition(marks(notDownloaded, "stopped") == [.stopped, .waiting, .waiting, .waiting, .waiting, .waiting])
        for (phase, step) in [(V3OperationPhase.preparing, V3OperationSteps.Step.preparation), (.fetchingProvisioningProfile, .signingFiles),
                              (.signing, .signature), (.installing, .install)] {
            link.advance(to: phase)
            precondition(link.current == step, "link \(phase)")
        }
        // Where a failure stopped, also when no status check saw the step begin.
        func stop(_ failure: CombinedFailure, after phase: V3OperationPhase = .working) -> V3OperationSteps.Step {
            var install = V3OperationSteps(operation: "install")!
            install.advance(to: phase)
            install.stop(at: failure, problem: problem(failure))
            return install.current
        }
        precondition(stop(readiness("noVPN", "vpnUnavailable")) == .connection)
        precondition(stop(readiness("noVPN", "vpnUnavailable"), after: .downloadingIPA) == .connection, "the check decides")
        precondition(stop(stopped(nil), after: .downloadingIPA) == .app)
        precondition(stop(stopped(.provisioningProfileFetch), after: .downloadingIPA) == .signingFiles)
        precondition(stop(stopped(.registerDevice), after: .preparing) == .signingFiles)
        precondition(stop(stopped(.provisioningProfileFetch), after: .signing) == .signature, "never back")
        for place in ["packaging", "provisioning", "signing", "unknown"] {
            precondition(stop(stopped(nil, boundary: place), after: .preparing) == .app, "nothing was sent: \(place)")
        }
        precondition(stop(stopped(.localCodeSigning), after: .preparing) == .signature)
        precondition(stop(stopped(.localCodeSigning), after: .installing) == .install, "never back")
        precondition(stop(stopped(nil, boundary: "transport"), after: .signing) == .install)
        precondition(stop(stopped(nil, boundary: "installationDispatch"), after: .preparing) == .install)

        var app = V3OperationSteps(operation: "refreshApp")!
        precondition(app.steps == [.connection, .signingFiles, .renewal])
        app.advance(to: .fetchingProvisioningProfile); precondition(app.current == .signingFiles)
        app.advance(to: .signing); precondition(app.current == .signingFiles, "a renewal signs nothing")
        app.advance(to: .refreshing); precondition(app.current == .renewal)
        var profile = V3OperationSteps(operation: "refreshApp")!
        profile.stop(at: received(CombinedFailure(operation: "refresh", stage: .command, code: .failed, id: id,
                                                  sourceStep: .provisioningProfileInstallation)), problem: nil)
        precondition(profile.current == .renewal)

        // Refresh All is followed through its own record.
        for passed in ["passed", "deferred_to_owned_probe"] {
            var all = V3OperationSteps(operation: "refreshAll")!
            precondition(all.steps == [.network, .apps, .expiration])
            for record in [["state": "running"], ["state": "running", "network_preflight": "pending"],
                           ["state": "running", "network_preflight": "failed"]] {
                all.advance(record: record, vpnConnected: true)
                precondition(all.current == .network)
            }
            // Its look at the network also passes with the tunnels of iOS. Without a VPN it found none.
            all.advance(record: ["state": "running", "network_preflight": passed], vpnConnected: false)
            precondition(marks(all, "working") == [.current, .waiting, .waiting])
            all.advance(record: ["state": "running", "network_preflight": passed], vpnConnected: true)
            precondition(marks(all, "working") == [.done, .current, .waiting])
            // No Wi-Fi or no VPN stops at the first step, whatever it looked like before. Everything else
            // is past them: the VPN is on, and the way from there to this device does not work.
            for problem in V3ConnectionProblem.allCases {
                var ended = all, never = V3OperationSteps(operation: "refreshAll")!
                ended.stop(at: readiness("noVPN", operation: "refresh", evidence: nil), problem: problem)
                never.stop(at: readiness("noVPN", operation: "refresh", evidence: nil), problem: problem)
                let first = [.wifi, .vpnAppMissing, .vpnOff].contains(problem)
                precondition(marks(ended, "stopped") == (first ? [.stopped, .waiting, .waiting] : [.done, .stopped, .waiting]), "\(problem)")
                precondition(marks(never, "stopped") == marks(ended, "stopped"), "\(problem)")
            }
            // The work on the apps begins only when the network is there, also when nobody saw the VPN come up.
            for stage in CombinedFailure.Stage.allCases {
                var seen = all, unseen = V3OperationSteps(operation: "refreshAll")!
                let failure = received(CombinedFailure(operation: "refresh", stage: stage, code: .failed, id: id))
                seen.stop(at: failure, problem: nil)
                unseen.stop(at: failure, problem: nil)
                let begun = [.authentication, .provisioning, .signing, .filePreparation, .installation].contains(stage)
                precondition(unseen.current == (begun ? .apps : .network), "\(stage)")
                // Never back, and never past the renewal: a missing or unclear result proves none.
                precondition(marks(seen, "stopped") == [.done, .stopped, .waiting], "\(stage)")
            }
            var unexplained = all
            unexplained.stop(at: stopped(.refreshReadiness), problem: nil)
            precondition(marks(unexplained, "stopped") == [.done, .stopped, .waiting], "stays where it was")
            all.advance(record: ["state": "verifying", "network_preflight": passed], vpnConnected: true)
            precondition(marks(all, "working") == [.done, .done, .current])
            all.stop(at: received(CombinedFailure(operation: "refresh", stage: .refreshVerification, code: .missingResult, id: id)),
                     problem: nil)
            precondition(marks(all, "stopped") == [.done, .done, .stopped], "the check itself had begun")
        }
    }

    static func screenStaysOn() {
        // Two notices at once, in either order: only the last one lets the phone lock again.
        for before in [false, true] {
            var awake = V3KeepAwake(), disabled = before
            for _ in 0..<2 {
                disabled = awake.appeared(idleTimerDisabled: disabled); precondition(disabled)
                disabled = awake.appeared(idleTimerDisabled: disabled); precondition(disabled)
                disabled = awake.disappeared(); precondition(disabled, "the other one still needs it")
                disabled = awake.disappeared(); precondition(disabled == before, "the setting goes back")
            }
        }
    }

    static func main() throws {
        problems(); afterOpeningTheVPNApp(); guidance(); goingOnByItself(); setupWithAnyVPN(); steps(); screenStaysOn()
        // Everything the model can show, for the check of the five languages.
        var shown = V3ConnectionNextStep.allCases.map(\.rawValue) + V3ConnectionLink.allCases.map(\.title)
        for problem in V3ConnectionProblem.allCases {
            shown += [problem.title, problem.message]
            for installed in [true, false] { shown += problem.steps(vpnAppInstalled: installed) }
        }
        shown += [V3WireGuardTip.title, V3WireGuardTip.text, V3WireGuardTip.helper, V3WireGuardTip.restart]
        for connected in [true, false] {
            shown.append(V3SetupOutstandingItem.tunnel.shownTitle(vpnAppInstalled: false, vpnConnected: connected))
            shown += V3SetupConnectionCopy.allCases.map {
                V3SetupStepState(detail: $0.rawValue).forAnyVPN(vpnAppInstalled: false, vpnConnected: connected).detail
            }
        }
        for operation in ["install", "installURL", "refreshApp", "refreshAll"] {
            shown += V3OperationSteps(operation: operation)!.steps.map(\.title)
        }
        // The whole text of a problem as the operation screen builds it, in every language.
        for argument in CommandLine.arguments.dropFirst() {
            let bundle = Bundle(path: argument)!
            for language in V3AppLanguage.allCases {
                for problem in V3ConnectionProblem.allCases {
                    let message = problem.message + "\nNothing was changed on this device.\n"
                        + readiness("noConnection").diagnosticLabel
                    let lines = V3Localization.prose(message, language: language, bundle: bundle).components(separatedBy: "\n")
                    precondition(lines.count == 3 && lines[2].contains("SS-CMD-C11-S36"), lines.joined(separator: " / "))
                    let unavailable = V3Localization.prose("not a text of this app", language: language, bundle: bundle)
                    precondition(!lines.contains(unavailable), "\(language.rawValue) \(problem.rawValue)")
                }
            }
        }
        for text in Set(shown).sorted() {
            print("TEXT " + String(data: try JSONEncoder().encode([text]), encoding: .utf8)!)
        }
        print("V3_CONNECTION_GUIDE PASS")
    }
}
