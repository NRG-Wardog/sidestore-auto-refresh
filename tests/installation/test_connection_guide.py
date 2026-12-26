"""When Wi-Fi, the VPN or the pairing stops an install or a refresh, the app says so in plain words,
names what to do in order, links to it, and shows how far the operation got."""
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source
from tests.support.local_signin_owner_runtime import declaration
from tests.support.product_sources import ProductSource

ROOT = Path(__file__).resolve().parents[2]
MODEL = 'LiveContainerSwiftUI/Models/V3ConnectionGuide.swift'
VIEWS = 'LiveContainerSwiftUI/Views/V3ConnectionGuideView.swift'
SHELL = 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
HARNESS = ROOT / 'tests/fixtures/v3_connection_guide_harness.swift'
LANGUAGES = {'en', 'he', 'ru', 'zh-Hans', 'zh-Hant'}
README = {'en': 'README.md', 'he': 'README.he.md', 'ru': 'README.ru.md',
          'zh-Hans': 'README.zh-CN.md', 'zh-Hant': 'README.zh-TW.md'}


def catalog():
    return json.loads(owner_source('Resources/Localizable.xcstrings'))['strings']


def translated(text, strings):
    entry = strings.get(text, {}).get('localizations', {})
    return LANGUAGES <= {language for language, value in entry.items()
                         if value.get('stringUnit', {}).get('value', '').strip()}


class ConnectionGuideTests(unittest.TestCase):
    def run_model(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        strings = catalog()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sources = {'Contract': '\n'.join(ProductSource(name).read_text() for name in (
                'v3_wire_contract.swift', 'combined_failure.swift', 'v3_behavioral_primitives.swift'))}
            sources.update({Path(path).stem: owner_source(path) for path in (
                'LiveContainerSwiftUI/Models/V3SignInReport.swift',
                'LiveContainerSwiftUI/Utilities/V3Localization.swift', MODEL)})
            sources['Harness'] = HARNESS.read_text(encoding='utf-8')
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
                'CFBundleIdentifier': 'test.connection-guide', 'CFBundleDevelopmentRegion': 'en',
                'CFBundlePackageType': 'BNDL'}))
            built = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library',
                                    *(str(root / f'{name}.swift') for name in sources), '-o', str(root / 'harness')],
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(root / 'harness'), str(bundle)], capture_output=True, text=True,
                                    encoding='utf-8', timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('V3_CONNECTION_GUIDE PASS', result.stdout)
        return result.stdout.splitlines(), strings

    def test_every_problem_step_and_link_over_the_service_reply(self):
        lines, strings = self.run_model()
        texts = [json.loads(line[5:])[0] for line in lines if line.startswith('TEXT ')]
        self.assertGreater(len(texts), 30)
        self.assertEqual([text for text in texts if not translated(text, strings)], [])
        guides = dict(line.split(' ')[1:] for line in lines if line.startswith('GUIDE '))
        self.assertEqual(guides, {language: 'https://github.com/NRG-Wardog/sidestore-auto-refresh/blob/HEAD/'
                                  + name + '#vpn' for language, name in README.items()})
        links = dict(line.split(' ')[1:] for line in lines if line.startswith('LINK '))
        self.assertEqual(links, {'wireGuard': 'https://apps.apple.com/app/wireguard/id1441195209',
                                 'localDevVPN': 'localdevvpn://'})

    def test_each_guide_page_answers_every_problem_the_app_shows(self):
        titles = re.findall(r'case \.\w+: return "([^"]+)"', declaration(owner_source(MODEL), 'var title: String {'))
        self.assertEqual(len(titles), 7)
        strings = catalog()
        for language, name in README.items():
            page = (ROOT / name).read_text(encoding='utf-8')
            self.assertEqual(page.count('<a id="vpn"></a>'), 1, name)
            guide = page.split('<a id="vpn"></a>')[1].lstrip('\n')
            self.assertRegex(guide.splitlines()[0], r'^#{2,4} .*VPN', name)
            guide = guide[:re.search(r'^#{2,3} ', guide[3:], re.M).start() + 3]
            rows = [row for row in guide.splitlines() if row.startswith('| **')]
            for title in titles:
                shown = strings[title]['localizations'][language]['stringUnit']['value']
                self.assertEqual(sum(f'**{shown}**' in row.split(' | ')[0] for row in rows), 1, (name, shown))
            # The way for people who cannot get LocalDevVPN any more, and that it is not proven yet.
            for needed in ('https://apps.apple.com/app/wireguard/id1441195209', 'SideStore.conf)', '**WireGuard EMP**',
                           'Coxson Engineering LLC', 'Allow Intermediate Addresses', 'Save & Apply', '`/32`'):
                self.assertIn(needed, guide, name)
            self.assertNotIn('id6755608044', page, 'this App Store page is gone')

    def test_every_other_new_text_is_translated(self):
        shell, views, strings = owner_source(SHELL), owner_source(VIEWS), catalog()
        sheet = declaration(shell, 'struct V3OperationSheet: View {')
        refresh = declaration(shell, 'struct V3RefreshAllButton: View {')
        shown = re.findall(r'V3KeepOpenNotice\(text: "([^"]+)"\)', views + shell)
        shown += re.findall(r'\? "(If LocalDevVPN is off[^"]+)"', refresh)
        shown += re.findall(r'"\\n([^"\\]+)\\n" \+ failure\.diagnosticLabel', sheet)
        shown += re.findall(r'(?:message|whatToDo) = "([^"\\]+\.)"\n', declaration(sheet, 'private func applyCompletionSettlement('))
        shown += re.findall(r'connectionProblem != nil \? "([^"]+)"', sheet + refresh)
        shown += re.findall(r'title: "([^"]+)"', declaration(shell, 'func stagePickerIPA('))
        self.assertGreaterEqual(len(set(shown)), 8, shown)
        self.assertEqual([text for text in shown if not translated(text, strings)], [])

    def test_the_operation_screen_explains_a_connection_problem_before_it_offers_another_try(self):
        sheet = declaration(owner_source(SHELL), 'struct V3OperationSheet: View {')
        failed = sheet[sheet.index('        case "failed":\n            let failure ='):]
        failed = failed[:failed.index('        default: break')]
        # Only after the safety decision, and only when another attempt is allowed at all.
        order = ['failureContext.recordPipelineFailure(failure)', 'retryBlocked = ', 'steps?.stop(at: failure)',
                 'if !retryBlocked, let problem = V3ConnectionProblem(failure, vpnAppInstalled: V3VPNApp.isInstalled)',
                 'present(problem, for: failure)', 'LiveContainerVPNInstallRecoveryPolicy.permitsRecovery(']
        self.assertEqual(sorted(map(failed.index, order)), list(map(failed.index, order)))
        self.assertEqual(sheet.count('V3ConnectionProblem('), 1)
        allowed = declaration(sheet, 'private var retryAllowed: Bool {')
        self.assertLess(allowed.index('!retryBlocked, !profileMutationObserved'), allowed.index('connectionProblem != nil'))
        self.assertIn('(failureContext.retryDisposition == .prerequisite && connectionProblem != nil)', allowed)
        shown = declaration(sheet, 'private func present(')
        self.assertIn('problem.message + "\\nNothing was changed on this device.\\n" + failure.diagnosticLabel', shown)
        self.assertIn('problem.diagnostics(vpnAppInstalled: V3VPNApp.isInstalled)', shown)
        # The app opens LocalDevVPN without showing an error first, and explains what is left if that fails.
        self.assertIn('if !message.isEmpty, !connectingVPN {', sheet)
        self.assertIn('note: connectingVPN ? whatToDo : ""', sheet)
        self.assertIn('present((connectionProblem ?? .vpnOff).afterActivation(error), for: failure)',
                      declaration(sheet, 'private func connectVPNAndRetry('))
        self.assertIn('V3ConnectionHelp(problem: connectionProblem, next: .tryAgain)', sheet)
        # A new attempt starts clean.
        for start in ('private func startAttempt(', 'private func retry() {'):
            block = declaration(sheet, start)
            self.assertIn('steps = V3OperationSteps(operation: request.operation)', block)
            self.assertIn('connectionProblem = nil', block)

    def test_the_steps_never_claim_a_result_that_is_not_known(self):
        shell = owner_source(SHELL)
        sheet = declaration(shell, 'struct V3OperationSheet: View {')
        state = declaration(sheet, 'private var stepState: String? {')
        self.assertIn('case "completed": return completionAwaitingSettlement ? nil : "completed"', state)
        self.assertIn('connectingVPN ? "working" : needsDeviceConfirmation ? nil : "stopped"', state)
        self.assertIn('default: return nil', state)
        self.assertIn('steps?.advance(to: operationPhase)', declaration(sheet, 'private func apply('))
        self.assertIn('steps = nil', declaration(sheet, 'private func presentCurrentFailure() {'))
        refresh = declaration(shell, 'struct V3RefreshAllButton: View {')
        self.assertIn('attempt.counts?.isFullyVerified == true ? "completed" : nil',
                      declaration(refresh, 'private var stepState: String? {'))

    def test_refresh_all_uses_the_same_words_and_steps(self):
        refresh = declaration(owner_source(SHELL), 'struct V3RefreshAllButton: View {')
        failure = declaration(refresh, 'private func renderFailure(')
        self.assertIn('steps?.stop(at: failure)', failure)
        self.assertIn('V3ConnectionProblem($0, vpnAppInstalled: V3VPNApp.isInstalled)', failure)
        self.assertIn('connectionProblem.message + "\\n" + failure.diagnosticLabel', failure)
        # It says nothing about unchanged apps: a run can stop after some were renewed.
        self.assertNotIn('Nothing was changed', refresh)
        self.assertIn('steps?.advance(record: record)', declaration(refresh, 'private func renderAttempt('))
        start = declaration(refresh, 'private func start() {')
        self.assertLess(start.index('V3RefreshPrerequisite.evaluate('), start.index('steps = V3OperationSteps(operation: "refreshAll")'))
        for name in ('steps = nil', 'connectionProblem = nil'):
            self.assertIn(name, declaration(refresh, 'private func acknowledge() {'))
        self.assertIn('mayRetry(terminalFailure)', declaration(refresh, 'private func retryFailedAttempt() {'))

    def test_the_app_can_tell_whether_localdevvpn_is_installed(self):
        info = plistlib.loads(owner_source('LiveContainer/Info.plist').encode('utf-8'))
        self.assertIn('localdevvpn', info['LSApplicationQueriesSchemes'])
        views = owner_source(VIEWS)
        self.assertIn('URL(string: "localdevvpn://").map { UIApplication.shared.canOpenURL($0) } ?? false', views)
        shell = owner_source(SHELL)
        setup = declaration(shell, 'struct V3SetupAssistantView: View {')
        section = declaration(setup, 'Section("LocalDevVPN") {')
        self.assertIn('V3ConnectionHelp(problem: .vpnAppMissing, next: .checksItself)', section)
        self.assertIn('V3ConnectionLinks(links: [.guide])', section)
        self.assertIn('contains(setup.tunnel.state), V3VPNApp.isInstalled {', setup)
        self.assertIn('V3ConnectionLinks(', declaration(shell, 'struct V3ConnectionView: View {'))
        # "Open Pairing File" really opens it, from both screens.
        self.assertIn('case "pairing": status.pairingPresented = true',
                      declaration(shell, 'private func operationSheetDidDismiss() {'))

    def test_a_locked_phone_does_not_end_an_operation_on_screen(self):
        views = owner_source(VIEWS)
        notice = declaration(views, 'struct V3KeepOpenNotice: View {')
        # Counted once per notice, so two at once neither lock the phone early nor keep the screen on for good.
        self.assertIn('guard !counted else { return }', notice)
        self.assertIn('app.isIdleTimerDisabled = Self.awake.appeared(idleTimerDisabled: app.isIdleTimerDisabled)', notice)
        self.assertIn('UIApplication.shared.isIdleTimerDisabled = Self.awake.disappeared()',
                      declaration(notice, '.onDisappear {'))
        steps = declaration(views, 'struct V3OperationStepList: View {')
        self.assertIn('if state == "working" {', steps)
        self.assertIn('if note.isEmpty { V3KeepOpenNotice(', steps)


if __name__ == '__main__':
    unittest.main()
