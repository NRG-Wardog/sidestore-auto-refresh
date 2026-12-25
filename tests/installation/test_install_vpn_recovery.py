"""An install connects LocalDevVPN as a refresh does, and its advice is always shown."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source
from tests.support.product_sources import ProductSource

ROOT = Path(__file__).resolve().parents[2]
HOST = 'LiveContainerSwiftUI/App/AppDelegate.swift'
SHELL = 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
LANGUAGES = {'en', 'he', 'ru', 'zh-Hans', 'zh-Hant'}


def declaration(source, signature):
    start = source.index(signature)
    depth = 0
    for index in range(source.index('{', start), len(source)):
        depth += {'{': 1, '}': -1}.get(source[index], 0)
        if source[index] == '}' and depth == 0:
            return source[start:index + 1]
    raise AssertionError('unterminated declaration: ' + signature)


class InstallVPNRecoveryTests(unittest.TestCase):
    def test_policy_and_guidance_execute_over_the_service_reply(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        host = owner_source(HOST)
        policies = '\n'.join(declaration(host, name) for name in (
            'enum LiveContainerVPNRefreshRecoveryPolicy {', 'enum LiveContainerVPNInstallRecoveryPolicy {'))
        source = '\n'.join((
            ProductSource('v3_wire_contract.swift').read_text(encoding='utf-8'),
            ProductSource('combined_failure.swift').read_text(encoding='utf-8'),
            ProductSource('v3_behavioral_primitives.swift').read_text(encoding='utf-8'), policies,
            (ROOT / 'tests/fixtures/v3_install_vpn_recovery_harness.swift').read_text(encoding='utf-8')))
        with tempfile.TemporaryDirectory() as directory:
            swift, binary = Path(directory) / 'harness.swift', Path(directory) / 'harness'
            swift.write_text(source, encoding='utf-8')
            built = subprocess.run([compiler, '-parse-as-library', str(swift), '-o', str(binary)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('V3_INSTALL_VPN_RECOVERY_PASS', result.stdout)

    def test_operation_screen_runs_one_handoff_and_never_queues_a_refresh(self):
        sheet = declaration(owner_source(SHELL), 'struct V3OperationSheet: View {')
        failed = sheet[sheet.index('        case "failed":\n            let failure ='):]
        failed = failed[:failed.index('        default: break')]
        self.assertLess(failed.index('retryBlocked = '), failed.index('permitsRecovery('))
        self.assertIn('if !retryBlocked, LiveContainerVPNInstallRecoveryPolicy.permitsRecovery(', failed)
        handoff = declaration(sheet, 'private func connectVPNAndRetry(')
        order = ['vpnActivationAttempted = true', 'enableInForeground(runID: sessionID, resumesRefresh: false)',
                 'settleAfterActivation(ownsRun: ownsAttempt)', 'guard ownsAttempt()', 'retry()']
        self.assertEqual(sorted(map(handoff.index, order)), list(map(handoff.index, order)))
        self.assertEqual(sheet.count('connectVPNAndRetry('), 2)
        # Only a tap on Retry gives a new attempt another handoff.
        self.assertEqual(len(re.findall(r'(?<!var )vpnActivationAttempted = false', sheet)), 1)
        self.assertIn('vpnActivationAttempted = false\n        retry()',
                      declaration(sheet, 'private func retryFromButton()'))
        # A relaunch with the refresh marker starts a refresh; an install leaves none.
        activation = declaration(owner_source(HOST), 'static func enableInForeground(')
        self.assertEqual(activation.count('forKey: pendingKey'), 1)
        self.assertIn('if resumesRefresh { defaults.set(marker, forKey: pendingKey) }', activation)

    def test_every_fixed_recovery_sentence_is_translated(self):
        shell = owner_source(SHELL)
        shown = declaration(declaration(shell, 'struct V3OperationFailureDetails {'),
                            'var recommendedAction: String {')
        shown += declaration(shell, 'enum V3OperationReconciliationPolicy {')
        shown += declaration(owner_source(HOST), 'static func advice(')
        sentences = set(re.findall(r'return (?:\w+ \?\? )?"([^"\\]* [^"\\]*)"', shown))
        sentences |= set(re.findall(r'whatToDo = "([^"\\]+)"',
                                    declaration(shell, 'private func connectVPNAndRetry(')))
        self.assertGreater(len(sentences), 40)
        catalog = json.loads(owner_source('Resources/Localizable.xcstrings'))['strings']
        missing = [text for text in sorted(sentences) if not LANGUAGES <= {
            language for language, entry in catalog.get(text, {}).get('localizations', {}).items()
            if entry['stringUnit']['value'].strip()}]
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
