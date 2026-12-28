from tests.support.product_sources import ProductSource
from tests.owner_source import owner_source
"""Execute crash/recreate and dispatch/terminal operation recovery interleavings."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from tests.support import handoff_slices
import unittest

ROOT = Path(__file__).resolve().parents[2]
SWIFTC = shutil.which("swiftc")


class V3OperationRecoveryTests(unittest.TestCase):
    def test_durable_operation_lease_survives_process_recreation(self):
        if not SWIFTC:
            self.skipTest("Swift compiler unavailable; behavioral harness runs in macOS CI")
        wire = (ProductSource('v3_wire_contract.swift')).read_text(encoding="utf-8")
        failure = (ProductSource('combined_failure.swift')).read_text(encoding="utf-8")
        primitives = (ProductSource('v3_behavioral_primitives.swift')).read_text(encoding="utf-8")
        harness = (ROOT / "tests/fixtures/v3_operation_recovery_harness.swift").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as temporary:
            main = Path(temporary) / "main.swift"
            executable = Path(temporary) / "operation-recovery"
            main.write_text(wire + "\n" + failure + "\n" + primitives + "\n" + harness, encoding="utf-8")
            compiled = subprocess.run([SWIFTC, "-parse-as-library", str(main), "-o", str(executable)],
                capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("V3_OPERATION_RECOVERY_PASS", result.stdout)

    def test_production_journal_persistence_and_process_lock_with_temporary_root(self):
        if not SWIFTC:
            self.skipTest("Swift compiler unavailable; executable journal harness runs in macOS CI")
        handoff = (ProductSource('v3_secret_handoff.swift')).read_text(encoding="utf-8")
        template = (ROOT / "scripts/templates/v3_secret_handoff.swift").read_text(encoding="utf-8")
        service = (ProductSource('v3_sidestore_service.swift')).read_text(encoding="utf-8")
        runtime = (ProductSource('v3_headless_runtime.swift')).read_text(encoding="utf-8")
        # Slices come from one shared helper: index arithmetic repeated across
        # harnesses broke each of them once when a declaration gained an access
        # level. The lock comes from the SSA template, the same projection the
        # build applies, so the harness exercises its bounded API with the
        # SideStore journal.
        lock = handoff_slices.lock(template) + handoff_slices.without_policy(handoff)
        error = ""
        journal_start = service.index("private enum V3DirectMutationRecoveryPhase:")
        journal_end = service.index("\n// V3_NATIVE_CALLBACK_GATE_V1", journal_start)
        journal = service[journal_start:journal_end]
        settings_start = runtime.index("    static let boolSettings:")
        settings_end = runtime.index("\n\n    static func settingsGet()", settings_start)
        settings_metadata = "enum V3BackendCommands {\n" + runtime[settings_start:settings_end] + "\n}"
        fixture = (ROOT / "tests/fixtures/v3_operation_recovery_journal_harness.swift").read_text(encoding="utf-8")
        wire = (ProductSource('v3_wire_contract.swift')).read_text(encoding="utf-8")
        failure = (ProductSource('combined_failure.swift')).read_text(encoding="utf-8")
        primitives = (ProductSource('v3_behavioral_primitives.swift')).read_text(encoding="utf-8")
        injected_imports = "import Foundation\n#if canImport(Darwin)\nimport Darwin\n#elseif canImport(Glibc)\nimport Glibc\n#endif\n"
        shared = (ProductSource('v3_shared_app_group.swift')).read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as temporary:
            main = Path(temporary) / "journal-main.swift"
            executable = Path(temporary) / "journal-harness"
            # The journal resolves the runtime App Group through the same
            # identity the host and the service use, so the real resolver is
            # compiled here rather than a stand-in.
            main.write_text(injected_imports + wire + "\n" + failure + "\n" + primitives + "\n" + shared +
                "\nenum V3IPAStaging { static let sideStoreAppGroupIdentifier = \"group.com.SideStore.SideStore\" }\n" +
                settings_metadata + "\n" + lock + "\n" + error + "\n" + journal + "\n" + fixture,
                encoding="utf-8")
            compiled = subprocess.run([SWIFTC, "-parse-as-library", str(main), "-o", str(executable)],
                capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("V3_OPERATION_RECOVERY_JOURNAL_PASS", result.stdout)

    def test_process_lock_bounded_wait_contract(self):
        template = (ROOT / "scripts/templates/v3_secret_handoff.swift").read_text(encoding="utf-8")
        service = (ProductSource('v3_sidestore_service.swift')).read_text(encoding="utf-8")
        keychain = (ProductSource('embedded_shared_keychain.swift')).read_text(encoding="utf-8")

        lock = handoff_slices.lock(template)
        # Bounded acquisition is opt-in; the default stays the blocking flock
        # that callers which cannot fail safely still depend on.
        self.assertIn("struct WaitPolicy {", lock)
        self.assertIn("static let bounded = WaitPolicy(timeout: 5)", lock)
        self.assertIn("wait: WaitPolicy? = nil", lock)
        self.assertIn("guard flock(descriptor, LOCK_EX) == 0 else {", lock)
        self.assertIn("flock(descriptor, LOCK_EX | LOCK_NB)", lock)
        self.assertIn("Task.isCancelled", lock)
        self.assertIn("throw CancellationError()", lock)
        self.assertIn("osStatus: Int32(ETIMEDOUT)", lock)
        # LOCK_UN is deferred only after the acquisition branch returned.
        self.assertLess(lock.index("try acquire(descriptor"), lock.index("flock(descriptor, LOCK_UN)"))
        acquire = lock[lock.index("private static func acquire("):]
        self.assertNotIn("LOCK_UN", acquire)

        # Every call site in the service that takes the lock names the same
        # bounded policy. The journal is the one in this product slice; the
        # handoff entry points live in the host template and keep their
        # existing blocking behavior until that owner opts in.
        calls = []
        offset = 0
        while True:
            start = service.find("V3AppGroupProcessLock.withLock", offset)
            if start < 0:
                break
            calls.append(service[start:service.index("{", start)])
            offset = start + 1
        self.assertTrue(calls)
        for call in calls:
            # A call site may still be on an older pin, but one that opts in
            # must use the bounded policy rather than an ad-hoc timeout.
            if "wait:" in call:
                self.assertEqual(call.count("wait:"), call.count("wait: .bounded"), call)

        # The Keychain transaction entry point is deliberately unbounded: its
        # read/write wrappers turn a lock error into a missing value or a
        # logged no-op, so a timeout there could be mistaken for stored state.
        self.assertIn("LCSharedKeychainFileLock.withLock(appGroup: installedAppGroup)", keychain)
        self.assertNotIn("wait:", keychain)

    def test_preservation_portal_identity_diagnostics_are_finite_and_row_bounded(self):
        host = owner_source("SideStoreSupport/SideStore.swift", "LiveContainer")
        service = owner_source("AltStore/AppDelegate.swift", "SideStore")
        selection = owner_source("SideStore/Core/Operations/PipelineOperations/RefreshAppOperation.swift", "SideStore")

        def declaration(text, signature):
            # A Set literal, not a brace-bodied declaration.
            start = text.index(signature)
            return text[start:text.index("]", start) + 1]

        signature = "public static let preservationPortalIdentityKinds: Set<String> = ["
        host_kinds = declaration(host, signature)
        service_kinds = declaration(service, signature)
        self.assertEqual(host_kinds, service_kinds, "host and service portal identity vocabulary drifted")
        tokens = re.findall(r'"(\w+)"', host_kinds)
        self.assertEqual(len(tokens), 14)
        self.assertEqual(len(set(tokens)), len(tokens))

        def portal_block(source):
            start = source.index("let portalSuffix: String")
            return source[start:source.index("lines.append", start)]

        def bounded_copy(source):
            # The reason is only emitted after the finite-vocabulary check.
            block = portal_block(source)
            return "preservationPortalIdentityKinds.contains(reason)" in block and \
                "preservation_portal_identity=" in block

        self.assertTrue(bounded_copy(host))
        block = portal_block(host)
        mutated = host.replace(block, block.replace(
            "preservationPortalIdentityKinds.contains(reason)", "true", 1), 1)
        self.assertNotEqual(mutated, host)
        self.assertFalse(bounded_copy(mutated), "an unbounded reason must be rejected")

        self.assertIn("preservationPortalIdentityUnavailable", selection)
        self.assertIn("reason == .preservationPortalIdentityUnavailable, scope == .nonHost", selection)
        # Every unexpectedProfileKeys throw site names its own finite invariant.
        for token in ("duplicateTargetExtensionKey", "installedExtensionMismatch", "missingTargetExtension",
                      "duplicateExtensionProfile", "profileInventoryMismatch"):
            self.assertIn('rejection: "' + token + '"', selection)
        self.assertEqual(selection.count("throw selectionFailure(.unexpectedProfileKeys, rejection:"), 5)

    def test_uncertain_installation_never_offers_an_unconditional_retry(self):
        for path in ("LiveContainerSwiftUI/Views/V3UnifiedShell.swift",
                     "SideStoreSupport/SideStore.swift"):
            with self.subTest(path=path):
                source = owner_source(path, "LiveContainer")
                details = source[source.index("struct V3OperationFailureDetails {"):]
                disposition = details[details.index("var retryDisposition"):]
                disposition = disposition[:disposition.index("\n    }")]
                self.assertIn("if retryable == false", disposition)
                self.assertIn("if requiresReconciliation { return .blocked }", disposition)
                self.assertLess(disposition.index("retryable == false"),
                                disposition.index("requiresReconciliation"))
                policy = source[source.index("enum V3MutationReconciliationPolicy {"):]
                policy = policy[:policy.index("\n}")]
                for operation in ('"install"', '"update"', '"installURL"',
                                  '"installSharedIPA"', '"refresh"'):
                    self.assertIn(operation, policy)
                for stage in ("installation", "refreshVerification", "persistence"):
                    self.assertIn("CombinedFailure.Stage." + stage + ".rawValue", policy)

    def test_blocked_mutation_reconciles_before_retrying(self):
        shell = owner_source("LiveContainerSwiftUI/Views/V3UnifiedShell.swift", "LiveContainer")
        sheet = shell[shell.index("struct V3OperationSheet: View {"):]
        self.assertIn("showsReconciliationAction", sheet)
        self.assertIn('request(operation: "opRecoveryReconcile"', sheet)
        reconcile = sheet[sheet.index("private func confirmUncertainOperationAfterDeviceCheck()"):]
        reconcile = reconcile[:reconcile.index("private func finishReconciliationAfterRetirement()")]
        self.assertIn('request(operation: "opPoll", target: sessionID)', reconcile)
        self.assertIn("V3OperationReconciliationPolicy.readback", reconcile)
        self.assertIn("V3OperationReconciliationPolicy.mayStartNewAttempt", sheet)
        # A proven terminal readback releases uncertainty ownership. Without one the
        # exact session stays blocked until SideStore accepted the device check of the
        # person and nothing says that the work still goes on (test_device_check runs it).
        self.assertIn("case .completed, .settledFailure:", reconcile)
        self.assertIn("case .uncertain, .unavailable:", reconcile)
        self.assertNotIn("if readback != .uncertain", reconcile)
        unproven = reconcile[reconcile.index("case .uncertain, .unavailable:"):]
        checked = unproven.index("guard V3DeviceCheck.closes(accepted: deviceCheckAccepted, answered: readback != .unavailable,")
        self.assertLess(checked, unproven.index("else { break }"))
        self.assertLess(unproven.index("else { break }"), unproven.index("uncertainSessionID = nil"))
        # Closed this way it is neither a success nor a retry.
        self.assertIn("retryBlocked = !V3OperationReconciliationPolicy.mayStartNewAttempt(readback)", unproven)
        self.assertEqual(unproven.count('state = "completed"'), 1)
        self.assertLess(unproven.index("} else if readback == .completed {"), unproven.index('state = "completed"'))
        # The refresh path reuses refreshAdmissionReconcile and reports the
        # recovered ledger state instead of claiming a renewed app.
        self.assertIn("status.reconcileLostRefreshAfterDeviceCheck()", shell)
        self.assertIn("Recovered run state:", shell)

    def test_delayed_reconciliation_cannot_clear_a_newer_recovery(self):
        shell = owner_source("LiveContainerSwiftUI/Views/V3UnifiedShell.swift", "LiveContainer")
        start = shell.index("enum V3RecoveryCompletionPolicy {")
        end = shell.index("\n    }", start) + len("\n    }")
        policy = shell[start:end]
        durable = shell[shell.index("func reconcileDurableOperationAfterDeviceCheck()"):]
        durable = durable[:durable.index("func operationReadback")]
        refresh = shell[shell.index("func reconcileLostRefreshAfterDeviceCheck()"):]
        refresh = refresh[:refresh.index("func inspectDirectRecovery")]
        for function, assignment in ((durable, "unresolvedOperationRecovery = nil"),
                                     (refresh, "unresolvedRefreshRecoveryRunID = nil")):
            clear = function.index(assignment)
            # Identity is checked before the hold is cleared.
            self.assertLess(function.rindex("V3RecoveryCompletionPolicy.owns", 0, clear), clear)
            # Stale failures and notices cannot overwrite a newer recovery.
            for branch in ("catch let failure as CombinedFailure", "} catch {"):
                branch_start = function.index(branch)
                self.assertIn("V3RecoveryCompletionPolicy.owns", function[branch_start:branch_start + 600])
        if not SWIFTC:
            self.skipTest("Swift compiler unavailable; the policy executes in macOS CI")
        with tempfile.TemporaryDirectory() as temporary:
            main = Path(temporary) / "main.swift"
            executable = Path(temporary) / "completion"
            main.write_text(policy + '''
@main struct CompletionChecks {
    static func main() {
        precondition(!V3RecoveryCompletionPolicy.owns(current: "B", captured: "A"),
                     "a delayed completion must not clear a newer recovery")
        precondition(V3RecoveryCompletionPolicy.owns(current: "A", captured: "A"))
        precondition(!V3RecoveryCompletionPolicy.owns(current: nil, captured: "A"))
        precondition(!V3RecoveryCompletionPolicy.owns(current: "", captured: ""))
        print("V3_RECOVERY_COMPLETION_PASS")
    }
}
''', encoding="utf-8")
            compiled = subprocess.run([SWIFTC, "-parse-as-library", str(main), "-o", str(executable)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("V3_RECOVERY_COMPLETION_PASS", result.stdout)

    def test_executable_journal_slice_keeps_v1_and_v2_production_declarations(self):
        service = (ProductSource('v3_sidestore_service.swift')).read_text(encoding="utf-8")
        start = service.index("private enum V3DirectMutationRecoveryPhase:")
        end = service.index("V3_NATIVE_CALLBACK_GATE_V1", start)
        journal = service[start:end]
        for declaration in (
            "private enum V3DirectMutationRecoveryHash",
            "private struct V3DirectMutationRecoveryRecord",
            "private enum V3ServiceRecoveryFileRecord",
            "private enum V3OperationRecoveryJournal",
        ):
            with self.subTest(declaration=declaration):
                self.assertIn(declaration, journal)

    def test_host_and_service_use_journal_before_dispatch_and_preserve_ipa(self):
        service = (ProductSource('v3_sidestore_service.swift')).read_text(encoding="utf-8")
        shell = (ProductSource('v3_unified_shell.swift')).read_text(encoding="utf-8")
        wire = (ProductSource('v3_wire_contract.swift')).read_text(encoding="utf-8")
        self.assertIn("operation: \"opRecoveryPrepare\"", shell)
        self.assertIn('"opRecoveryPrepare", "opRecoveryReconcile"', wire)
        self.assertIn('case "opRecoveryPrepare":', wire)
        self.assertIn('case "opRecoveryReconcile", "refreshAdmissionReconcile":', wire)
        self.assertIn("V3AppGroupProcessLock.withLock", service)
        self.assertIn("V3OperationRecoveryJournal.reserve(sessionID: session", service)
        self.assertIn("V3OperationRecoveryJournal.beginDispatch(sessionID: session", service)
        self.assertIn("settleOperationRecoveryIfTerminal", service)
        self.assertIn("clearPreparedOperationRecoveryIfProven", service)
        self.assertIn("clearPreparedAfterConfirmedCancellation", service)
        self.assertIn("lease?.stagedIPAToken", service)
        self.assertIn("response[\"operationRecovery\"] = safeRecovery", service)
        self.assertIn("refreshAdmission.ownerLost", service)
        self.assertIn("response[\"refreshRecovery\"]", service)
        self.assertIn('kind: "refreshAll"', service)
        self.assertIn("V3OperationRecoveryJournal.settleRefreshAdmission", service)
        self.assertIn("V3OperationRecoveryJournal.reconcileRefreshAdmissionAfterDeviceCheck", service)
        self.assertIn("recoveryDiscardUnreadable", service)
        self.assertIn("recoveryJournalUnreadable", service)
        self.assertIn('response["recoveryStorageFailure"] = recoveryStorageFailure.snapshotValue', service)
        self.assertIn("recoveryDiscardable: recoveryStorageFailure?.clearEligible == true", service)
        self.assertIn("V3ServiceRecoveryAdmissionPolicy.decide(", service)
        self.assertIn("V3OperationCancelKnownStartedPolicy.resolve(sessionID: target", service)
        self.assertIn('payload: ["state": terminalState, "admissionID": admissionID]',
                      (ProductSource('combined_refresh_handler.swift')).read_text(encoding="utf-8"))
        self.assertIn("reconcileDurableOperationAfterDeviceCheck", shell)
        self.assertIn("unresolvedOperationRecovery?.stagedIPAToken", shell)
        self.assertIn("reconcileLostRefreshAfterDeviceCheck", shell)
        self.assertIn("V3RecoveryStoragePresentationPolicy.confirmsCleared(", shell)
        bridge = (ProductSource('v3_service_bridge.swift')).read_text(encoding="utf-8")
        self.assertIn("V3RecoveryClearHostAdmissionPolicy.permits(", bridge)
        self.assertIn("explicitUnreadableRecoveryControl ||", bridge)
        self.assertIn("V3RecoveryOnlySnapshotPolicy.mayApplyFullStatus(", bridge)
        self.assertIn("operation: \"opPoll\"", shell)
        self.assertIn("propertyListRepresentation", service)
        self.assertIn("decodePropertyList", service)
        for anchor in ("func perform(_ operation:", "private func runMutation(",
                       "func beginInstallPicker(", "func stageSharedIPA("):
            start = shell.index(anchor)
            self.assertIn("rejectForUnresolvedRecovery()", shell[start:start + 1800])
        self.assertIn("ownerLost", (ProductSource('v3_behavioral_primitives.swift')).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
