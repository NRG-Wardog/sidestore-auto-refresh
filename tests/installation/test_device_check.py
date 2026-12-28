"""SideStore cannot always tell how an installation ended. The person looks at the phone, and that closes
the attempt: it is never called a success, never repeated, and never locks the app for good."""
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.installation.test_connection_guide import LANGUAGES, MODEL, SHELL, catalog
from tests.owner_source import owner_source
from tests.support.local_signin_owner_runtime import declaration
from tests.support.product_sources import ProductSource

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / 'tests/fixtures/v3_device_check_harness.swift'
# What SwiftUI hands to the screen, handed over by the test.
FROM_OUTSIDE = {
    'struct V3OperationSheet: View {': '@MainActor struct V3OperationSheet {',
    '    @Environment(\\.locale) private var displayLocale\n': '    let displayLocale: Locale\n',
    '    @EnvironmentObject private var status: V3SideStoreStatusStore\n': '    let status: V3SideStoreStatusStore\n',
    '    @Environment(\\.dismiss) private var dismiss\n': '    let dismiss: () -> Void\n    let closed: Flag\n'}


class DeviceCheckTests(unittest.TestCase):
    def sheet(self):
        return declaration(owner_source(SHELL), 'struct V3OperationSheet: View {')

    def screen(self):
        """The source of the screen without its layout."""
        sheet = self.sheet()
        sheet = sheet.replace(declaration(sheet, 'var body: some View {'), '')
        for line, stand_in in FROM_OUTSIDE.items():
            self.assertEqual(sheet.count(line), 1, line)
            sheet = sheet.replace(line, stand_in)
        return re.sub(r'\bprivate (?=var |func |struct |let )', '', sheet)

    def test_a_checked_device_closes_the_attempt(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        shell, strings = owner_source(SHELL), catalog()
        harness = HARNESS.read_text(encoding='utf-8')
        self.assertEqual(harness.count('// SCREEN CODE\n\n'), 1)
        sources = {'Contract': '\n'.join(ProductSource(name).read_text() for name in (
            'v3_wire_contract.swift', 'combined_failure.swift', 'v3_behavioral_primitives.swift', 'livecontainer_vpn_recovery.swift'))}
        sources.update({Path(path).stem: owner_source(path).replace('import SideStoreSupport\n', '') for path in (
            'LiveContainerSwiftUI/Models/V3SignInReport.swift', 'LiveContainerSwiftUI/Utilities/V3Localization.swift', MODEL)})
        sources['Shell'] = 'import Foundation\n' + '\n'.join(declaration(shell, start) for start in (
            'struct V3SetupStepState: Equatable {', 'enum V3SetupConnectionCopy: String, CaseIterable {',
            'struct V3OperationRequest: Identifiable {'))
        sources['Service'] = 'import Foundation\nimport CoreFoundation\n' + declaration(
            owner_source('AltStore/AppDelegate.swift', 'SideStore'), 'enum V3DirectInstallEvidencePolicy {')
        sources['Screen'] = harness.replace('// SCREEN CODE\n\n', self.screen() + '\n\n')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, source in sources.items():
                (root / f'{name}.swift').write_bytes(source.encode('utf-8'))
            bundle = root / 'texts.bundle'
            for language in LANGUAGES:
                folder = bundle / f'{language}.lproj'
                folder.mkdir(parents=True)
                (folder / 'Localizable.strings').write_bytes(plistlib.dumps({
                    key: row['localizations'][language]['stringUnit']['value'] for key, row in strings.items()
                    if 'stringUnit' in row.get('localizations', {}).get(language, {})}))
            (bundle / 'Info.plist').write_bytes(plistlib.dumps({
                'CFBundleIdentifier': 'test.device-check', 'CFBundleDevelopmentRegion': 'en',
                'CFBundlePackageType': 'BNDL'}))
            built = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library',
                                    *(str(root / f'{name}.swift') for name in sources), '-o', str(root / 'harness')],
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(root / 'harness'), str(bundle)], capture_output=True, text=True,
                                    encoding='utf-8', timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('V3_DEVICE_CHECK PASS', result.stdout)

    def test_the_layout_shows_what_the_test_above_reads(self):
        body = declaration(self.sheet(), 'var body: some View {')
        self.assertRegex(body, r'if reconciling \{\s+V3LocalizedText\("Checking result\.\.\."\)[^}]+\} else if let unconfirmedResult \{')
        self.assertRegex(body, r'isRunning \? \(state == "cancelling" \? "Cancelling\.\.\." : "Cancel"\) :\s+'
                               r'\(completionAwaitingSettlement \? "Reconcile" : "Done"\)')
        button = body[body.index('ToolbarItem(placement: .cancellationAction) {'):]
        order = ['cancelAttempt()', '} else if completionAwaitingSettlement {', 'confirmUncertainRetirement = true',
                 '} else {', 'acknowledgeAndDismiss()']
        self.assertEqual(sorted(map(button.index, order)), list(map(button.index, order)))
        self.assertIn('Button("I checked; restart SideStore", role: .destructive) {\n'
                      '                confirmUncertainOperationAfterDeviceCheck()\n', body)
        # One explanation, not two.
        self.assertEqual(body.count('V3LocalizedText(whatToDo)'), 1)
        self.assertNotIn('V3OperationReconciliationPolicy.explanation(', body)


if __name__ == '__main__':
    unittest.main()
