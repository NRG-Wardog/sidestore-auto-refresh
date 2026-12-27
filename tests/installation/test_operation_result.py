"""A finished install or renewal is called done only when this device showed its result."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source
from tests.support.local_signin_owner_runtime import declaration
from tests.support.product_sources import ProductSource

ROOT = Path(__file__).resolve().parents[2]
SHELL = 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
GUIDE = 'LiveContainerSwiftUI/Models/V3ConnectionGuide.swift'
SERVICE = 'AltStore/AppDelegate.swift'
HARNESS = ROOT / 'tests/fixtures/v3_operation_result_harness.swift'
# The code of the operation screen that turns a finished reply into what a person reads.
SCREEN = ('private var stepState: String? {', 'private var unconfirmedResult: String? {',
          'private var completionAwaitingSettlement: Bool {', 'private func noteEvidence(',
          'private func applyCompletionSettlement(', 'private func showFinishedText(')


class OperationResultTests(unittest.TestCase):
    def sheet(self):
        return declaration(owner_source(SHELL), 'struct V3OperationSheet: View {')

    def test_what_a_person_reads_after_an_operation(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        sheet = self.sheet()
        harness = HARNESS.read_text(encoding='utf-8')
        self.assertEqual(harness.count('    // SCREEN CODE\n'), 1)
        bridge = declaration(owner_source('SideStoreSupport/SideStore.swift'), 'public final class V3ServiceBridge {')
        sources = {
            'Contract': '\n'.join(ProductSource(name).read_text() for name in (
                'v3_wire_contract.swift', 'combined_failure.swift', 'v3_behavioral_primitives.swift')),
            'Service': 'import Foundation\nimport CoreFoundation\n' + declaration(
                owner_source(SERVICE, 'SideStore'), 'enum V3DirectInstallEvidencePolicy {'),
            'Bridge': 'enum V3ServiceBridge {\n' + declaration(bridge, 'public static func strictBool(') + '\n}\n',
            'Check': declaration(owner_source(GUIDE), 'enum V3DeviceCheck {'),
            'Screen': harness.replace('    // SCREEN CODE\n', ''.join(
                '    ' + declaration(sheet, name) + '\n' for name in SCREEN))}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, source in sources.items():
                (root / f'{name}.swift').write_bytes(source.encode('utf-8'))
            built = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library',
                                    *(str(root / f'{name}.swift') for name in sources), '-o', str(root / 'harness')],
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(root / 'harness')], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('V3_OPERATION_RESULT PASS', result.stdout)

    def test_the_screen_shows_exactly_that_result(self):
        sheet = self.sheet()
        self.assertRegex(sheet, r'if let unconfirmedResult \{[^}]+\} else if state == "completed" \{\s+Label\("Completed"')
        self.assertEqual(sheet.count('Label("Completed"'), 1)
        # Every way to a finished operation goes through the same evidence and the same words.
        self.assertEqual(sheet.count('V3DirectProfileVerificationPolicy.confirms('), 1)
        self.assertEqual(sheet.count('completed successfully.'), 1)
        retry = declaration(sheet, 'private func retry() {')
        already = retry[retry.index('if disposition == .alreadyCompleted {'):]
        self.assertLess(retry.index('noteEvidence(reply)'), retry.index('if disposition == .alreadyCompleted {'))
        self.assertLess(already.index('showFinishedText(reply)'), already.index('recordRefresh('))
        # Closing the screen neither repeats nor changes a result that was shown and recorded before.
        close = declaration(sheet, 'private func acknowledgeAndDismiss() {')
        shown = declaration(close, 'if state != "completed" {')
        for name in ('noteEvidence(reply)', 'showFinishedText(reply)', 'recordRefresh(directRenewalOutcome?.rawValue ?? "completed", message)'):
            self.assertIn(name, shown)
            self.assertEqual(close.count(name), 1, name)
        # The renewal history gets the verdict, not a general "completed".
        self.assertEqual(sheet.count('recordRefresh("completed"'), 0)


if __name__ == '__main__':
    unittest.main()
