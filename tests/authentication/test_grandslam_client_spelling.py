"""Sign-in offers Apple both macOS client spellings, and only the handshake is retried."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source

ROOT = Path(__file__).resolve().parents[2]
SIGN = 'SideStore/Dependencies/SideSign'
TRANSPORT = 'Sources/Anisette/OwnedODAAuthenticationContext.swift'
HARNESS = ROOT / 'tests/fixtures/grandslam_client_spelling_harness.swift'


class GrandSlamClientSpellingTests(unittest.TestCase):
    def test_every_sign_in_request_uses_the_spelling_transport(self):
        source = owner_source('Sources/DeveloperPortal/Authentication.swift', SIGN)
        sender = source[source.index('private func sendObservedAuthenticationRequest('):
                        source.index('private struct FetchedAuthToken')]
        self.assertEqual(sender.count('OwnedODAAuthentication.data(for: request'), 1)
        self.assertNotIn('session.data(for:', sender)

    def test_transport_retries_only_a_refused_handshake(self):
        compiler = shutil.which('swiftc')
        if not compiler:
            self.skipTest('Swift compiler unavailable; the transport harness runs in macOS CI')
        with tempfile.TemporaryDirectory() as temporary:
            transport = Path(temporary) / 'Transport.swift'
            transport.write_bytes(owner_source(TRANSPORT, SIGN).encode('utf-8'))
            binary = Path(temporary) / 'client-spelling'
            compiled = subprocess.run(
                [compiler, '-swift-version', '6', '-parse-as-library', str(transport), str(HARNESS),
                 '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('GRANDSLAM_CLIENT_SPELLING PASS', result.stdout)


if __name__ == '__main__':
    unittest.main()
