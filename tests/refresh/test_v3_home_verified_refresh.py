"""Home must require actual scheduler verification, not any result dictionary."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source
from tests.support.product_sources import read_product_source

ROOT = Path(__file__).resolve().parents[2]
SHELL = 'v3_unified_shell.swift'
PRIMITIVES = 'v3_behavioral_primitives.swift'


HARNESS = r'''
@main
struct HomeVerifiedRefreshHarness {
    static func main() throws {
        let runID = "00000000-0000-0000-0000-000000000001"
        let otherRunID = "00000000-0000-0000-0000-000000000002"
        let expected = ["com.example.host", "com.example.app"]
        let manifest: [String: Any] = [
            "version": 2, "schema": "LiveContainerRefreshManifestV2", "run_id": runID,
            "expected_ids": expected, "requested_ids": expected, "skipped_ids": [String](),
            "host_handoff": true,
            "results": expected.map { ["bundle_id": $0, "success": true] as [String: Any] }
        ]
        let summary: [String: Any] = [
            "version": 2, "schema": "LiveContainerRefreshManifestSummaryV2", "run_id": runID,
            "verified": true, "expected_count": 2, "result_count": 2, "failed_count": 0,
            "skipped_count": 0, "requested_count": 2
        ]
        let record: [String: Any] = [
            "run_id": runID, "state": "completed", "terminal_intent": "verified",
            "health": "REFRESH_SUCCEEDED", "manifest_run_id": runID, "manifest_summary": summary
        ]
        func accepts(_ value: [String: Any]?, _ entry: [String: Any],
                     active: String? = nil, handoff: Bool = false, uncertain: String? = nil) -> Bool {
            V3HomeRefreshVerificationPolicy.isVerified(manifest: value, ledger: [runID: entry],
                activeRunID: active, hostHandoffPending: handoff, uncertainMutationRunID: uncertain)
        }
        precondition(accepts(manifest, record), "A settled, covered, successful run must satisfy Home")
        precondition(accepts(manifest, record),
                     "Historical host_handoff=true remains valid once the scheduler settled and cleared pending ownership")
        precondition(!accepts(nil, record), "Missing evidence is never success")
        precondition(!accepts(["run_id": runID], record), "A run ID alone must never count as verified")
        precondition(!accepts(manifest, [:]), "A manifest without scheduler verification cannot count")
        precondition(!accepts(manifest, record, active: runID) && !accepts(manifest, record, active: otherRunID))
        precondition(!accepts(manifest, record, handoff: true), "Pending host replacement is not verified")
        precondition(!accepts(manifest, record, uncertain: runID) && !accepts(manifest, record, uncertain: otherRunID))

        for (key, value) in [
            ("state", "failed"), ("state", "verifying"), ("terminal_intent", "failed"),
            ("health", "REFRESH_FAILED"), ("run_id", otherRunID), ("manifest_run_id", otherRunID)
        ] {
            var bad = record; bad[key] = value
            precondition(!accepts(manifest, bad), "Mismatched or non-successful ledger state must stay incomplete")
        }
        for key in ["manifest_summary", "health", "terminal_intent", "manifest_run_id"] {
            var bad = record; bad.removeValue(forKey: key)
            precondition(!accepts(manifest, bad), "Missing scheduler evidence must fail closed")
        }
        var badSummary = summary
        badSummary["verified"] = false
        var badRecord = record; badRecord["manifest_summary"] = badSummary
        precondition(!accepts(manifest, badRecord))

        var failed = manifest
        failed["results"] = [["bundle_id": expected[0], "success": true],
                             ["bundle_id": expected[1], "success": false]]
        precondition(!accepts(failed, record), "Even a forged successful ledger cannot turn a failed app result into success")
        var partial = manifest
        partial["results"] = [["bundle_id": expected[0], "success": true]]
        precondition(!accepts(partial, record), "Every expected app must have a terminal result")
        var duplicate = manifest
        duplicate["results"] = [["bundle_id": expected[0], "success": true],
                                ["bundle_id": expected[0], "success": true]]
        precondition(!accepts(duplicate, record))
        var numericSuccess = manifest
        numericSuccess["results"] = expected.map { ["bundle_id": $0, "success": 1] as [String: Any] }
        precondition(!accepts(numericSuccess, record), "Integer one is not a plist success boolean")

        var wrongRun = manifest; wrongRun["run_id"] = otherRunID
        precondition(!accepts(wrongRun, record))
        var differentCounts = manifest
        differentCounts["skipped_ids"] = ["com.example.skipped"]
        differentCounts["requested_ids"] = expected + ["com.example.skipped"]
        precondition(!accepts(differentCounts, record), "Manifest and scheduler summary counts must agree")
        let data = try PropertyListSerialization.data(fromPropertyList: manifest, format: .binary, options: 0)
        let decoded = try PropertyListSerialization.propertyList(from: data, format: nil) as! [String: Any]
        precondition(accepts(decoded, record), "Real plist bridging must preserve verified evidence")
        print("V3_HOME_VERIFIED_REFRESH_PASS")
    }
}
'''


class HomeVerifiedRefreshTests(unittest.TestCase):
    def test_uncertain_refresh_requires_acknowledging_the_exact_run_before_dispatch(self):
        shell = read_product_source(SHELL)
        scheduler = read_product_source("livecontainer_refresh_scheduler.swift")
        marker_check = 'if defaults.string(forKey: "liveContainerAutoRefreshUncertainMutationRunID") != nil'
        start = shell.index(marker_check)
        dispatch = shell.index("NotificationCenter.default.post", start)
        self.assertLess(start, dispatch)
        self.assertIn("uncertaintyTicket = LiveContainerAutoRefreshScheduler.uncertaintyTicket()", shell)
        self.assertIn("acknowledgeUncertaintyAfterUserDeviceCheck(ticket)", shell)
        self.assertIn('"run_id=" + ticket.runID', shell)
        self.assertIn("orphanedRecordMessage", shell)
        self.assertIn("No installation was repeated", shell)
        ack_start = scheduler.index("static func acknowledgeUncertaintyAfterUserDeviceCheck")
        ack_end = scheduler.index("private static func runLedger", ack_start)
        acknowledgment = scheduler[ack_start:ack_end]
        self.assertIn("guard canAcknowledgeUncertainty(ticket)", acknowledgment)
        self.assertIn("ticket.updatedAt == nil", acknowledgment)
        self.assertIn("defaults.set(true, forKey: manualOnlyAfterUncertaintyKey)", acknowledgment)
        self.assertIn("defaults.removeObject(forKey: uncertainMutationKey)", acknowledgment)
        self.assertIn('"user_acknowledged_uncertainty"', acknowledgment)
        self.assertNotIn("satisfiedDeadlineKey", acknowledgment)
        self.assertNotIn("lastDateKey", acknowledgment)
        self.assertIn("manual || (defaults.string(forKey: uncertainMutationKey) == nil", scheduler)

    def test_setup_assistant_cannot_create_runs_while_uncertainty_is_locked(self):
        shell = read_product_source(SHELL)
        scheduler = read_product_source("livecontainer_refresh_scheduler.swift")
        support = owner_source("SideStoreSupport/SideStore.swift")
        setup = shell[shell.index("private func startTestRefresh()"):
                      shell.index("private func coredeviceState()", shell.index("private func startTestRefresh()"))]
        self.assertIn("uncertaintyAdmission()", setup)
        self.assertIn("case .acknowledge(let ticket):", setup)
        self.assertIn("case .blocked:", setup)
        self.assertIn("setup.runTestRefresh(status: status)", setup)
        ticket = scheduler[scheduler.index("static func uncertaintyTicket()"):
                           scheduler.index("static func uncertaintyAdmission()")]
        self.assertIn("updatedAt = nil", ticket)
        self.assertIn("record: runLedger()[ticket.runID]", scheduler)
        execute = scheduler[scheduler.index("private static func execute("):]
        self.assertLess(execute.index("hasPendingMarker("), execute.index("guard let runID = beginRun("))
        self.assertNotIn('markFailed(runID: runID.uuidString, source: source, health: "REFRESH_UNCONFIRMED"', execute)
        save_record = scheduler[scheduler.index("private static func saveRunRecord("):
                                scheduler.index("private static func recordNetworkPreflight(")]
        self.assertIn("uncertainID = defaults.string(forKey: uncertainMutationKey)", save_record)
        self.assertIn("retainsLedgerRecord(", save_record)
        admission = support[support.index("public enum V3RefreshUncertaintyAdmissionPolicy {"):
                            support.index("// A historical owned-batch observation")]
        self.assertIn("guard let marker, !marker.isEmpty else { return .proceed }", admission)
        self.assertIn("guard let ticket, ticket.runID == marker else { return .blocked }", admission)

    def test_refresh_settings_can_acknowledge_without_dispatching(self):
        settings = owner_source("LiveContainerSwiftUI/Views/Settings/LCEmbeddedSideStoreRefreshView.swift")
        dialog = settings[settings.index('.confirmationDialog("Acknowledge this uncertain attempt?'):
                          settings.index('.confirmationDialog("Clear all refresh history?')]
        self.assertIn("acknowledgeUncertaintyAfterUserDeviceCheck(ticket)", dialog)
        self.assertNotIn("LiveContainerAutoRefreshRunNow", dialog)
        review = settings[settings.index("private func reviewUncertainty()"):
                          settings.index("private func notifyManualRefresh()")]
        self.assertIn("case .acknowledge(let ticket)", review)
        self.assertIn("showUncertaintyAcknowledgment = true", review)
        action = settings[settings.index("private func notifyManualRefresh()"):
                          settings.index("private func deleteHistoryEntry")]
        start = action.index("guard case .proceed = LiveContainerAutoRefreshScheduler.uncertaintyAdmission()")
        dispatch = action.index("LiveContainerAutoRefreshRunNow")
        self.assertIn("reviewUncertainty()", action[start:dispatch])
        self.assertIn("return", action[start:dispatch])
        self.assertIn("guard !manualRefreshBlocked", action[start:dispatch])

    def test_expired_direct_claim_does_not_strand_exact_run_acknowledgment(self):
        scheduler = read_product_source("livecontainer_refresh_scheduler.swift")
        admission = scheduler[scheduler.index("private static func canAcknowledgeUncertainty"):
                              scheduler.index("static func acknowledgeUncertaintyAfterUserDeviceCheck")]
        self.assertIn("V3DirectRefreshRunClaimPolicy.isActive(", admission)
        self.assertIn('deadline: directClaim?["deadline"] as? Date', admission)
        self.assertIn("directClaimPresent: liveDirectClaim", admission)
        self.assertNotIn("dictionary(forKey: directRunClaimKey) != nil", admission)

    def test_service_reconciliation_can_clear_only_the_prompted_scheduler_ticket(self):
        shell = read_product_source(SHELL)
        action = shell[shell.index("func reconcileLostRefreshAfterDeviceCheck()"):
                       shell.index("func inspectDirectRecovery()")]
        ticket = action.index("let schedulerTicket = LiveContainerAutoRefreshScheduler.uncertaintyTicket()")
        request = action.index('request(operation: "refreshAdmissionReconcile"')
        backend_proof = action.index('V3ServiceBridge.strictBool(reply["reconciled"]) == true')
        exact_run = action.index("schedulerTicket.runID == runID")
        acknowledgment = action.index("acknowledgeUncertaintyAfterUserDeviceCheck(schedulerTicket)")
        self.assertLess(ticket, request)
        self.assertLess(backend_proof, exact_run)
        self.assertLess(exact_run, acknowledgment)
        self.assertNotIn("LiveContainerAutoRefreshRunNow", action)

    def test_home_uses_settled_verification_policy_and_current_ownership(self):
        shell = read_product_source(SHELL)
        source = shell[shell.index("struct V3HomeView"):]
        start = source.index("static func completionInputs(")
        end = source.index("    var body:", start)
        method = source[start:end]
        self.assertIn("V3HomeRefreshVerificationPolicy.isVerified(", method)
        for key in ("liveContainerAutoRefreshVerification", "liveContainerAutoRefreshRunLedger",
                    "liveContainerAutoRefreshActiveRunID", "liveContainerAutoRefreshHostHandoff",
                    "liveContainerAutoRefreshUncertainMutationRunID"):
            self.assertIn(key, method)
        self.assertIn("verifiedRefreshPresent: verifiedRefresh", method)
        self.assertNotIn("verifiedRunID?.isEmpty", method)

    def test_production_policy_rejects_failed_partial_pending_and_mismatched_evidence(self):
        compiler = shutil.which("swiftc")
        if not compiler:
            self.skipTest("Swift compiler unavailable; Home refresh evidence harness runs in macOS CI")
        primitives = read_product_source(PRIMITIVES)
        start = primitives.index("enum V3RefreshAllTerminalEvidencePolicy {")
        end = primitives.index("enum V3SetupRefreshTerminalOutcome:", start)
        failure = read_product_source('combined_failure.swift')
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "main.swift"
            executable = Path(folder) / "home-verified-refresh"
            source.write_text(failure + "\n" + primitives[start:end] + "\n" + HARNESS, encoding="utf-8")
            compiled = subprocess.run([compiler, "-parse-as-library", str(source), "-o", str(executable)],
                                      capture_output=True, text=True, timeout=120)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("V3_HOME_VERIFIED_REFRESH_PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
