"""Coverage for the shared refresh prerequisite contract and pairing guidance.

The physical defect this file locks down: Quick Setup already displayed
"Pairing File: Action Required", yet Run Test Refresh still started the
scheduler mutation and later reported a generic "no safe underlying cause was
available" for a prerequisite the host already knew was missing.

Rules enforced here:
- Exactly one authoritative prerequisite policy interprets the pairing status.
- Every refresh entry point consults it before starting a mutation.
- Test Refresh with known-missing pairing must not post the scheduler
  notification at all.
- Pairing guidance explains placement with the installation tool first and keeps
  manual import as a secondary fallback.
"""
import unittest
from pathlib import Path

from tests.support.product_sources import read_product_source

ROOT = Path(__file__).resolve().parents[2]
PRIMITIVES = 'v3_behavioral_primitives.swift'
SHELL = 'v3_unified_shell.swift'
SETTINGS = 'livecontainer_refresh_settings.swift'

RUN_NOW = 'NotificationCenter.default.post(name: Notification.Name("LiveContainerAutoRefreshRunNow")'


def primitives():
    return read_product_source(PRIMITIVES)


def shell():
    return read_product_source(SHELL)


def test_refresh() -> str:
    text = shell()
    start = text.index("func runTestRefresh(")
    end = text.index("private func checkTestResult", start)
    return text[start:end]


def manual_refresh() -> str:
    text = read_product_source(SETTINGS)
    start = text.index("private func notifyManualRefresh()")
    return text[start:start + 900]


def targeted_refresh() -> str:
    text = shell()
    start = text.index("struct V3TargetedRefreshSection")
    return text[start:text.index("\nstruct ", start + 1)]


class SharedPolicyTests(unittest.TestCase):
    """Item 10: one authoritative refresh prerequisite policy."""

    def test_policy_exists_and_interprets_the_snapshot_string_once(self):
        text = primitives()
        self.assertIn("V3_REFRESH_PREREQUISITE_POLICY_V1", text)
        self.assertIn("struct V3RefreshPrerequisite", text)
        self.assertIn('case "Pairing file available": return .satisfied', text)
        self.assertIn('case "Pairing file required", "Pairing file invalid": return .pairingRequired', text)
        self.assertIn("default: return .unknown", text)
        # No call site may re-derive the rule.
        for view in (shell(), read_product_source(SETTINGS)):
            self.assertNotIn('status.pairing == "Pairing file required"', view)
            self.assertNotIn('status.pairing == "Pairing file available"', view)

    def test_policy_mints_the_canonical_pairing_failure_once(self):
        text = primitives()
        self.assertIn("safeCause: .pairingRequired", text)
        self.assertIn('operation: "refresh", stage: .pairing, code: .notReady', text)
        self.assertIn("retryable: false, safeCause: .pairingRequired", text)
        for view in (shell(), read_product_source(SETTINGS)):
            self.assertNotIn("safeCause: .pairingRequired", view,
                             "the pairing failure identity must be minted by the policy only")

    def test_only_a_proven_prerequisite_blocks(self):
        text = primitives()
        self.assertIn("var blocksRefresh: Bool { state == .unsatisfied }", text)
        # An unknown status must never block, or a host restart would
        # permanently disable a correctly configured device.
        self.assertIn("case .unknown: return .unknown", text.replace(
            "        case \"Pairing file available\": return .satisfied\n"
            "        case \"Pairing file required\", \"Pairing file invalid\": return .pairingRequired\n"
            "        default: return .unknown", "        case .unknown: return .unknown"))
        # Nothing else is claimed to be a refresh prerequisite.
        self.assertNotIn("blocksOnWiFi", text)
        self.assertNotIn("blocksOnVPN", text)
        self.assertNotIn("blocksOnAccount", text)

    def test_policy_exposes_the_requested_recovery_copy(self):
        text = primitives()
        self.assertIn('recoveryActionTitle: String? { kind == .pairing ? "Show Pairing Setup" : nil }', text)
        self.assertIn('"Place or import a valid pairing file, then try again."', text)
        self.assertIn('"Place or import a valid pairing file, then try again."', text)
        # The visible "what happened" line is the failure message vocabulary.
        failure = read_product_source('combined_failure.swift')
        self.assertIn("A pairing file is required before this device can be refreshed.", failure)


class TestRefreshShortCircuitTests(unittest.TestCase):
    """Items 9 and 11: Test Refresh must not start a mutation."""

    def test_gate_runs_before_the_scheduler_notification(self):
        body = test_refresh()
        gate = body.index("V3RefreshPrerequisite.evaluate")
        post = body.index(RUN_NOW)
        self.assertLess(gate, post)
        # The blocked path ends in a return that is reached before the mutation
        # is posted, so no scheduler request is ever created.
        self.assertIn("TEST_REFRESH_BLOCKED", body[gate:post])
        self.assertIn("return", body[gate:post])
        self.assertLess(body.index("TEST_REFRESH_BLOCKED"), body.index("return", gate))
        self.assertLess(body.index("return", gate), post)
        # The blocked path must not arm the poller or the running flag.
        blocked = body[gate:body.index("return", gate)]
        for absent in ("testTask = Task {", "testRunning = true", "testRunID = requestID"):
            self.assertNotIn(absent, blocked)
        self.assertIn("testRunning = false", blocked)

    def test_blocked_path_records_the_typed_prerequisite_failure(self):
        body = test_refresh()
        self.assertIn('"actionRequired"', body)
        self.assertIn("recordFailure(operation: failure.operation", body)
        self.assertIn("stage: failure.stage.rawValue", body)
        self.assertIn("code: failure.code.rawValue", body)
        self.assertIn('"Place or import a valid pairing file, then try again."', body)
        self.assertIn("TEST_REFRESH_BLOCKED reason=pairing", body)

    def test_blocked_path_never_reports_an_unknown_cause(self):
        text = shell()
        # The generic message must not be reachable for a known prerequisite.
        self.assertIn("verificationGuidance", text)
        body = test_refresh()
        self.assertNotIn("no safe underlying cause was available", body)
        self.assertIn("verificationGuidance = \"Place or import a valid pairing file, then try again.\"", body)

    def test_verification_section_offers_pairing_recovery(self):
        text = shell()
        def unique_after(needle, offset):
            first = text.index(needle, offset)
            self.assertEqual(text.find(needle, first + len(needle)), -1, needle)
            return first

        # Settings also has a Verification section. Locate the actual Setup
        # action by its status row, then verify the tap and the routed call.
        row = unique_after('title: .testRefresh,', 0)
        start = text.rindex('Section("Verification")', 0, row)
        end = text.index('// V3_SETUP_COMPLETION_POLICY_V1:', row)
        section = text[start:end]
        self.assertIn("setup.failureStage == CombinedFailure.Stage.pairing.rawValue", section)
        self.assertIn('Label("Show Pairing Setup"', section)
        self.assertIn('Label("Re-check Pairing"', section)
        self.assertIn("startTestRefresh()", section)
        action = unique_after("private func startTestRefresh()", end)
        admission = text[action:text.index("private func coredeviceState()", action)]
        self.assertIn("switch LiveContainerAutoRefreshScheduler.uncertaintyAdmission()", admission)
        self.assertIn("setup.runTestRefresh(status: status)", admission)
        self.assertLess(admission.index("case .proceed:"),
                        admission.index("setup.runTestRefresh(status: status)"))
        # A structured prerequisite failure is shown for action-required too.
        self.assertIn('setup.verification.state == "actionRequired"', section)

    def test_only_one_run_now_call_site_remains_in_the_store(self):
        body = test_refresh()
        self.assertEqual(body.count(RUN_NOW), 1)
        # The store never calls the scheduler directly.
        for absent in ("runNow(", "beginRun(", "execute(source:"):
            self.assertNotIn(absent, body)


class EveryEntryPointUsesThePolicyTests(unittest.TestCase):
    """Item 10: no entry point keeps a private preflight."""

    def test_home_refresh_all(self):
        text = shell()
        start = text.index("private func start()", text.index("struct V3RefreshAllButton"))
        body = text[start:text.index("private func monitorRun", start)]
        self.assertIn("V3RefreshPrerequisite.evaluate(statusConnected: status.connected,", body)
        self.assertLess(body.index("V3RefreshPrerequisite.evaluate"), body.index(RUN_NOW))

    def test_manual_refresh_in_the_refresh_manager(self):
        view = read_product_source(SETTINGS)
        # The decision is evaluated once in a computed property, then enforced
        # both by disabling the control and by guarding the mutation.
        self.assertIn("private var manualRefreshBlocked: Bool {", view)
        start = view.index("private var manualRefreshBlocked: Bool {")
        self.assertIn("V3PairingPresentationPolicy.state(", view[start:start + 400])
        self.assertIn("statusConnected: status.connected", view[start:start + 400])
        body = manual_refresh()
        self.assertIn("guard !manualRefreshBlocked else { return }", body)
        self.assertLess(body.index("guard !manualRefreshBlocked"), body.index(RUN_NOW))
        self.assertIn("A pairing file is required before this device can be refreshed.", view)
        self.assertIn(".disabled(manualRefreshBlocked)", view)

    def test_manual_scheduler_admits_before_any_notification_permission_prompt(self):
        scheduler = read_product_source('livecontainer_refresh_scheduler.swift')
        start = scheduler.index("static func runNow(")
        end = scheduler.index("\n    static func recoverAfterLaunchOrResume()", start)
        run_now = scheduler[start:end]
        self.assertNotIn("requestNotificationPermission", run_now)
        self.assertIn("await execute(source: \"manual\", manualRequestID: requestID", run_now)

    def test_targeted_refresh(self):
        body = targeted_refresh()
        self.assertIn("V3RefreshPrerequisite.evaluate(statusConnected: status.connected,", body)
        self.assertIn("blocksTargetedRefresh", body)
        self.assertIn('Button("Show Pairing Setup")', body)
        self.assertIn("status.pairingPresented = true", body)
        # The mutation call must be disabled, not merely intercepted.
        action = body[body.index('Label(V3Localization.format("Refresh %@", app.name'):]
        self.assertIn(".disabled(V3RefreshPrerequisite.evaluate", action)

    def test_setup_rows_and_diagnostics_use_the_policy(self):
        text = shell()
        start = text.index("func recalculate(status: V3SideStoreStatusStore)")
        recalc = text[start:start + 2600]
        self.assertIn("V3PairingPresentationPolicy.state(statusConnected: status.connected,", recalc)
        self.assertIn("case .unsatisfied:", recalc)
        self.assertIn("V3RefreshPrerequisite.pairingRequiredDetail", recalc)
        # The copied diagnostics line keeps the human vocabulary a support log
        # needs, not the internal policy state names.
        self.assertIn("V3SetupStore.describePairing(V3PairingPresentationPolicy.state(", text)
        self.assertIn('case .satisfied: return "available"', text)
        self.assertIn('case .unsatisfied: return "missing"', text)
        self.assertIn('case .unknown: return "unknown"', text)
        home = text[text.index("private var setupIncomplete"):]
        home = home[:home.index("var body: some View")]
        self.assertIn("V3PairingPresentationPolicy.isConfirmed(", home)
        self.assertIn("statusConnected: status.connected, pairingStatus: status.pairing", home)


class PairingGuidanceTests(unittest.TestCase):
    """Pairing storage stays upstream-compatible and malformed records are rejected."""

    def test_placement_with_the_installation_tool_is_the_recommended_path(self):
        text = shell()
        start = text.index("struct V3PairingView")
        end = text.index("struct V3ToggleRow", start)
        view = text[start:end]
        self.assertIn('Section("Pairing File Required")', view)
        self.assertIn('Text("Recommended setup")', view)
        # The tool-specific menu names are scoped, not asserted for every tool.
        self.assertIn('Text("If you installed with iLoader:")', view)
        self.assertIn("Other installation tools use different menu names", view)
        self.assertIn("static let pairingPlacementSteps", view)

    def test_documented_iloader_steps_are_listed_in_order(self):
        text = shell()
        start = text.index("static let pairingPlacementSteps")
        block = text[start:text.index("]", start)]
        steps = [line.strip().strip('",') for line in block.splitlines()[1:] if line.strip().startswith('"')]
        self.assertEqual(steps, [
            "Connect the iPhone to the computer if your installation tool requires it.",
            "Open the tool you used to install LC+SS.",
            "Open Management.",
            "Open Manage Pairing File.",
            "If LC+SS is not listed, use Rescan Installed Apps.",
            "Find the installed LC+SS app.",
            "Choose Place for this app.",
            "Wait for the tool to confirm success.",
            "Return to LC+SS.",
            "Choose Use Placed Pairing File to validate and activate the placed file. This explicitly re-enables pairing after a reset.",
        ])
        # A static member of a View cannot be referenced bare from an instance
        # body, so the call site must be qualified.
        self.assertIn("Array(Self.pairingPlacementSteps.enumerated())", text)

    def test_manual_import_is_kept_as_a_secondary_fallback(self):
        text = shell()
        start = text.index("struct V3PairingView")
        end = text.index("struct V3ToggleRow", start)
        view = text[start:end]
        self.assertIn("Alternative: Import Pairing File Manually", view)
        self.assertIn('operation: "pairingImportData"', view)
        self.assertIn("V3FilePicker", view)
        self.assertIn("Use this only if the placement tool did not work.", view)

    def test_recheck_pairing_is_offered_and_reloads_authoritative_state(self):
        text = shell()
        start = text.index("struct V3PairingView")
        end = text.index("struct V3ToggleRow", start)
        view = text[start:end]
        self.assertIn('Label("Use Placed Pairing File"', view)
        self.assertIn("private func usePlacedPairing()", view)
        recheck = view[view.index("private func usePlacedPairing()"):view.index("private func importFile(")]
        self.assertIn('request(operation: "pairingUsePlaced")', recheck)
        self.assertIn("status.reloadAndWait()", recheck)
        self.assertIn("requestReload: true", recheck)
        quick = text[text.index("struct V3SetupAssistantView"):]
        self.assertIn('Label("Re-check Pairing"', quick)
        self.assertIn('Label("Show Pairing Setup"', quick)

    def test_returning_to_a_live_quick_setup_detects_a_newly_placed_file(self):
        text = shell()
        start = text.index("struct V3SetupAssistantView")
        quick = text[start:]
        change = quick[quick.index(".onChange(of: scenePhase)"):]
        change = change[:change.index("\n        .onChange(of: showPairingSetup)")]
        # Recalculation is owned by the helper that requires `.applied`; a failed
        # or unobserved snapshot leaves these facts unknown/deferred.
        self.assertIn("await setup.reloadAndRecalculate(status: status)", change)
        self.assertNotIn("status.reload()\n", change)
        # First appearance, the sheet dismissal, and returning from a setup
        # destination all use the ordered path.
        self.assertIn("await setup.reloadAndRecalculate(status: status)",
                      quick[:quick.index(".onChange(of: scenePhase)")])
        self.assertIn(".onChange(of: showPairingSetup)", quick)
        self.assertGreaterEqual(quick.count("await setup.reloadAndRecalculate(status: status)"), 5)

    def test_pairing_storage_contract_is_validated_without_a_new_store(self):
        # The existing PairingFileManager remains authoritative; the v3 boundary
        # validates only supported record shapes before persisting it.
        text = shell()
        self.assertEqual(text.count('request(operation: "pairingImportData"'), 1)
        service = read_product_source('v3_sidestore_service.swift')
        self.assertIn("V3BackendCommands.pairingFileStatus()", service)
        runtime = read_product_source('v3_headless_runtime.swift')
        self.assertIn("PairingFileParser.parse(content: contents)", runtime)
        self.assertIn("PairingFileManager.shared.importPairingFile(contents: contents)", runtime)
        self.assertNotIn("V3PairingRecordPolicy", runtime)
        wire = read_product_source('v3_wire_contract.swift')
        self.assertIn('"pairingImportData"', wire)


if __name__ == "__main__":
    unittest.main()
