"""A rejected Anisette identity is named, and Remove from Library needs no account."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source

ROOT = Path(__file__).resolve().parents[2]
SIGN = 'SideStore/Dependencies/SideSign'
CLIENT = 'Sources/Anisette/ILoaderRemoteAnisette.swift'
POLICY = 'Sources/DeveloperPortal/ILoaderAuthenticationPolicy.swift'
RUNNER = 'SideStore/Core/Operations/PipelineRunner.swift'
REMOVAL = 'SideStore/Core/Operations/PipelineRunnerLibraryRemoval.swift'
SERVICE = 'AltStore/AppDelegate.swift'
HOST = 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
HARNESS = ROOT / 'tests/fixtures/v3_library_removal_harness.swift'

DECODER_MAIN = r'''
@main
struct Harness {
    static func main() {
        func outcome(_ body: String) -> String {
            do { _ = try RemoteClient.decodeHeaders(Data(body.utf8)); return "headers" }
            catch let error as ILoaderRemoteError { return error.reasonCode }
            catch { return "other" }
        }
        precondition(outcome(#"{"result":"Headers","X-Apple-I-MD-M":"m","X-Apple-I-MD":"o","X-Apple-I-MD-RINFO":"17106176"}"#) == "headers")
        precondition(outcome(#"{"result":"GetHeadersError","message":"not provisioned for this server (-45061); reprovision required: adi_pb is not modern-profile state"}"#) == "reprovisionRequired")
        for other in [#"{"result":"GetHeadersError","message":"failed (-45054)"}"#,
                      #"{"result":"GetHeadersError"}"#, #"{"message":"-45061"}"#,
                      #"{"result":"Headers"}"#, "not json"] {
            precondition(outcome(other) == "invalidResponse", other)
        }
        let text = ILoaderRemoteError.reprovisionRequired.errorDescription ?? ""
        precondition(!text.isEmpty && !text.contains("45061"))
        print("V3_REPROVISION_SIGNAL_PASS")
    }
}
'''

ROUTE_MAIN = r'''
enum V3RemoteIdentityError: Error { case manualSignInRequired, storageUnverified }
struct Marker { enum Mode { case local, pendingRemote, readyRemote }; let mode: Mode }
nonisolated(unsafe) var admitted: Result<Int?, Error> = .success(nil)
nonisolated(unsafe) var marker: Marker?
enum V3RemoteIdentityContinuity { static func admittedRecord() throws -> Int? { try admitted.get() } }
struct Keychain {
    static let shared = Keychain()
    func remoteIdentityRouteMarker() throws -> Marker? { marker }
}

@main
struct Harness {
    static func main() {
        func shown() -> String { V3SignInAnisettePresentation.detail(Service.signInAnisetteRoute()) }
        precondition(shown() == "Not set up")
        admitted = .success(1)
        precondition(shown() == "Remote Mac, saved identity (checked only when used)")
        admitted = .success(nil); marker = Marker(mode: .local)
        precondition(shown() == "On this iPhone")
        admitted = .failure(V3RemoteIdentityError.manualSignInRequired)
        precondition(shown() == "Sign-in required")
        admitted = .failure(V3RemoteIdentityError.storageUnverified)
        precondition(shown() == "Not available")
        precondition(V3SignInAnisettePresentation.detail(nil) == "Not available")
        print("V3_SIGN_IN_ANISETTE_ROUTE_PASS")
    }
}
'''


def declaration(source, signature):
    start = source.index(signature)
    depth = 0
    for index in range(source.index('{', start), len(source)):
        if source[index] == '{':
            depth += 1
        elif source[index] == '}':
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
    raise AssertionError('unterminated declaration ' + signature)


def marked(source, name):
    begin, end = f'// {name}_BEGIN', f'// {name}_END'
    return source[source.index(begin):source.index(end)]


class AnisetteReprovisionAndRemovalTests(unittest.TestCase):
    def execute(self, sources, expected):
        compiler = shutil.which('swiftc')
        if not compiler:
            self.skipTest('Swift compiler unavailable; this harness runs in macOS CI')
        with tempfile.TemporaryDirectory() as temporary:
            paths = []
            for index, text in enumerate(sources):
                path = Path(temporary) / f'unit{index}.swift'
                path.write_text(text, encoding='utf-8')
                paths.append(str(path))
            binary = Path(temporary) / 'harness'
            compiled = subprocess.run([compiler, '-parse-as-library', *paths, '-o', str(binary)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(expected, result.stdout)

    def test_only_the_fixed_rejection_code_asks_for_a_new_identity(self):
        client = owner_source(CLIENT, SIGN)
        unit = '\n'.join((
            'import Foundation',
            declaration(client, 'public enum ILoaderRemoteError:'),
            'enum ILoaderAuthenticationPolicy {',
            declaration(owner_source(POLICY, SIGN), '    static func validHeader('),
            '}',
            'enum RemoteClient {',
            declaration(client, '    nonisolated static func decodeHeaders('),
            '}',
            DECODER_MAIN))
        self.execute([unit], 'V3_REPROVISION_SIGNAL_PASS')

    def test_removal_is_local_idempotent_and_keeps_native_errors(self):
        runner = owner_source(RUNNER, 'SideStore')
        unit = '\n'.join((
            'import Foundation',
            marked(runner, 'V3_PROFILE_TRANSACTION_LANE'),
            'final class Runner: Sendable {',
            marked(owner_source(REMOVAL, 'SideStore'), 'V3_LOCAL_LIBRARY_REMOVAL'),
            '}'))
        self.execute([unit, HARNESS.read_text(encoding='utf-8')], 'V3_LIBRARY_REMOVAL_PASS')

    def test_health_names_the_source_refresh_would_use(self):
        service = owner_source(SERVICE, 'SideStore')
        unit = '\n'.join((
            'import Foundation',
            declaration(owner_source(HOST), 'enum V3SignInAnisettePresentation {'),
            'enum Service {',
            declaration(service, '    static func signInAnisetteRoute() -> String {'),
            '}',
            ROUTE_MAIN))
        self.execute([unit], 'V3_SIGN_IN_ANISETTE_ROUTE_PASS')

    def test_only_removal_skips_account_admission(self):
        service = owner_source(SERVICE, 'SideStore')
        center = declaration(service, 'final class V3OperationCenter {')
        start = declaration(center, '    func start(kind: String, target: String, value: Bool?, sessionID requestedID: String,')
        self.assertIn('let localOnly = kind == "remove"\n', start)
        self.assertEqual(start.count('localOnly'), 3)
        self.assertIn('guard localOnly || V3AuthIdentityBindingPolicy.hasTokenBackedRoute(', start)
        local, admitted = start.split('            if localOnly {\n', 1)[1].split('            } else {\n', 1)
        self.assertEqual(local.strip(), 'work = (try await makeDriver(id: id, kind: kind, target: target), nil)')
        order = [admitted.index(step) for step in (
            'let admission = try V3RemoteRequestLeases.capture(id: id)',
            'guard admission.stamp == identityAtRequest',
            'let driver = try await admission.withScope { try await makeDriver(',
            'try admission.check()',
            'work = (driver, admission)')]
        self.assertEqual(order, sorted(order))
        driver = center[center.index('        case "remove":'):center.index('    private func single(id: String')]
        self.assertIn('self.removeFromLibrary(', driver)
        self.assertNotIn('.removeApp(', driver)
        removal = marked(owner_source(REMOVAL, 'SideStore'), 'V3_LOCAL_LIBRARY_REMOVAL')
        code = '\n'.join(line for line in removal.splitlines() if not line.lstrip().startswith('//'))
        for dependency in ('Anisette', 'AuthManager', 'Keychain', 'Certificate', 'minimuxer',
                           'Preflight', 'V3RemoteRequestLeases'):
            self.assertNotIn(dependency, code)


if __name__ == '__main__':
    unittest.main()
