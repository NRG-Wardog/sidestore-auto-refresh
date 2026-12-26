"""Apple refuses most new identities at the opening request; the app tries the next one by itself.

It keeps the one Apple accepted, can start from the one iLoader uses on the person's computer, and
tells the host in plain steps how far the sign-in got.
"""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from scripts.copy_iloader_sign_in import iloader_sign_in
from tests.owner_source import owner_source
from tests.support.iloader_copy_fakes import fake_iloader
from tests.support.local_signin_owner_runtime import declaration

ROOT = Path(__file__).resolve().parents[2]
SIGN = 'SideStore/Dependencies/SideSign'
TRANSPORT = 'Sources/Anisette/OwnedODAAuthenticationContext.swift'
REMOTE = 'Sources/Anisette/ILoaderRemoteAnisette.swift'
POLICY = 'Sources/DeveloperPortal/ILoaderAuthenticationPolicy.swift'
PROVIDER = 'SideStore/Core/Anisette/AnisetteProvider.swift'
COMPUTER = 'SideStore/Core/Anisette/V3ComputerIdentityFile.swift'
SEQUENCE = 'SideStore/Core/Anisette/V3DiagnosticProviderSequence.swift'
OPERATION = 'SideStore/Core/Operations/StandaloneOperations/SignInOperation.swift'
KEYCHAIN = 'AltStore/Core/Components/Keychain.swift'
SERVICE = 'AltStore/AppDelegate.swift'
HOST = 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
REPORT = 'LiveContainerSwiftUI/Models/V3SignInReport.swift'
VIEWS = 'LiveContainerSwiftUI/Views/V3ConnectionGuideView.swift'
HARNESS = ROOT / 'tests/fixtures/v3_remote_identity_retry_harness.swift'
OPENING_HARNESS = ROOT / 'tests/fixtures/grandslam_opening_record_harness.swift'


def marked(source, name):
    begin, end = f'// {name}_BEGIN', f'// {name}_END'
    assert source.count(begin) == source.count(end) == 1, name
    return source[source.index(begin):source.index(end)]


def production_declarations():
    remote, provider = owner_source(REMOTE, SIGN), owner_source(PROVIDER, 'SideStore')
    sequence, keychain = owner_source(SEQUENCE, 'SideStore'), owner_source(KEYCHAIN, 'SideStore')
    parts = [declaration(remote, anchor) for anchor in (
        'public enum ILoaderRemoteEndpoint:', 'public enum ILoaderRemoteError:',
        'public enum ILoaderRemoteAuthentication {', 'public final class ILoaderRemoteAuthenticationContext:',
        'public struct ILoaderRemoteProfile:', 'extension ILoaderRemoteProfile {', 'public struct ILoaderRemoteState:')]
    parts += [declaration(owner_source(SERVICE, 'SideStore'), 'enum V3AuthFailureKind:'),
              declaration(keychain, 'struct LCEmbeddedAuthenticationSnapshot:'),
              marked(keychain, 'V3_REMOTE_IDENTITY_RECORD_CORE'),
              marked(keychain, 'V3_REMOTE_IDENTITY_KEYCHAIN_ADAPTER')]
    parts += [declaration(provider, anchor) for anchor in (
        'struct V3RemoteIdentityHandoff:', 'final class V3RemoteAttemptAuthorization:',
        'struct V3RemoteIdentityRetryBudget {', 'struct V3PreparedRemoteIdentity:',
        'final class V3RemoteAnisetteAttempt:', 'extension V3KeptRemoteIdentity {',
        'enum V3RemoteIdentityContinuity {', 'private actor ILoaderAttemptAnisetteSource {')]
    parts.append(declaration(sequence, 'actor V3DiagnosticAttemptClock {'))
    parts.append(declaration(owner_source(COMPUTER, 'SideStore'), 'enum V3ComputerIdentityFile {'))
    parts.append('enum ILoaderAuthenticationPolicy {\n' + declaration(
        owner_source(POLICY, SIGN), '    static func validHeader(') + '\n}')
    return '\n\n'.join(parts)


def production_operation():
    operation = owner_source(OPERATION, 'SideStore')
    return '\n\n'.join(declaration(operation, anchor) for anchor in (
        '    private func v3RemoteContextSnapshot()', '    private func replacingRefusedIdentities<Value>(',
        '    private var v3SignInHandler:', '    private static func v3PrepareIdentity(',
        '    private enum V3IdentityVerdict {', '    private func v3IdentityVerdict(', '    private static func v3AnswerWasLost(',
        '    private func v3OpeningRecord()', '    private func v3InstallRemoteIdentity('))


def production_harness():
    service = owner_source(SERVICE, 'SideStore')
    harness = HARNESS.read_text(encoding='utf-8')
    for slot, source in (
            ('// __PRODUCTION_DECLARATIONS__', production_declarations()),
            ('    // __PRODUCTION_OPERATION__', production_operation()),
            ('    // __PRODUCTION_PROFILE_RULES__',
             declaration(owner_source(REMOTE, SIGN), '    nonisolated static func decodeProfile(')),
            ('    // __PRODUCTION_REPORT__', declaration(service, '    struct SignInReport {')),
            ('    // __PRODUCTION_REPORTING__', '\n'.join(declaration(service, anchor) for anchor in (
                '    private func report(_ change:', '    func signInStarted()', '    func signInReached(',
                '    func signInTries(', '    func signInIdentityRefused()', '    func signInServerFailed()')))):
        assert harness.count(slot) == 1, slot
        harness = harness.replace(slot, source)
    return harness


class RemoteIdentityRetryTests(unittest.TestCase):
    def execute(self, harness, marker, **files):
        compiler = shutil.which('swiftc')
        if not compiler:
            self.skipTest('Swift compiler unavailable; the retry harness runs in macOS CI')
        files.update(Transport=owner_source(TRANSPORT, SIGN), Program=harness)
        with tempfile.TemporaryDirectory() as temporary:
            for name, source in files.items():
                (Path(temporary) / f'{name}.swift').write_bytes(source.encode('utf-8'))
            binary = Path(temporary) / 'harness'
            compiled = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library',
                                       *(str(Path(temporary) / f'{name}.swift') for name in files), '-o', str(binary)],
                                      capture_output=True, text=True, timeout=300)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            copied = Path(temporary) / 'copied.json'
            copied.write_bytes(iloader_sign_in(*fake_iloader(Path(temporary))))
            result = subprocess.run([str(binary), str(copied)], capture_output=True, text=True, timeout=150)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(marker, result.stdout)

    def test_only_apples_own_opening_reply_counts_as_that_refusal(self):
        self.execute(OPENING_HARNESS.read_text(encoding='utf-8'), 'GRANDSLAM_OPENING_RECORD PASS')

    def test_the_app_tries_new_identities_within_fixed_limits(self):
        harness = production_harness()
        self.assertNotIn('__PRODUCTION_', harness)
        self.execute(harness, 'V3_REMOTE_IDENTITY_RETRY PASS', Report=owner_source(REPORT, 'LiveContainer'))

    def test_only_the_two_interactive_paths_use_the_search(self):
        operation = owner_source(OPERATION, 'SideStore')
        self.assertEqual(operation.count('self.replacingRefusedIdentities'), 2)
        for anchor in ('    private func authenticationLoop(', '    private func diagnosticAuthentication('):
            body = declaration(operation, anchor)
            wrapped = declaration(body, 'try await self.replacingRefusedIdentities {')
            self.assertEqual(wrapped.count('try await self.signIn(appleID: appleID, password: password)'), 1)
            self.assertEqual(body.count('self.signIn('), 1)
        self.assertNotIn('replacingRefusedIdentities', declaration(operation, '    private func silentSignIn('))
        # Another identity has one way in, and only the search uses it. Refresh code has none.
        search = declaration(operation, '    private func replacingRefusedIdentities<Value>(')
        self.assertEqual((operation.count('try v3InstallRemoteIdentity('), search.count('try v3InstallRemoteIdentity(')), (2, 2))
        self.assertEqual(operation.count('.replaced(by:'), 1)
        provider = owner_source(PROVIDER, 'SideStore')
        for refresh in ('enum V3RemoteRequestLeases {', '    static func continuationAttempt('):
            for new in ('replaced(by:', '.prepared(', '.kept(', 'keptIdentity()'):
                self.assertNotIn(new, declaration(provider, refresh))

    def test_the_search_stays_on_one_server_and_touches_no_saved_state(self):
        provider, computer = owner_source(PROVIDER, 'SideStore'), owner_source(COMPUTER, 'SideStore')
        changed = production_operation() + declaration(provider, '    func replaced(by identity: Identity)')
        for forbidden in ('Keychain', 'UserDefaults', 'resetExplicitly', 'endpoint', 'onDevice', 'Certificate',
                          'revoke', 'signOut', 'Task.detached'):
            self.assertNotIn(forbidden, changed)
        # The spare has its own place. Neither keeping, dropping nor importing one writes the saved identity.
        spare = [declaration(provider, f'    static func {name}(') for name in ('keep', 'keepAccepted', 'dropKept', 'sitOutOnce')] + [computer]
        for source in spare:
            self.assertNotRegex(source, r'commitRemoteIdentity|resetRemoteIdentity|URLSession|URLRequest|http')
        self.assertEqual(re.findall(r'endpoint: (\.\w+)', declaration(provider, 'struct V3PreparedRemoteIdentity:')), ['.macJkcoxson'])
        budget = declaration(provider, 'struct V3RemoteIdentityRetryBudget {')
        for limit in ('maximumIdentities = 200', 'maximumDuration: TimeInterval = 300', 'preparedAhead = 4',
                      'maximumLostAnswers = 3'):
            self.assertIn('static let ' + limit, budget)

    def test_the_file_from_the_computer_is_used_only_for_a_sign_in_the_person_submits(self):
        service = owner_source(SERVICE, 'SideStore')
        self.assertEqual(service.count('V3ComputerIdentityFile.'), 2)
        self.assertIn('V3ComputerIdentityFile.state()', declaration(service, '    private func ask(kind: String'))
        credentials = declaration(service, '    func credentials() async throws')
        self.assertLess(credentials.index('try await ask('), credentials.index('V3ComputerIdentityFile.take()'))

    def test_the_person_sees_the_steps_in_plain_words(self):
        service, host = owner_source(SERVICE, 'SideStore'), owner_source(HOST, 'LiveContainer')
        self.assertIn('response["signInReport"] = report', service)
        self.assertIn('signInReport = V3SignInReport(reply["signInReport"]) ?? signInReport', host)
        self.assertEqual(host.count('        signInReport = nil\n'), 2)
        views = owner_source(VIEWS, 'LiveContainer')
        steps, notice = declaration(host, 'struct V3SignInSteps: View {'), declaration(views, 'struct V3KeepOpenNotice: View {')
        self.assertIn('V3SignInSteps(report: report, state: auth.state)', declaration(host, 'struct V3SignInView: View {'))
        # A phone that locks while the app waits would end the sign-in.
        self.assertIn('if working { V3KeepOpenNotice(text: "Keep the app open until the sign-in finishes.") }', steps)
        self.assertIn('V3ScreenAwake.hold()', declaration(notice, '.onAppear {'))
        self.assertIn('V3ScreenAwake.release()', declaration(notice, '.onDisappear {'))
        awake = declaration(views, 'enum V3ScreenAwake {')
        self.assertIn('app.isIdleTimerDisabled = awake.appeared(idleTimerDisabled: app.isIdleTimerDisabled)', awake)
        self.assertIn('UIApplication.shared.isIdleTimerDisabled = awake.disappeared()', awake)
        # What is copied starts with the report and still carries every technical detail.
        self.assertIn('UIPasteboard.general.string = auth.diagnostics(for: failure)', host)
        copied = declaration(host, '    func diagnostics(for failure: [String: Any]) -> String {')
        self.assertIn('let details = Self.failureDetails(from: failure)', copied)
        self.assertRegex(copied, r'return signInReport\.text\([\s\S]*TECHNICAL DETAILS\\n" \+ details\n')
        report = owner_source(REPORT, 'LiveContainer')
        shown = re.findall(r'"([^"\\\n]+ [^"\\\n]+)"', steps + notice + report + declaration(host, '    private var computerSignInNotice:'))
        shown += [re.search(pattern, host).group(1) for pattern in (
            r'kind == "anisetteIdentityRefused":\s*return "([^"]+)"', r'case "anisetteIdentityRefused": return "([^"]+)"')]
        self.assertGreater(len(shown), 20)
        for text in shown:
            self.assertNotRegex(text, r'(?i)identit|anisette|-?29004')


if __name__ == '__main__':
    unittest.main()
