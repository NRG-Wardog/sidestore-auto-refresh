"""Apple refuses most new identities at the opening request; the app tries the next one by itself."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source
from tests.support.local_signin_owner_runtime import declaration

ROOT = Path(__file__).resolve().parents[2]
SIGN = 'SideStore/Dependencies/SideSign'
TRANSPORT = 'Sources/Anisette/OwnedODAAuthenticationContext.swift'
REMOTE = 'Sources/Anisette/ILoaderRemoteAnisette.swift'
PROVIDER = 'SideStore/Core/Anisette/AnisetteProvider.swift'
SEQUENCE = 'SideStore/Core/Anisette/V3DiagnosticProviderSequence.swift'
OPERATION = 'SideStore/Core/Operations/StandaloneOperations/SignInOperation.swift'
KEYCHAIN = 'AltStore/Core/Components/Keychain.swift'
SERVICE = 'AltStore/AppDelegate.swift'
HOST = 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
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
        'public struct ILoaderRemoteProfile:', 'public struct ILoaderRemoteState:')]
    parts += [declaration(keychain, 'struct LCEmbeddedAuthenticationSnapshot:'),
              marked(keychain, 'V3_REMOTE_IDENTITY_RECORD_CORE'),
              marked(keychain, 'V3_REMOTE_IDENTITY_KEYCHAIN_ADAPTER')]
    parts += [declaration(provider, anchor) for anchor in (
        'struct V3RemoteIdentityHandoff:', 'final class V3RemoteAttemptAuthorization:',
        'struct V3RemoteIdentityRetryBudget {', 'final class V3RemoteAnisetteAttempt:',
        'enum V3RemoteIdentityContinuity {', 'private actor ILoaderAttemptAnisetteSource {')]
    parts.append(declaration(sequence, 'actor V3DiagnosticAttemptClock {'))
    return '\n\n'.join(parts)


def production_operation():
    operation = owner_source(OPERATION, 'SideStore')
    return '\n\n'.join(declaration(operation, anchor) for anchor in (
        '    private func v3RemoteContextSnapshot()', '    private func replacingRefusedIdentities(',
        '    private func v3InstallNewRemoteIdentity('))


class RemoteIdentityRetryTests(unittest.TestCase):
    def execute(self, harness, marker, *extra):
        compiler = shutil.which('swiftc')
        if not compiler:
            self.skipTest('Swift compiler unavailable; the retry harness runs in macOS CI')
        with tempfile.TemporaryDirectory() as temporary:
            transport, program = Path(temporary) / 'Transport.swift', Path(temporary) / 'Program.swift'
            transport.write_bytes(owner_source(TRANSPORT, SIGN).encode('utf-8'))
            program.write_bytes(harness.encode('utf-8'))
            binary = Path(temporary) / 'harness'
            compiled = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library', str(transport),
                                       str(program), '-o', str(binary)], capture_output=True, text=True, timeout=300)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(marker, result.stdout)

    def test_only_apples_own_opening_reply_counts_as_that_refusal(self):
        self.execute(OPENING_HARNESS.read_text(encoding='utf-8'), 'GRANDSLAM_OPENING_RECORD PASS')

    def test_the_app_tries_new_identities_within_fixed_limits(self):
        harness = HARNESS.read_text(encoding='utf-8')
        harness = harness.replace('// __PRODUCTION_DECLARATIONS__', production_declarations())
        harness = harness.replace('    // __PRODUCTION_OPERATION__', production_operation())
        self.assertNotIn('__PRODUCTION_', harness)
        self.execute(harness, 'V3_REMOTE_IDENTITY_RETRY PASS')

    def test_only_the_two_interactive_paths_use_the_retry(self):
        operation = owner_source(OPERATION, 'SideStore')
        wrapped = re.compile(r'try await self\.replacingRefusedIdentities \{\s*'
                             r'try await self\.signIn\(appleID: appleID, password: password\)\s*\}')
        self.assertEqual(operation.count('self.replacingRefusedIdentities'), 2)
        for anchor in ('    private func authenticationLoop(', '    private func diagnosticAuthentication('):
            body = declaration(operation, anchor)
            self.assertEqual(len(wrapped.findall(body)), 1)
            self.assertEqual(body.count('self.signIn('), 1)
        self.assertNotIn('replacingRefusedIdentities', declaration(operation, '    private func silentSignIn('))
        # Making a new identity has one caller, and refresh code has none.
        self.assertEqual(operation.count('.withNewIdentity()'), 1)
        provider = owner_source(PROVIDER, 'SideStore')
        self.assertNotIn('withNewIdentity', declaration(provider, 'enum V3RemoteRequestLeases {'))

    def test_the_retry_stays_on_one_server_and_touches_no_saved_state(self):
        operation, provider = owner_source(OPERATION, 'SideStore'), owner_source(PROVIDER, 'SideStore')
        changed = production_operation() + declaration(provider, '    func withNewIdentity()')
        for forbidden in ('Keychain', 'UserDefaults', 'resetExplicitly', 'endpoint', 'onDevice', 'Certificate',
                          'revoke', 'signOut', 'Task.detached'):
            self.assertNotIn(forbidden, changed)
        self.assertEqual(operation.count('rotatingRefused'), 0)
        budget = declaration(provider, 'struct V3RemoteIdentityRetryBudget {')
        self.assertIn('static let maximumIdentities = 20', budget)
        self.assertIn('static let maximumDuration: TimeInterval = 180', budget)

    def test_the_person_sees_progress_without_identity_wording(self):
        service, host = owner_source(SERVICE, 'SideStore'), owner_source(HOST, 'LiveContainer')
        self.assertIn('if session.tryingNewIdentity { reply["tryingNewIdentity"] = true }', service)
        self.assertEqual(service.count('setTryingNewIdentity(false)'), 2)
        self.assertIn('tryingNewIdentity = replyState == "working" && '
                      'V3ServiceBridge.strictBool(reply["tryingNewIdentity"]) == true', host)
        self.assertEqual(host.count('        tryingNewIdentity = false\n'), 2)
        self.assertRegex(host, r'if auth\.tryingNewIdentity && auth\.state == "working" && !auth\.isCancelling \{\s*'
                               r'V3SignInKeepsTryingNotice\(\)\s*\}')
        shown = declaration(host, 'struct V3SignInKeepsTryingNotice: View {')
        notice = re.search(r'V3LocalizedText\("([^"]+)"\)', shown).group(1)
        advice = re.search(r'kind == "anisetteIdentityRefused":\s*return "([^"]+)"', host).group(1)
        message = re.search(r'case "anisetteIdentityRefused": return "([^"]+)"', host).group(1)
        # A phone that locks while the app waits would end the sign-in.
        self.assertIn('UIApplication.shared.isIdleTimerDisabled = true', shown)
        self.assertIn('.onDisappear { UIApplication.shared.isIdleTimerDisabled = idleTimerWasDisabled }', shown)
        for text in (notice, advice, message):
            self.assertNotRegex(text, r'(?i)identit|anisette|-?29004')


if __name__ == '__main__':
    unittest.main()
