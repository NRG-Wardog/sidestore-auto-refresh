"""The program that copies iLoader's accepted sign-in data to the iPhone, against a synthetic one."""
import contextlib
import functools
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

from scripts import copy_iloader_sign_in as program
from tests.owner_source import owner_source
from tests.test_documentation import GUIDES
from tests.support.iloader_copy_fakes import (AGENT, BLOB, IDENTIFIER, MAC, PROGRAM, FakePhone, certificate,
                                              fake_iloader, iloader_program)

APP = 'com.kdt.livecontainer.TEAM'
PLACE = '/Documents/SideStore/Documents/RemoteMacIdentity.json'
SECRETS = (IDENTIFIER.hex(), 'blob from', 'BQUFBQUF', 'YmxvYiBm', 'PRIVATE KEY', 'CERTIFICATE')


class CopySignInTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.phone_side, cls.computer_side = (certificate(Path(cls.folder.name), name) for name in ('phone', 'computer'))

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        (self.home / 'me.nabdev.iloader').mkdir()
        (self.home / 'iloader').mkdir()
        self.phone = FakePhone(self.phone_side, self.computer_side)
        self.addCleanup(self.phone.close)

    def run_program(self, *arguments, **iloader):
        """The whole program as a person runs it: exit code and everything it prints."""
        settings, _, read = fake_iloader(self.home / 'me.nabdev.iloader', **iloader)
        (settings / 'iloader.exe').replace(self.home / 'iloader/iloader.exe')
        shown = io.StringIO()
        places = dict.fromkeys(('APPDATA', 'LOCALAPPDATA', 'ProgramFiles'), str(self.home))
        with mock.patch.dict(program.os.environ, places), contextlib.redirect_stdout(shown), \
                contextlib.redirect_stderr(shown), \
                mock.patch.object(program, 'Phone', functools.partial(program.Phone, self.phone.address)):
            code = program.main(list(arguments), read)
        for secret in SECRETS:
            self.assertNotIn(secret, shown.getvalue())
        return code, shown.getvalue()

    def refused(self, reason, *arguments, **iloader):
        code, shown = self.run_program(*arguments, **iloader)
        self.assertEqual(code, 1, shown)
        self.assertIn(reason, shown)
        self.assertNotIn('Copied', shown)
        self.assertEqual(self.phone.files, {})

    def test_it_copies_the_data_to_the_place_the_app_reads(self):
        code, shown = self.run_program()
        self.assertEqual(code, 0, shown)
        self.assertEqual(list(self.phone.files), [PLACE])
        self.assertEqual(json.loads(self.phone.files[PLACE]), {
            'format': 'ssa-remote-mac-identity', 'version': 1, 'server': 'https://mac-ani.jkcoxson.com',
            'identifier': 'BQUFBQUFBQUFBQUFBQUFBQ==', 'adi_pb': 'YmxvYiBmcm9tIHRoZSBjb21wdXRlcg==',
            'client_info': MAC, 'user_agent': AGENT})
        self.assertEqual(self.phone.folders, ['/Documents/SideStore/Documents'])
        # Only these questions, and only that one app's folder.
        self.assertEqual(self.phone.asked, [
            'ListDevices', 'ReadPairRecord', 'Connect', 'com.apple.mobile.installation_proxy', 'Connect',
            'com.apple.mobile.house_arrest', 'Connect', ('VendDocuments', APP)])
        self.assertIn('4. Copied.', shown)

    def test_the_app_looks_for_exactly_this_file(self):
        reader = owner_source('SideStore/Core/Anisette/V3ComputerIdentityFile.swift', 'SideStore')
        self.assertIn(f'static let name = "{program.NAME}"', reader)
        host = owner_source('LiveContainerSwiftUI/Views/V3UnifiedShell.swift', 'LiveContainer')
        self.assertIn('see Troubleshooting on the project page', host)
        limit = re.search(r'maximumIdentities = (\d+)', owner_source(
            'SideStore/Core/Anisette/AnisetteProvider.swift', 'SideStore'))[1]
        for guide in GUIDES:
            troubleshooting = guide.read_text(encoding='utf-8').split('<a id="troubleshooting"></a>')[1]
            self.assertIn('(scripts/copy_iloader_sign_in.py)', troubleshooting, guide.name)
            self.assertIn('**Jkcoxson**', troubleshooting, guide.name)
            self.assertRegex(troubleshooting, rf'`-29004`.*\b{limit}\b', guide.name)

    def test_problems_with_iloader_are_named(self):
        for reason, iloader in (
                ('iLoader was not found', {'settings': None}),
                ('uses another server', {'settings': b'{"anisetteServer3-1": "ani.example.invalid"}'}),
                ('has no sign-in data yet', {'state': None}),
                ('not complete', {'state': {'keychain_identifier': IDENTIFIER}}),
                ('not complete', {'state': {'keychain_identifier': IDENTIFIER[1:], 'adi_pb': BLOB}}),
                ('not supported yet', {'program': b'another program'}),
                ('not supported yet', {'program': PROGRAM[:-16]}),
                ('not supported yet', {'program': PROGRAM + PROGRAM.replace(b'27.2.1', b'27.3')})):
            with self.subTest(reason=reason):
                (self.home / 'me.nabdev.iloader/preferences.json').unlink(missing_ok=True)
                self.refused(reason, **iloader)
                self.assertEqual(self.phone.asked, [])
        for chosen in (b'{"anisetteServer3-1": "mac-ani.jkcoxson.com"}', b'{"anisetteServer3-1": "https://mac-ani.jkcoxson.com/"}'):
            self.assertEqual(self.run_program(settings=chosen)[0], 0)

    def test_newer_iloader_starts_with_another_server(self):
        ours, other = b'{"anisetteServer3-2": "mac-ani.jkcoxson.com"}', b'{"anisetteServer3-2": "new.ani.sidestore.io"}'
        before = b'{"anisetteServer3-1": "mac-ani.jkcoxson.com"}'
        for version in ((2, 4, 6), (2, 5, 0), (3, 0, 0)):
            for settings in (b'{}', before, other):
                with self.subTest(version=version, settings=settings):
                    self.refused('Choose Jkcoxson', settings=settings, program=iloader_program(*version))
                    self.assertEqual(self.phone.asked, [])
            self.assertEqual(self.run_program(settings=ours, program=iloader_program(*version))[0], 0)
            self.phone.asked.clear()
            self.phone.files.clear()
        for version in ((2, 3, 9), (1, 9, 9)):
            self.assertEqual(self.run_program(settings=other, program=iloader_program(*version))[0], 0)

    def test_nothing_is_read_while_iloader_uses_another_server(self):
        settings, programs, _ = fake_iloader(self.home, program=iloader_program(2, 4, 6))
        with self.assertRaises(program.Stop):
            program.iloader_sign_in(settings, programs, self.fail)

    def test_problems_with_the_iphone_are_named(self):
        for reason, changes in (
                ('No iPhone is connected', {'devices': [('phone-1', 'Network')]}),
                ('More than one device', {'devices': [('phone-1', 'USB'), ('phone-2', 'USB')]}),
                ('does not trust this PC yet', {'pairing': False}),
                ('does not trust this PC any more', {'session_error': 'InvalidHostID'}),
                ('iPhone is locked', {'service_error': 'PasswordProtected'}),
                ('InvalidService', {'service_error': 'InvalidService'}),
                ('app was not found', {'apps': {'com.kdt.livecontainer.official': {}}}),
                ("did not open the app's folder", {'folder_error': 'InstallationLookupFailed'})):
            with self.subTest(reason=reason):
                self.phone = FakePhone(self.phone_side, self.computer_side)
                self.addCleanup(self.phone.close)
                for name, value in changes.items():
                    setattr(self.phone, name, value)
                self.refused(reason)

    def test_only_the_iphone_this_computer_was_paired_with_gets_the_data(self):
        self.phone.paired_with = self.computer_side[0]
        self.refused('not the iPhone this PC was paired with')
        self.assertNotIn('com.apple.mobile.house_arrest', self.phone.asked)

    def test_an_incomplete_copy_is_not_a_success(self):
        self.phone.keeps = 10
        code, shown = self.run_program()
        self.assertEqual(code, 1)
        self.assertIn('The data was not copied (the copy is not complete)', shown)

    def test_two_installed_apps_need_a_choice(self):
        self.phone.apps['com.kdt.livecontainer.TWO'] = {'LCBuilderCommit': 'b' * 40}
        self.refused('--app')
        code, shown = self.run_program('--app', 'com.kdt.livecontainer.TWO')
        self.assertEqual(code, 0, shown)
        self.assertEqual(self.phone.asked[-1], ('VendDocuments', 'com.kdt.livecontainer.TWO'))

    def test_the_usb_service_may_be_missing(self):
        self.phone.close()
        self.refused("Apple's USB service is not running")

    def test_the_file_can_be_moved_by_hand_instead(self):
        code, shown = self.run_program('--save', str(self.home))
        self.assertEqual(code, 0, shown)
        self.assertEqual(json.loads((self.home / program.NAME).read_bytes())['client_info'], MAC)
        self.assertIn('Keep it private', shown)
        self.assertEqual(self.phone.asked, [])

    def test_it_reads_one_entry_and_reaches_only_this_computer(self):
        source = Path(program.__file__).read_text(encoding='utf-8')
        self.assertEqual(source.count('read("'), 1)
        self.assertIn('read("ani_state.iloader")', source)
        self.assertEqual(program.USB_SERVICE[0], '127.0.0.1')
        self.assertEqual(source.count('create_connection('), 1)
        for forbidden in ('urllib', 'http.client', 'requests', 'subprocess', 'CredWrite', 'CredDelete', 'data.json'):
            self.assertNotIn(forbidden, source)


if __name__ == '__main__':
    unittest.main()
