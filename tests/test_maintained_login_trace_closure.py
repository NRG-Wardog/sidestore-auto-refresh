"""Real login-diagnostic source closure; mocked build assembly is not UI proof."""
import hashlib
import json
import os
import plistlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import run_issue25_rendering as legacy
import run_p0_signin_rendering as renderer
import p2_localization_contract as localization_contract


class LoginTraceClosureTests(unittest.TestCase):
    def setUp(self):
        configured = os.environ.get('MAINTAINED_LIVE_CONTAINER_TEST_SOURCE')
        self.live = Path(configured) if configured else ROOT / 'work/LiveContainer'
        self.shell = self.live / 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
        self.support = self.live / 'SideStoreSupport/SideStore.swift'
        if not self.shell.is_file() or not self.support.is_file():
            self.fail('Required acquired maintained LiveContainer source is missing at '
                      + str(self.live) + '. Set MAINTAINED_LIVE_CONTAINER_TEST_SOURCE '
                      'to the reviewed owner checkout; this source-closure gate cannot '
                      'run against builder templates or without acquired owner sources.')
        self.support_text = self.support.read_text()
        self.shell_text = self.shell.read_text()
        if 'V3LoginDiagnosticSnapshot' not in self.shell_text + self.support_text:
            self.fail('Required current host login-stage diagnostics are missing')
        self.snapshot = renderer.declaration(self.support_text, 'public struct V3LoginDiagnosticSnapshot')
        self.sources, self.hashes = renderer.extract_sources(self.shell, ROOT / 'scripts/templates')

    def test_exact_snapshot_parser_wire_bounds_and_render_policy_are_compiled_together(self):
        combined = self.sources['CombinedFailure.swift']
        self.assertIn(self.snapshot, combined)
        self.assertEqual(self.hashes['V3LoginDiagnosticSnapshot'], hashlib.sha256(self.snapshot.encode()).hexdigest())
        self.assertEqual(self.hashes['maintained-source/SideStoreSupport/SideStore.swift'], renderer.digest(self.support))
        self.assertIn('V3LoginDiagnosticSnapshot.boundingWire(result)', combined)
        self.assertIn('V3LoginDiagnosticSnapshot(encoded:', combined)
        self.assertIn('maximumBytes = 2048', self.snapshot)
        self.assertIn('maximumWireBytes = 4096', self.snapshot)
        self.assertIn('maximumEvents = 128', self.snapshot)
        for name in ('V3TemporaryADIConsumption', 'V3TemporaryAnisetteTrace', 'LCAnisettePairError'):
            kind = 'enum' if name == 'LCAnisettePairError' else 'struct'
            self.assertIn(renderer.declaration(self.support_text, 'public ' + kind + ' ' + name), combined)
        policy = renderer.declaration(self.shell_text, 'enum V3AuthFailureDiagnosticsPolicy')
        self.assertIn(policy, self.sources['V3AuthFailureDiagnosticsPolicy.swift'])
        self.assertIn('V3LoginDiagnosticSnapshot.init(encoded:)', policy)
        compiled = '\n'.join(text for name, text in self.sources.items() if name.endswith('.swift'))
        self.assertEqual(compiled.count('public struct V3LoginDiagnosticSnapshot'), 1)
        self.assertFalse(any(key.startswith('production-template/') for key in self.hashes))
        fixture = (ROOT / 'tests/fixtures/p0_signin_app.swift').read_text()
        self.assertNotRegex(fixture, r'\b(?:struct|enum|class)\s+V3(?:LoginDiagnosticSnapshot|TemporaryADIConsumption|TemporaryAnisetteTrace)\b')

    def test_view_and_store_members_are_verbatim_with_complete_fixture_state(self):
        view = renderer.declaration(self.shell_text, 'struct V3SignInView')
        self.assertEqual(self.sources['V3SignInView.production.txt'], view)
        self.assertEqual(self.hashes['V3SignInView.full-production'], hashlib.sha256(view.encode()).hexdigest())
        for signature in renderer.VIEW_MEMBERS:
            actual = renderer.member(view, signature)
            self.assertIn(actual, self.sources['V3SignInView.swift'])
            self.assertEqual(self.hashes['V3SignInView.' + signature], hashlib.sha256(actual.encode()).hexdigest())
        store = renderer.declaration(self.shell_text, 'final class V3AuthStore')
        retained = self.sources['V3AuthStoreDiagnostics.swift']
        copied = renderer.declaration(retained, 'extension V3AuthStore')
        for signature in ('static func failureMessage', 'static func failureDetails', 'func diagnostics', 'private func nextStep'):
            self.assertIn(renderer.member(store, signature), copied)
        # The types the copied text reads are production's own as well.
        report = self.live / renderer.SIGNIN_REPORT
        self.assertIn(renderer.declaration(report.read_text(), 'struct V3SignInReport'), retained)
        self.assertEqual(self.hashes['maintained-source/' + renderer.SIGNIN_REPORT], renderer.digest(report))
        for signature in renderer.REPORT_DECLARATIONS:
            self.assertIn(renderer.declaration(self.shell_text, signature), retained)
        providers = self.live / renderer.PROVIDERS
        self.assertEqual(self.hashes['maintained-source/' + renderer.PROVIDERS], renderer.digest(providers))
        for signature in renderer.PROVIDER_DECLARATIONS:
            self.assertIn(renderer.declaration(providers.read_text(), signature), retained)
        # Detect state dependencies introduced into a retained production member.
        # Do not "fix" such drift by deleting the member or inventing diagnostics.
        required = set(re.findall(r'\bauth\.([A-Za-z_]\w*)', self.sources['V3SignInView.swift']))
        fixture = renderer.declaration((ROOT / 'tests/fixtures/p0_signin_app.swift').read_text(),
                                       '@MainActor final class V3AuthStore')
        self.assertNotRegex(fixture, r'\bfunc diagnostics\b')
        supplied = set(re.findall(r'\b(?:var|let|func)\s+([A-Za-z_]\w*)', fixture))
        # Members taken from production into the same class are supplied by production.
        supplied |= set(re.findall(r'^    func ([A-Za-z_]\w*)', copied, re.M))
        self.assertFalse(required - supplied, 'Unclosed production auth members: ' + str(sorted(required - supplied)))
        # The retained full-source record must include actual timeout state;
        # terminal/account layout remains outside this credentials fixture.
        self.assertIn('auth.terminalDiagnosticFailure', view)
        self.assertIn('V3AuthTimeoutDiagnosticRetentionPolicy.selecting(', store)

    def test_missing_duplicate_renamed_or_relocated_snapshot_fails_closed(self):
        without = self.support_text.replace(self.snapshot, '', 1)
        mutations = {
            'missing': without,
            'duplicate': self.support_text + '\n' + self.snapshot,
            'renamed': self.support_text.replace('public struct V3LoginDiagnosticSnapshot', 'public struct MissingSnapshot', 1),
            'outside-region': self.snapshot + '\n' + without,
        }
        for name, support_text in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                shell, _, _ = self.partial_host(Path(temporary), support_text)
                with self.assertRaisesRegex(ValueError, 'V3LoginDiagnosticSnapshot|login snapshot'):
                    renderer.extract_sources(shell, ROOT / 'scripts/templates')

    def partial_host(self, live, support_text):
        """A host tree with everything the extractor reads before localization."""
        shell = live / 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
        support = live / 'SideStoreSupport/SideStore.swift'
        report, providers = live / renderer.SIGNIN_REPORT, live / renderer.PROVIDERS
        for path in (shell, support, report, providers):
            path.parent.mkdir(parents=True, exist_ok=True)
        shell.write_text(self.shell_text); support.write_text(support_text)
        for path, name in ((report, renderer.SIGNIN_REPORT), (providers, renderer.PROVIDERS)):
            path.write_text((self.live / name).read_text())
        return shell, report, providers

    def test_missing_linked_or_duplicate_sign_in_report_fails_closed(self):
        for index, source, kind in ((1, renderer.SIGNIN_REPORT, 'struct V3SignInReport'),
                                    (2, renderer.PROVIDERS, 'struct V3DiagnosticProviderResult')):
            actual = (self.live / source).read_text()
            declared = renderer.declaration(actual, kind)
            unusable = ('report' if index == 1 else 'provider') + ' dependency missing or linked'
            for name, message in (('missing', unusable), ('linked', unusable), ('duplicate', kind), ('renamed', kind)):
                with self.subTest(name=name, source=source), tempfile.TemporaryDirectory() as temporary:
                    host = self.partial_host(Path(temporary) / 'host', self.support_text)
                    shell, file = host[0], host[index]
                    if name in ('missing', 'linked'): file.unlink()
                    if name == 'linked':
                        target = Path(temporary) / 'elsewhere.swift'; target.write_text(actual)
                        file.symlink_to(target)
                    if name == 'duplicate': file.write_text(actual + '\n' + declared)
                    if name == 'renamed': file.write_text(actual.replace(kind, 'struct Other'))
                    with self.assertRaisesRegex(ValueError, message):
                        renderer.extract_sources(shell, ROOT / 'scripts/templates')

    def test_login_dependency_alone_cannot_borrow_historical_support(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'shell.swift'
            source.write_text(self.shell_text.replace('V3TemporaryADIConsumption', 'RemovedADIReference'))
            with self.assertRaisesRegex(ValueError, 'requires its actual maintained source tree'):
                renderer.extract_sources(source, ROOT / 'scripts/templates')

    def test_all_five_release_build_source_sets_preserve_real_dependency_edges(self):
        calls = []
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            def command(*args, **kwargs):
                calls.append(args)
                if args[0] == 'git': return '0' * 40
                if args[-1] == '--show-sdk-path': return '/mock-sdk-not-compiled'
                if args[:2] == ('xcodebuild', 'build-for-testing'):
                    products = output / 'p0-build/DerivedData/Build/Products'
                    products.mkdir(parents=True)
                    (products / 'fixture.xctestrun').write_text('assembly only')
                    # Synthetic native-command output for this assembly test only.
                    # Keep the real resource admission gate active; these are not
                    # claimed to be Xcode-compiled or device-rendered resources.
                    app = products / 'Debug-iphonesimulator/P0SignIn.app'
                    for language in localization_contract.LANGUAGES:
                        localized = app / (language + '.lproj')
                        localized.mkdir(parents=True)
                        (localized / 'Localizable.strings').write_bytes(plistlib.dumps(
                            localization_contract.REQUIRED_TRANSLATIONS[language]))
                        plurals = {key: {
                            'NSStringLocalizedFormatKey': '%#@count@',
                            'count': {'NSStringFormatSpecTypeKey': 'NSStringPluralRuleType',
                                      'NSStringFormatValueTypeKey': 'lld', 'other': '%lld'}
                        } for key in localization_contract.PLURAL_KEYS}
                        plurals.update(localization_contract.COMPOUND_PLURALS[language])
                        (localized / 'Localizable.stringsdict').write_bytes(plistlib.dumps(plurals))
                return ''
            catalog = self.live / renderer.localization.LOCALIZATION_CATALOG
            resources = {renderer.localization.LOCALIZATION_CATALOG: renderer.digest(catalog)}
            # Only native commands are mocked. The baseline acquisition command
            # is asserted separately; its stand-in bytes are the repository's
            # genuine grid source, never asserted to be the historical baseline.
            grid = (ROOT / legacy.GRID).read_bytes()
            with patch.object(legacy, 'command', side_effect=command), \
                    patch.object(legacy, 'capture', return_value=grid) as baseline, \
                    patch.object(legacy, 'compile_localization', return_value=resources) as compiled_resources, \
                    patch.object(renderer.localization, 'verify_localization', return_value=resources) as verified_resources:
                builds = [legacy.build_app(output, self.live, True),
                          legacy.build_app(output, self.live, False),
                          legacy.build_app(output, self.live, False, fallback=True),
                          legacy.build_v3_app(output, self.live, self.shell)]
                prepared = renderer.prepare(output, self.shell, command)
            baseline.assert_called_once_with('git', '-C', str(ROOT), 'show', legacy.BASELINE + ':' + legacy.GRID)
            self.assertEqual(compiled_resources.call_count, 4)
            verified_resources.assert_called_once()
            self.assertEqual(verified_resources.call_args.kwargs['keys'], renderer.SIGNIN_LOCALIZATION_KEYS)
            commands = [args for args in calls if 'swiftc' in args]
            self.assertEqual(len(commands), 4)
            self.assertEqual(len([args for args in calls if args[:2] == ('xcodebuild', 'build-for-testing')]), 1)
            self.assertFalse(any('simctl' in args for args in calls))
            for argv, (_, _, hashes) in zip(commands, builds):
                for relative in renderer.localization.LOCALIZATION_SOURCES:
                    path = self.live / relative
                    self.assertIn(str(path), argv)
                    self.assertEqual(hashes[path.name], renderer.digest(path))
                for path in (Path(arg) for arg in argv if arg.endswith('.swift')):
                    self.assertTrue(path.is_file())
                    # These four layouts do not consume login diagnostics; the
                    # shared localization dependency remains genuine production.
                    self.assertNotIn('V3LoginDiagnosticSnapshot', path.read_text())
            project = (output / 'p0-build/P0SignIn.xcodeproj/project.pbxproj').read_text()
            refs = dict(re.findall(r'^([0-9A-F]{24}) = \{isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = ([^;]+);', project, re.M))
            edges = dict(re.findall(r'^([0-9A-F]{24}) = \{isa = PBXBuildFile; fileRef = ([0-9A-F]{24});', project, re.M))
            phase = re.search(r'^00000000000000000000008F = .*?files = \(([^)]*)\)', project, re.M).group(1)
            compiled = {refs[edges[identifier]] for identifier in phase.split(',') if identifier}
            sources = output / 'p0-build/Sources'
            self.assertEqual(compiled, {path.name for path in sources.glob('*.swift')} - {'p0_signin_ui_tests.swift'})
            self.assertIn('CombinedFailure.swift', compiled)
            self.assertIn(self.snapshot, (sources / 'CombinedFailure.swift').read_text())
            for name, exact in self.sources.items():
                self.assertEqual((sources / name).read_text(), exact)
                self.assertEqual(prepared['sourceSHA256'][name], renderer.digest(sources / name))
            identity = json.loads((output / 'p0-signin/source-identity.json').read_text())
            self.assertEqual(identity['sourceSHA256']['V3LoginDiagnosticSnapshot'], self.hashes['V3LoginDiagnosticSnapshot'])
            self.assertEqual(identity['localization']['languages'], ['en', 'he', 'zh-Hans', 'zh-Hant'])
            self.assertEqual((output / 'p0-build/P0SignIn.xcodeproj/Localizable.xcstrings').read_bytes(), catalog.read_bytes())

    def test_actual_host_diagnostic_closure_compiles_and_copies_timeout_trace(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable; actual login diagnostic compilation/execution NOT RUN')
        names = ('CombinedFailure.swift', 'V3WireContract.swift', 'V3ServiceBridge.swift',
                 'V3AuthFailureDiagnosticsPolicy.swift')
        source = '\n'.join('\n'.join(line for line in self.sources[name].splitlines()
                                     if line not in ('import SwiftUI', 'import UIKit')) for name in names)
        # Exercise the genuine host's timeout retention policy alongside the
        # exact support/render closure emitted for the native rendering target.
        source += '\n' + renderer.declaration(self.shell_text, 'enum V3AuthTimeoutDiagnosticRetentionPolicy')
        source += '\n' + (self.live / 'tests/login_trace/timeout_host_harness.swift').read_text()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); path = root / 'main.swift'; binary = root / 'closure'
            path.write_text(source)
            built = subprocess.run([compiler, str(path), '-o', str(binary)], capture_output=True, text=True, timeout=180)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('LOGIN_TIMEOUT_HOST_CONTRACT_PASS', run.stdout)

    def test_copied_text_is_the_stores_own_function_on_the_fixture_store(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable; the copied sign-in report was NOT RUN')
        names = ('CombinedFailure.swift', 'V3WireContract.swift', 'V3ServiceBridge.swift', 'V3AuthPromptFailurePolicy.swift',
                 'V3AuthFailureDiagnosticsPolicy.swift', 'V3AuthStoreDiagnostics.swift')
        production = '\n'.join('\n'.join(line for line in self.sources[name].splitlines()
                                         if line not in ('import SwiftUI', 'import UIKit')) for name in names)
        store = renderer.declaration((ROOT / 'tests/fixtures/p0_signin_app.swift').read_text(),
                                     '@MainActor final class V3AuthStore')
        silent = 'let signInReport: V3SignInReport? = nil\n'
        self.assertEqual(store.count(silent), 1)
        # The same store once a service has reported: the second of five steps, three tries.
        reporting = store.replace(silent, 'let signInReport = V3SignInReport(["version": 1, "step": 2, "seconds": 7, '
            '"tries": 3, "limit": 60, "refused": 3, "serverFailures": 0, "first": "new", "current": "new"])\n')
        # And after Apple did not accept On-Device: the copied advice is the one on the page.
        no_provider, unknown = 'let diagnosticProviderResults: [V3DiagnosticProviderResult] = []\n', '"kind": "unknown", "stage"'
        self.assertEqual((reporting.count(no_provider), reporting.count(unknown)), (1, 1))
        refused = reporting.replace(unknown, '"kind": "anisetteIdentityNotAccepted", "stage"').replace(no_provider,
            'let diagnosticProviderResults = V3DiagnosticProviderResult.parse([["provider": "onDevice", "outcome": "stopped"]])\n')
        platform = '''
protocol ObservableObject: AnyObject {}
@propertyWrapper struct Published<Value> { var wrappedValue: Value }
@MainActor final class UIPasteboard { static let general = UIPasteboard(); var string: String? }
@MainActor final class UIDevice { static let current = UIDevice(); let systemVersion = "15.0" }
@main @MainActor struct CopiedText {
    static func main() {
        print(V3AuthStore().diagnostics(for: V3AuthStore.fixtureFailure))
        print("=====\\n" + V3AuthStore.failureDetails(from: V3AuthStore.fixtureFailure))
        print("=====\\n" + V3AuthStore.failureMessage(from: V3AuthStore.fixtureFailure))
    }
}
'''
        for name, fixture in (('silent', store), ('reporting', reporting), ('refused', refused)):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary); path = root / 'copied.swift'; binary = root / 'copied'
                path.write_text(production + '\n' + fixture + platform)
                built = subprocess.run([compiler, '-parse-as-library', str(path), '-o', str(binary)],
                                       capture_output=True, text=True, timeout=180)
                self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
                run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                copied, details, message = run.stdout.rstrip('\n').split('\n=====\n')
                self.assertIn('00000000-0000-0000-0000-000000000025', details)
                if name == 'silent':
                    self.assertEqual(copied, details)
                    continue
                report, technical = copied.split('\n\nTECHNICAL DETAILS\n')
                self.assertEqual(technical, details)
                lines = report.splitlines()
                self.assertEqual(lines[:2], ['SIGN-IN REPORT', 'Stopped at step 2 of 5: Apple lets the app in'])
                self.assertIn('\nReason: ' + message + '\n', report)
                self.assertIn('Tries: 3 of up to 60, turned away by Apple: 3, connection or server problems: 0', lines)
                self.assertEqual("Use Remote Mac, the app's normal way to sign in." in report, name == 'refused')


if __name__ == '__main__': unittest.main()
