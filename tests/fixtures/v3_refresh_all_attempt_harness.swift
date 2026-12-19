import Foundation

@main
struct RefreshAllAttemptHarness {
    static func main() {
        let oldRequest = UUID().uuidString
        let oldRun = UUID().uuidString
        let newRequest = UUID().uuidString
        let newRun = UUID().uuidString

        precondition(V3RefreshAllButtonPresentationPolicy.title(phase: .idle,
            activeRunID: oldRun) == "Refresh Already Running" &&
                     V3RefreshAllButtonPresentationPolicy.explainsConcurrentRun(
                        phase: .idle, activeRunID: oldRun),
            "a manager or scheduled refresh visibly explains why Home cannot start another run")
        precondition(V3RefreshAllButtonPresentationPolicy.title(phase: .idle,
            activeRunID: "") == "Refresh All" &&
                     V3RefreshAllButtonPresentationPolicy.title(phase: .starting,
                        activeRunID: oldRun) == "Starting Refresh...",
            "the concurrent-run explanation does not change this attempt's own visible stages")

        func manifest(_ runID: String) -> [String: Any] {
            ["version": 2, "schema": "LiveContainerRefreshManifestV2", "run_id": runID,
             "expected_ids": ["fixture.app"],
             "results": [["bundle_id": "fixture.app", "success": true]]]
        }
        func record(_ requestID: String, _ runID: String, _ state: String,
                    _ result: [String: Any]? = nil) -> [String: Any] {
            var value: [String: Any] = ["request_id": requestID, "run_id": runID, "state": state]
            if let result { value["manifest"] = result }
            return value
        }

        // A prior manager/settings Manual Refresh has its own request and run.
        let oldCompleted = record(oldRequest, oldRun, "completed", manifest(oldRun))
        var ledger: [String: Any] = [oldRun: oldCompleted]
        var attempt = V3RefreshAllAttemptState()
        attempt.begin(requestID: newRequest)
        precondition(V3RefreshAllAttemptState.record(in: ledger, requestID: newRequest) == nil)
        precondition(!attempt.observe(oldCompleted), "a previous manual refresh satisfied the new request")
        precondition(attempt.phase == .starting && attempt.runID.isEmpty)

        let started = record(newRequest, newRun, "running")
        ledger[newRun] = started
        precondition(V3RefreshAllAttemptState.record(in: ledger, requestID: newRequest)?["run_id"] as? String == newRun)
        precondition(attempt.observe(started) && attempt.runID == newRun && attempt.phase == .refreshing)

        // Global health may turn successful before run cleanup. It is not a
        // terminal input; the exact run remains Verifying until its record commits.
        let verifying = record(newRequest, newRun, "verifying")
        ledger[newRun] = verifying
        let globalHealth = "REFRESH_SUCCEEDED"
        precondition(attempt.observe(verifying, schedulerHealth: globalHealth, activeRunID: newRun) &&
                     attempt.phase == .verifying,
                     "early global success must not terminalize the active exact run")

        // Polling the durable ledger wins even if an activeRun defaults-change
        // event is delayed or missed; the UI does not gate on that event.
        let completed = record(newRequest, newRun, "completed", manifest(newRun))
        ledger[newRun] = completed
        precondition(attempt.observe(completed, schedulerHealth: globalHealth, activeRunID: newRun) &&
                     attempt.phase == .completed,
                     "a delayed activeRun removal event must not hide the committed terminal record")
        let laterFailure = record(newRequest, newRun, "failed")
        let laterVerifying = record(newRequest, newRun, "verifying")
        precondition(!attempt.observe(laterFailure) && !attempt.observe(laterVerifying))
        precondition(attempt.phase == .completed, "success was not absorbing")

        // Terminal ledger entries compact the full per-app manifest. Home must
        // accept the verified, run-correlated summary that replaces it.
        let compactRequest = UUID().uuidString
        let compactRun = UUID().uuidString
        var compactTerminal = record(compactRequest, compactRun, "completed")
        compactTerminal["terminal_intent"] = "verified"
        compactTerminal["health"] = "REFRESH_SUCCEEDED"
        compactTerminal["manifest_run_id"] = compactRun
        compactTerminal["manifest_summary"] = [
            "version": 2, "schema": "LiveContainerRefreshManifestSummaryV2",
            "run_id": compactRun, "verified": true,
            "expected_count": 3, "result_count": 3, "failed_count": 0, "skipped_count": 1,
            "requested_count": 4,
            "requested_ids": ["a.app", "b.app", "c.app", "d.app"],
            "expected_ids": ["a.app", "b.app", "c.app"], "skipped_ids": ["d.app"]
        ] as [String: Any]
        var compactAttempt = V3RefreshAllAttemptState()
        compactAttempt.begin(requestID: compactRequest)
        precondition(compactAttempt.observe(compactTerminal) && compactAttempt.phase == .completed &&
                     compactAttempt.terminalMessage.contains("1 running app(s) were skipped"),
                     "Home must resolve a completed terminal record from its compact summary")
        var unverifiedSummary = compactTerminal
        unverifiedSummary["manifest_summary"] = [
            "version": 2, "schema": "LiveContainerRefreshManifestSummaryV2",
            "run_id": compactRun, "verified": 1,
            "expected_count": 3, "result_count": 3, "failed_count": 0, "skipped_count": 0,
            "requested_count": 3
        ] as [String: Any]
        var unverifiedAttempt = V3RefreshAllAttemptState()
        unverifiedAttempt.begin(requestID: compactRequest)
        precondition(unverifiedAttempt.observe(unverifiedSummary) && unverifiedAttempt.phase == .failed,
                     "a numeric truthy value cannot impersonate a verified terminal summary")

        for malformedCounts: [String: Any] in [
            ["expected_count": 1025, "result_count": 1025, "failed_count": 0,
             "skipped_count": 0, "requested_count": 1025],
            ["expected_count": 3, "result_count": 3, "failed_count": 0,
             "skipped_count": 0, "requested_count": 4],
            ["expected_count": 3.5, "result_count": 3, "failed_count": 0,
             "skipped_count": 0, "requested_count": 3],
            ["expected_count": true, "result_count": 3, "failed_count": 0,
             "skipped_count": 0, "requested_count": 3]
        ] {
            var malformed = compactTerminal
            var summary = compactTerminal["manifest_summary"] as! [String: Any]
            for (key, value) in malformedCounts { summary[key] = value }
            malformed["manifest_summary"] = summary
            var rejected = V3RefreshAllAttemptState()
            rejected.begin(requestID: compactRequest)
            precondition(rejected.observe(malformed) && rejected.phase == .failed,
                         "oversized, inconsistent, fractional, or Boolean summary counts cannot prove success")
        }

        // An old global manifest cannot verify a new run. The per-run terminal
        // record must contain a complete manifest carrying the same run_id.
        var missingManifest = V3RefreshAllAttemptState()
        missingManifest.begin(requestID: UUID().uuidString)
        let anotherRequest = missingManifest.requestID
        let anotherRun = UUID().uuidString
        let oldOnly = record(anotherRequest, anotherRun, "verifying")
        precondition(missingManifest.observe(oldOnly) && missingManifest.phase == .verifying)
        let wrongManifestTerminal = record(anotherRequest, anotherRun, "completed", manifest(oldRun))
        precondition(missingManifest.observe(wrongManifestTerminal) && missingManifest.phase == .failed)

        // A terminal failure is likewise absorbing; a later success callback
        // cannot reverse it.
        var failedAttempt = V3RefreshAllAttemptState()
        let failureRequest = UUID().uuidString
        let failureRun = UUID().uuidString
        failedAttempt.begin(requestID: failureRequest)
        let failure = record(failureRequest, failureRun, "failed")
        precondition(failedAttempt.observe(failure) && failedAttempt.phase == .failed)
        precondition(!failedAttempt.observe(record(failureRequest, failureRun, "completed", manifest(failureRun))))
        precondition(failedAttempt.phase == .failed, "failure was not absorbing")

        precondition(V3SetupRefreshTerminalEvidencePolicy.outcome(state: "running",
            hasVerifiedManifest: false, hasVerifiedSummary: false) == .pending,
            "an active setup test keeps monitoring")
        precondition(V3SetupRefreshTerminalEvidencePolicy.outcome(state: "failed",
            hasVerifiedManifest: false, hasVerifiedSummary: false) == .failed,
            "a terminal scheduler failure ends setup polling even when it has no success manifest")
        precondition(V3SetupRefreshTerminalEvidencePolicy.outcome(state: "completed",
            hasVerifiedManifest: false, hasVerifiedSummary: false) == .completedUnverified,
            "a completed ledger with missing or malformed proof fails promptly instead of timing out")
        precondition(V3SetupRefreshTerminalEvidencePolicy.outcome(state: "completed",
            hasVerifiedManifest: true, hasVerifiedSummary: false) == .verified &&
                     V3SetupRefreshTerminalEvidencePolicy.outcome(state: "completed",
                        hasVerifiedManifest: false, hasVerifiedSummary: true) == .verified,
            "either authoritative per-run manifest or valid compact summary can verify completion")

        let firstTestAttempt = UUID().uuidString
        let secondTestAttempt = UUID().uuidString
        var activeTestAttempt: String? = firstTestAttempt
        precondition(V3SetupTestAttemptPolicy.mayApply(capturedAttemptID: firstTestAttempt,
            currentAttemptID: activeTestAttempt, taskCancelled: false))
        activeTestAttempt = nil // Cancel R1 before its Task resumes from cancellation.
        activeTestAttempt = secondTestAttempt
        precondition(!V3SetupTestAttemptPolicy.mayApply(capturedAttemptID: firstTestAttempt,
            currentAttemptID: activeTestAttempt, taskCancelled: false) &&
                     V3SetupTestAttemptPolicy.mayApply(capturedAttemptID: secondTestAttempt,
                        currentAttemptID: activeTestAttempt, taskCancelled: false),
            "a cancelled Test Refresh R1 cannot overwrite the new R2 UI or diagnostics")
        precondition(V3SetupTestRequestPolicy.select(pendingRequestID: "request-r1",
            pendingAge: 3, pendingState: "running", activeRunID: "run-r1",
            activeRunRequestID: "request-r1") == .resumeExisting("request-r1"),
            "Cancel Test stops only its watcher; an immediate retry resumes the exact R1 scheduler request")
        precondition(V3SetupTestRequestPolicy.select(pendingRequestID: "request-r1",
            pendingAge: 3, pendingState: nil, activeRunID: nil,
            activeRunRequestID: nil) == .resumeExisting("request-r1"),
            "a request posted but not yet admitted is resumed during its bounded start window")
        precondition(V3SetupTestRequestPolicy.select(pendingRequestID: "request-r1",
            pendingAge: 31, pendingState: nil, activeRunID: nil,
            activeRunRequestID: nil) == .startNew,
            "a request never admitted by the scheduler can be replaced after the start window")
        precondition(V3SetupTestRequestPolicy.select(pendingRequestID: nil,
            pendingAge: 0, pendingState: nil, activeRunID: "manager-run",
            activeRunRequestID: "manager-request") == .waitForActiveRun,
            "Setup Test does not post a request that the scheduler will coalesce behind a manager run")
        precondition(V3SetupTestRequestPolicy.select(pendingRequestID: "request-old",
            pendingAge: 0, pendingState: "completed", activeRunID: "manager-run",
            activeRunRequestID: "manager-request") == .resumeExisting("request-old"),
            "a terminal prior Test is consumed even if another run started afterwards")
        precondition(V3SetupTestRequestPolicy.select(pendingRequestID: "request-r1",
            pendingAge: 40, pendingState: "completed", activeRunID: nil,
            activeRunRequestID: nil) == .resumeExisting("request-r1"),
            "after Stop Waiting, a terminal R1 result is consumed before another test request is created")
        precondition(V3SetupTestRequestPolicy.select(pendingRequestID: "request-old",
            pendingAge: 1, pendingState: "running", activeRunID: "manager-run",
            activeRunRequestID: "manager-request") == .waitForActiveRun,
            "a stale ledger entry does not attach Setup Test to a different active run")

        precondition(V3RefreshTerminalRecoveryPolicy.action(state: "verifying",
            terminalIntent: "verified", manifestIsComplete: true,
            hostHandoffPending: false) == .finalizeVerified,
            "a crash after run release recovers only the committed verified manifest")
        precondition(V3RefreshTerminalRecoveryPolicy.action(state: "failing",
            terminalIntent: "failed", manifestIsComplete: false,
            hostHandoffPending: false) == .finalizeFailed,
            "a crash after run release preserves its committed failure intent")
        precondition(V3RefreshTerminalRecoveryPolicy.action(state: "verifying",
            terminalIntent: "failed", manifestIsComplete: false,
            hostHandoffPending: false) == .finalizeFailed,
            "a host-handoff timeout terminalizes the exact verifying run")
        precondition(V3RefreshTerminalRecoveryPolicy.action(state: "running",
            terminalIntent: nil, manifestIsComplete: false,
            hostHandoffPending: false) == .markInterrupted,
            "an orphan running ledger entry becomes an explicit interrupted result")
        precondition(V3RefreshTerminalRecoveryPolicy.action(state: "verifying",
            terminalIntent: nil, manifestIsComplete: false,
            hostHandoffPending: true) == nil,
            "a pending host handoff is not prematurely marked terminal")

        // The production sanitizer sits before the refresh verification plist
        // crosses XPC. An integer NSNumber can bridge to Bool with `as? Bool`,
        // so exercise the malformed bytes through that exact boundary and then
        // through the production terminal verifier.
        let numericRun = UUID().uuidString
        let numericManifest: [String: Any] = [
            "version": 2, "schema": "LiveContainerRefreshManifestV2", "run_id": numericRun,
            "expected_ids": ["fixture.app"],
            "results": [["bundle_id": "fixture.app", "success": NSNumber(value: 1)]]
        ]
        let numericInput = try! PropertyListSerialization.data(
            fromPropertyList: ["liveContainerAutoRefreshVerification": numericManifest],
            format: .binary, options: 0)
        let numericDecoded = try! PropertyListSerialization.propertyList(from: numericInput, format: nil) as! [String: Any]
        let numericDecodedManifest = numericDecoded["liveContainerAutoRefreshVerification"] as! [String: Any]
        let numericDecodedRows = numericDecodedManifest["results"] as! [[String: Any]]
        let numericDecodedSuccess = numericDecodedRows[0]["success"] as! NSNumber
        precondition(CFGetTypeID(numericDecodedSuccess) != CFBooleanGetTypeID(),
            "the serialized input fixture must remain an integer NSNumber")
        let numericSanitized = CombinedVerification.sanitized(numericDecoded, runID: numericRun)
        let numericOutput = try! PropertyListSerialization.data(fromPropertyList: numericSanitized,
            format: .binary, options: 0)
        let numericRoundTrip = try! PropertyListSerialization.propertyList(from: numericOutput, format: nil) as! [String: Any]
        let numericRoundTripManifest = numericRoundTrip["liveContainerAutoRefreshVerification"] as? [String: Any]
        precondition(!CombinedVerification.hasCompleteTerminalResults(numericRoundTripManifest ?? [:], runID: numericRun),
            "plist integer 1 must not become a verified successful app result")
        var numericAttempt = V3RefreshAllAttemptState()
        let numericRequest = UUID().uuidString
        numericAttempt.begin(requestID: numericRequest)
        let numericTerminal = record(numericRequest, numericRun, "completed", numericRoundTripManifest)
        precondition(numericAttempt.observe(numericTerminal) && numericAttempt.phase == .failed,
            "the actual refresh terminal policy must reject a numeric-Boolean manifest")

        // A malformed result also leaves uncertainty intact: completedRefresh
        // returns at its terminal-manifest guard before clearing this run marker.
        let defaultsSuite = "V3RefreshBoolRegression-\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: defaultsSuite)!
        defaults.set(numericRun, forKey: CombinedVerification.uncertainMutationKey)
        if CombinedVerification.hasCompleteTerminalResults(numericRoundTripManifest ?? [:], runID: numericRun) {
            CombinedVerification.clearUncertainty(defaults, runID: numericRun)
        }
        precondition(defaults.string(forKey: CombinedVerification.uncertainMutationKey) == numericRun,
            "a malformed terminal result must not clear the uncertain-mutation lease")
        defaults.removePersistentDomain(forName: defaultsSuite)

        let stringManifest: [String: Any] = [
            "version": 2, "schema": "LiveContainerRefreshManifestV2", "run_id": numericRun,
            "expected_ids": ["fixture.app"],
            "results": [["bundle_id": "fixture.app", "success": "true"]]
        ]
        precondition(CombinedVerification.sanitized(
            ["liveContainerAutoRefreshVerification": stringManifest], runID: numericRun).isEmpty,
            "the string \"true\" must be rejected as a malformed result flag")
        var extraRowManifest = manifest(numericRun)
        extraRowManifest["results"] = [
            ["bundle_id": "fixture.app", "success": true],
            ["bundle_id": "unexpected.app", "success": true]
        ]
        precondition(CombinedVerification.sanitized(
            ["liveContainerAutoRefreshVerification": extraRowManifest], runID: numericRun).isEmpty,
            "an unexpected row must be rejected instead of disappearing during sanitization")

        // Both locations that can bypass host replacement verification require
        // a real plist Boolean. Rejection removes the manifest, so the host
        // callback cannot reach its host_handoff shortcut.
        var badManifestHandoff = manifest(numericRun)
        badManifestHandoff["host_handoff"] = NSNumber(value: 1)
        let badManifestHandoffSafe = CombinedVerification.sanitized(
            ["liveContainerAutoRefreshVerification": badManifestHandoff], runID: numericRun)
        precondition(badManifestHandoffSafe.isEmpty,
            "numeric manifest host_handoff must not bypass host verification")
        precondition(!CombinedVerification.hasCompleteTerminalResults(badManifestHandoff, runID: numericRun),
            "the receiving terminal verifier must reject a numeric manifest host_handoff")
        var badOuterHandoff: [String: Any] = ["liveContainerAutoRefreshVerification": manifest(numericRun),
            "liveContainerAutoRefreshHostHandoffRunID": numericRun,
            "liveContainerAutoRefreshHostHandoff": NSNumber(value: 1)]
        let badOuterHandoffSafe = CombinedVerification.sanitized(badOuterHandoff, runID: numericRun)
        let badOuterBytes = try! PropertyListSerialization.data(fromPropertyList: badOuterHandoffSafe,
            format: .binary, options: 0)
        let badOuterRoundTrip = try! PropertyListSerialization.propertyList(from: badOuterBytes, format: nil) as! [String: Any]
        precondition(badOuterRoundTrip["liveContainerAutoRefreshVerification"] == nil,
            "numeric outer host handoff must fail before completedRefresh's bypass check")
        badOuterHandoff["liveContainerAutoRefreshHostHandoff"] = "true"
        precondition(CombinedVerification.sanitized(badOuterHandoff, runID: numericRun).isEmpty,
            "a string outer host handoff marker must be rejected")

        let validRun = UUID().uuidString
        var validManifest = manifest(validRun)
        validManifest["host_handoff"] = true
        let validSanitized = CombinedVerification.sanitized(
            ["liveContainerAutoRefreshVerification": validManifest,
             "liveContainerAutoRefreshHostHandoffRunID": validRun,
             "liveContainerAutoRefreshHostHandoff": true], runID: validRun)
        let validBytes = try! PropertyListSerialization.data(fromPropertyList: validSanitized,
            format: .binary, options: 0)
        let validRoundTrip = try! PropertyListSerialization.propertyList(from: validBytes, format: nil) as! [String: Any]
        let validRoundTripManifest = validRoundTrip["liveContainerAutoRefreshVerification"] as! [String: Any]
        precondition(CombinedVerification.hasCompleteTerminalResults(validRoundTripManifest, runID: validRun),
            "a real plist Boolean true must remain valid through sanitization and round-trip")
        precondition(validRoundTripManifest["host_handoff"] as? Bool == true,
            "a real manifest host handoff Boolean must remain valid")
        precondition(validRoundTrip["liveContainerAutoRefreshHostHandoff"] as? Bool == true,
            "a real outer host handoff Boolean must remain valid")

        // UI-1: per-target rows are bounded presentation, never authoritative.
        func targetRecord(_ request: String, _ run: String, verified: Bool,
                          rows: [[String: Any]], presentation: [[String: Any]],
                          skipped: [String] = []) -> [String: Any] {
            var value = record(request, run, "completed")
            value["terminal_intent"] = "verified"
            value["health"] = "REFRESH_SUCCEEDED"
            value["manifest_run_id"] = run
            var summary: [String: Any] = [
                "version": 2, "schema": "LiveContainerRefreshManifestSummaryV2",
                "run_id": run, "verified": verified,
                "expected_count": presentation.count, "result_count": presentation.count,
                "failed_count": 0, "skipped_count": skipped.count,
                "requested_count": presentation.count + skipped.count,
                "target_diagnostics": rows, "target_presentation": presentation,
                "skipped_ids": skipped,
            ]
            if verified {
                // A genuinely verified summary, so the success case exercises the
                // same terminal evidence policy as production.
                summary["evidence_version"] = 1
                summary["renewal_outcome"] = "renewed"
                summary["renewed_count"] = presentation.count
                summary["acknowledged_count"] = presentation.count
            }
            value["manifest_summary"] = summary as [String: Any]
            return value
        }
        func row(_ target: Int, _ operation: String = "completed", renewal: String = "extended",
                 acknowledged: String = "yes", dispatched: String = "yes",
                 certificate: String = "valid", guardToken: String = "notRecorded") -> [String: Any] {
            ["target": target, "renewal": renewal, "acknowledged": acknowledged,
             "dispatched": dispatched, "certificate": certificate,
             "guard": guardToken, "failureKind": "notRecorded"]
        }
        func presentation(_ target: Int, _ bundle: String, operation: String = "completed") -> [String: Any] {
            ["target": target, "bundleID": bundle, "name": "App \(target)",
             "operation": operation, "expiration": "2026-12-16T00:00:00Z",
             "refreshed": "2026-12-09T00:00:00Z", "previousExpiration": "2026-12-02T00:00:00Z"]
        }

        let allRequest = UUID().uuidString, allRun = UUID().uuidString
        var allAttempt = V3RefreshAllAttemptState()
        allAttempt.begin(requestID: allRequest)
        precondition(allAttempt.observe(targetRecord(allRequest, allRun, verified: true,
            rows: [row(1), row(2)], presentation: [presentation(1, "a.app"), presentation(2, "b.app")])))
        precondition(allAttempt.counts?.isFullyVerified == true && allAttempt.targets.count == 2,
            "a fully verified batch reports every target as verified")

        let partialRequest = UUID().uuidString, partialRun = UUID().uuidString
        var partialAttempt = V3RefreshAllAttemptState()
        partialAttempt.begin(requestID: partialRequest)
        precondition(partialAttempt.observe(targetRecord(partialRequest, partialRun, verified: false,
            rows: [row(1), row(2, renewal: "unknown", acknowledged: "no", dispatched: "no", certificate: "unknown")],
            presentation: [presentation(1, "a.app"), presentation(2, "b.app", operation: "failed")])))
        precondition(partialAttempt.counts?.isFullyVerified == false &&
                     partialAttempt.counts?.failed == 1 && partialAttempt.counts?.verified == 1,
            "a partial batch is never presented as fully verified")

        let unconfirmedRequest = UUID().uuidString, unconfirmedRun = UUID().uuidString
        var unconfirmedAttempt = V3RefreshAllAttemptState()
        unconfirmedAttempt.begin(requestID: unconfirmedRequest)
        precondition(unconfirmedAttempt.observe(targetRecord(unconfirmedRequest, unconfirmedRun, verified: false,
            rows: [row(1, renewal: "unknown", acknowledged: "no", dispatched: "yes", certificate: "unknown")],
            presentation: [presentation(1, "a.app")])))
        precondition(unconfirmedAttempt.targets.first?.outcome == "unconfirmed" &&
                     unconfirmedAttempt.counts?.unconfirmed == 1,
            "a dispatched but unacknowledged target is unconfirmed, not completed")

        let skippedRequest = UUID().uuidString, skippedRun = UUID().uuidString
        var skippedAttempt = V3RefreshAllAttemptState()
        skippedAttempt.begin(requestID: skippedRequest)
        precondition(skippedAttempt.observe(targetRecord(skippedRequest, skippedRun, verified: true,
            rows: [row(1)], presentation: [presentation(1, "a.app")], skipped: ["running.app"])))
        precondition(skippedAttempt.counts?.skipped == 1 && skippedAttempt.targets.contains { $0.isSkipped },
            "a skipped app stays visible and counted")

        let missingRequest = UUID().uuidString, missingRun = UUID().uuidString
        var missingAttempt = V3RefreshAllAttemptState()
        missingAttempt.begin(requestID: missingRequest)
        var missing = record(missingRequest, missingRun, "completed", manifest(missingRun))
        missing["manifest_summary"] = ["version": 2, "schema": "LiveContainerRefreshManifestSummaryV2",
            "run_id": missingRun, "verified": false, "expected_count": 2,
            "result_count": 2, "failed_count": 0, "skipped_count": 0, "requested_count": 2] as [String: Any]
        precondition(missingAttempt.observe(missing))
        precondition(missingAttempt.counts?.isFullyVerified == false && missingAttempt.targets.isEmpty,
            "missing per-target data can never look fully verified")

        // UI-2: a monitor timeout is not an operation failure and keeps ownership.
        var monitorAttempt = V3RefreshAllAttemptState()
        let monitorRequest = UUID().uuidString, monitorRun = UUID().uuidString
        monitorAttempt.begin(requestID: monitorRequest)
        precondition(monitorAttempt.observe(record(monitorRequest, monitorRun, "running")))
        monitorAttempt.markTimedOut()
        precondition(monitorAttempt.phase == .refreshing && monitorAttempt.monitorExpired,
            "a presentation timeout keeps the run's phase and ownership")
        precondition(V3RefreshAllButtonPresentationPolicy.title(phase: monitorAttempt.phase,
            activeRunID: monitorRun, monitorExpired: true) == "Still Running...",
            "a presentation timeout is shown as still running, not failed")
        monitorAttempt.resumeMonitoring()
        precondition(!monitorAttempt.monitorExpired && monitorAttempt.phase == .refreshing)

        // A known VPN readiness cause must survive to the user-facing message.
        let readinessID = UUID().uuidString
        let readiness = CombinedFailure(operation: "refresh", stage: .command, code: .failed,
            id: readinessID, sourceStep: .refreshReadiness,
            signingContext: ["refresh_failure_kind": "noVPN",
                             "refresh_readiness_reason": "vpnUnavailable"])
        precondition(readiness.signingContext["refresh_failure_kind"] == "noVPN",
            "the finite readiness kind must survive construction")
        precondition(readiness.safeMessage.contains("VPN connection"),
            "a known VPN readiness failure must name the VPN connection")
        precondition(!readiness.safeMessage.contains("no safe underlying cause"),
            "a known readiness cause must not degrade to unknown")
        precondition(readiness.recovery.contains("VPN"),
            "the recovery must direct the user to the VPN connection")
        let readinessIssue = V3UserFacingIssue.make(readiness)
        precondition(readinessIssue.recoveryDestination == "connection" &&
                     readinessIssue.primaryAction == .openConnectionCheck,
            "a readiness failure routes to the connection prerequisite, not a blind retry")

        // Each unexpectedProfileKeys rejection site names its invariant.
        let rejectionID = UUID().uuidString
        let rejection = CombinedFailure(operation: "refresh", stage: .command, code: .failed,
            id: rejectionID, sourceStep: .refreshApplication,
            signingContext: ["refresh_failure_kind": "invalidParameters",
                             "local_precondition": "unexpectedProfileKeys",
                             "refresh_target_scope": "nonHost",
                             "profile_selection_rejection": "duplicateTargetExtensionKey"])
        precondition(rejection.signingContext["profile_selection_rejection"] == "duplicateTargetExtensionKey",
            "the finite rejection token must survive construction")
        precondition(rejection.safeMessage.contains("same profile identity"),
            "the rejection site must drive a specific explanation")
        let poisonedRejection = CombinedFailure(operation: "refresh", stage: .command, code: .failed,
            id: rejectionID, sourceStep: .refreshApplication,
            signingContext: ["refresh_failure_kind": "invalidParameters",
                             "local_precondition": "unexpectedProfileKeys",
                             "profile_selection_rejection": "invented"])
        precondition(poisonedRejection.signingContext["profile_selection_rejection"] == nil,
            "an unbounded rejection token must be dropped")

        // The bounded selection evidence carries counts, categories and dates.
        let evidenceToken = "ps1|expected=3|actual=2|matched=2|missing=1|unexpected=0|duplicated=0|identity=missingTarget|cached=2026-12-17T10:15:11Z|authoritative=2026-12-10T09:00:00Z|source=mixed|at=2026-12-11T01:00:00Z|certificate=valid|preservation=notApplicable"
        let evidenced = CombinedFailure(operation: "refresh", stage: .command, code: .failed,
            id: rejectionID, sourceStep: .refreshApplication,
            signingContext: ["refresh_failure_kind": "invalidParameters",
                             "local_precondition": "unexpectedProfileKeys",
                             "profile_selection_rejection": "missingTargetExtension",
                             "profile_selection_evidence": evidenceToken])
        precondition(evidenced.signingContext["profile_selection_evidence"] == evidenceToken,
            "the bounded selection evidence must survive construction")
        let poisonedEvidence = CombinedFailure(operation: "refresh", stage: .command, code: .failed,
            id: rejectionID, sourceStep: .refreshApplication,
            signingContext: ["refresh_failure_kind": "invalidParameters",
                             "local_precondition": "unexpectedProfileKeys",
                             "profile_selection_evidence": "ps1|expected=SECRET"])
        precondition(poisonedEvidence.signingContext["profile_selection_evidence"] == nil,
            "malformed selection evidence must be dropped")

        // A terminal refresh that may have mutated the device is never retried
        // until a readback settles it. The same rule covers installs.
        let uncertainRefresh = V3OperationFailureDetails(CombinedFailure(
            operation: "refresh", stage: .installation, id: UUID().uuidString))
        precondition(uncertainRefresh.retryDisposition == .blocked &&
                     uncertainRefresh.requiresReconciliation,
            "an uncertain refresh mutation must reconcile before Retry")
        let settledRefresh = V3OperationFailureDetails(CombinedFailure(
            operation: "refresh", stage: .installation, id: UUID().uuidString, retryable: false))
        precondition(settledRefresh.retryDisposition == .blocked &&
                     !settledRefresh.requiresReconciliation,
            "a proven non-retryable refresh failure needs no readback")
        let uncertainInstall = V3OperationFailureDetails(CombinedFailure(
            operation: "install", stage: .persistence, id: UUID().uuidString))
        precondition(uncertainInstall.requiresReconciliation,
            "a persistence outcome that is not proven must reconcile")
        precondition(V3OperationReconciliationPolicy.readback(state: "failed",
            backendSettled: true, outcomeUnknown: false) == .settledFailure &&
                     V3OperationReconciliationPolicy.mayStartNewAttempt(.settledFailure),
            "a settled readback reopens the next attempt")
        precondition(V3OperationReconciliationPolicy.readback(state: "completed",
            backendSettled: true, outcomeUnknown: false) == .completed &&
                     !V3OperationReconciliationPolicy.mayStartNewAttempt(.completed),
            "a recovered completion is final, not retryable")
        precondition(V3OperationReconciliationPolicy.readback(state: "verifying",
            backendSettled: false, outcomeUnknown: false) == .uncertain,
            "a still-verifying run keeps Retry closed")

        print("V3_REFRESH_ALL_REQUEST_TERMINAL_PASS")
    }
}
