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

from tests.owner_source import owner_root, owner_source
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
# As the WireGuard app names it. It has no Hebrew or Traditional Chinese name for this option.
ON_DEMAND = {'en': 'On-Demand Activation', 'he': 'On-Demand Activation', 'ru': 'Автоподключение',
             'zh-Hans': '按需启动', 'zh-Hant': 'On-Demand Activation'}
SETUP_VPN = 'Section(LocalizedStringKey(V3VPNApp.isInstalled ? "LocalDevVPN" : "VPN Tunnel")) {'


def catalog():
    return json.loads(owner_source('Resources/Localizable.xcstrings'))['strings']


def code_only(source):
    """Swift source without its texts and comments."""
    source = re.sub(r'"""(?:.|\n)*?"""|"(?:\\.|[^"\\\n])*"', '""', source)
    return re.sub(r'//[^\n]*|/\*(?:.|\n)*?\*/', '', source)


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
            # One module here, two in the app; the import between them has its own check below.
            sources.update({Path(path).stem: owner_source(path).replace('import SideStoreSupport\n', '') for path in (
                'LiveContainerSwiftUI/Models/V3SignInReport.swift',
                'LiveContainerSwiftUI/Utilities/V3Localization.swift', MODEL)})
            sources['Setup'] = '\n'.join(declaration(owner_source(SHELL), start) for start in (
                'struct V3SetupStepState: Equatable {', 'enum V3SetupConnectionCopy: String, CaseIterable {'))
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

    def test_every_file_of_the_app_imports_the_shared_module_it_uses(self):
        """The app and SideStoreSupport are two modules. Tests that compile both as one never notice a
        missing import; only the build on a Mac does."""
        shared = owner_source('SideStoreSupport/SideStore.swift')
        names = set(re.findall(r'^(?:@\w+(?:\([^)]*\))? +)*public (?:final |indirect )?'
                               r'(?:enum|struct|class|protocol|actor) (\w+)', shared, re.M))
        self.assertTrue({'CombinedFailure', 'V3DirectProfileVerificationPolicy', 'V3ServiceBridge'} <= names)
        used = re.compile(r'\b(?:' + '|'.join(sorted(names)) + r')\b')
        using, root = [], owner_root()
        for file in sorted((root / 'LiveContainerSwiftUI').rglob('*.swift')):
            path = file.relative_to(root).as_posix()
            code = code_only(owner_source(path))
            if used.search(code):
                using.append(path)
                self.assertRegex(code, r'(?m)^import SideStoreSupport$', path)
        self.assertTrue({MODEL, SHELL, 'LiveContainerSwiftUI/App/AppDelegate.swift'} <= set(using), using)

    def test_every_problem_step_and_link_over_the_service_reply(self):
        lines, strings = self.run_model()
        texts = [json.loads(line[5:])[0] for line in lines if line.startswith('TEXT ')]
        self.assertGreater(len(texts), 40)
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
        shown += re.findall(r'"([A-Z][^"\\]+\.)"', declaration(sheet, 'private func showFinishedText('))
        shown += re.findall(r'\? "([^"]+)" : outcome\.title', declaration(sheet, 'private var unconfirmedResult: String? {'))
        shown += re.findall(r'else if V3VPNApp\.isConnected \{\s+V3LocalizedText\("([^"]+)"\)',
                            declaration(shell, 'struct V3SetupAssistantView: View {'))
        shown += re.findall(r'connectionProblem != nil \? "([^"]+)"', sheet + refresh)
        shown += re.findall(r'title: "([^"]+)"', declaration(shell, 'func stagePickerIPA('))
        # What an unconfirmed installation says, and how the person closes it.
        shown += re.findall(r'return "([^"]+)"', declaration(
            owner_source('SideStoreSupport/SideStore.swift'), 'public static func unconfirmedInstall('))
        shown += re.findall(r'static let \w+ = "([^"]+)"', declaration(owner_source(MODEL), 'enum V3DeviceCheck {'))
        self.assertGreaterEqual(len(set(shown)), 23, shown)
        self.assertEqual([text for text in shown if not translated(text, strings)], [])

    def test_the_operation_screen_explains_a_connection_problem_before_it_offers_another_try(self):
        sheet = declaration(owner_source(SHELL), 'struct V3OperationSheet: View {')
        failed = sheet[sheet.index('        case "failed":\n            let failure ='):]
        failed = failed[:failed.index('        default: break')]
        # Only after the safety decision, and only when another attempt is allowed at all.
        order = ['failureContext.recordPipelineFailure(failure)', 'retryBlocked = ',
                 'let problem = retryBlocked ? nil : V3ConnectionProblem(failure,',
                 'vpnAppInstalled: V3VPNApp.isInstalled, vpnConnected: V3VPNApp.isConnected)',
                 'steps?.stop(at: failure, problem: problem)', 'if let problem { present(problem, for: failure) }',
                 'if retryAllowed, LiveContainerVPNInstallRecoveryPolicy.permitsRecovery(']
        self.assertEqual(sorted(map(failed.index, order)), list(map(failed.index, order)))
        self.assertEqual(sheet.count('V3ConnectionProblem('), 1)
        allowed = declaration(sheet, 'private var retryAllowed: Bool {')
        rules = ['!retryBlocked, !profileMutationObserved', 'guard request.recoverySessionID == nil else { return false }',
                 '(failureContext.retryDisposition == .prerequisite && connectionProblem?.canTryAgain == true)']
        self.assertEqual(sorted(map(allowed.index, rules)), list(map(allowed.index, rules)))
        shown = declaration(sheet, 'private func present(')
        self.assertIn('problem.message + "\\nNothing was changed on this device.\\n" + failure.diagnosticLabel', shown)
        self.assertIn('problem.diagnostics(vpnAppInstalled: V3VPNApp.isInstalled, vpnConnected: V3VPNApp.isConnected)', shown)
        # The app opens LocalDevVPN without showing an error first, and explains what is left if that fails.
        self.assertIn('if !message.isEmpty, !connectingVPN {', sheet)
        self.assertIn('note: connectingVPN ? whatToDo : ""', sheet)
        self.assertIn('present((connectionProblem ?? .vpnOff).afterActivation(error), for: failure)',
                      declaration(sheet, 'private func connectVPNAndRetry('))
        # "Tap Try Again" is only said where that button is.
        self.assertRegex(sheet, r'V3ConnectionHelp\(problem: connectionProblem, next: waitingForVPN \? \.goesOnByItself\s+'
                                r': retryAllowed \? \.tryAgain : \.startAgain\)')
        # A new attempt starts clean.
        for start in ('private func startAttempt(', 'private func retry() {'):
            block = declaration(sheet, start)
            self.assertIn('steps = V3OperationSteps(operation: request.operation)', block)
            self.assertIn('connectionProblem = nil', block)

    def test_the_steps_never_claim_a_result_that_is_not_known(self):
        shell = owner_source(SHELL)
        sheet = declaration(shell, 'struct V3OperationSheet: View {')
        state = declaration(sheet, 'private var stepState: String? {')
        self.assertIn('case "completed": return completionAwaitingSettlement || !resultConfirmed ? nil : "completed"', state)
        self.assertIn('connectingVPN ? "working" : needsDeviceConfirmation ? nil : "stopped"', state)
        self.assertIn('default: return nil', state)
        self.assertIn('steps?.advance(to: operationPhase)', declaration(sheet, 'private func apply('))
        self.assertIn('steps = nil', declaration(sheet, 'private func presentCurrentFailure() {'))
        # A look at the earlier operation tells how it ended, not how far it got.
        readback = sheet[sheet.index('retryBlocked = !V3OperationReconciliationPolicy.mayStartNewAttempt(readback)'):]
        self.assertLess(readback.index('steps = nil'), readback.index('message = '))
        refresh = declaration(shell, 'struct V3RefreshAllButton: View {')
        state = declaration(refresh, 'private var stepState: String? {')
        rules = ['attempt.counts?.isFullyVerified == true ? "completed" : nil', 'if attempt.monitorExpired { return nil }',
                 'return isBusy ? "working" : "stopped"']
        self.assertEqual(sorted(map(state.index, rules)), list(map(state.index, rules)))

    def test_refresh_all_uses_the_same_words_and_steps(self):
        refresh = declaration(owner_source(SHELL), 'struct V3RefreshAllButton: View {')
        failure = declaration(refresh, 'private func renderFailure(')
        order = ['V3ConnectionProblem($0, vpnAppInstalled: V3VPNApp.isInstalled, vpnConnected: V3VPNApp.isConnected)',
                 'steps?.stop(at: failure, problem: connectionProblem)',
                 'connectionProblem.message + "\\n" + failure.diagnosticLabel',
                 'connectionProblem.diagnostics(vpnAppInstalled: V3VPNApp.isInstalled,']
        self.assertEqual(sorted(map(failure.index, order)), list(map(failure.index, order)))
        # It says nothing about unchanged apps: a run can stop after some were renewed.
        self.assertNotIn('Nothing was changed', refresh)
        self.assertIn('steps?.advance(record: record, vpnConnected: V3VPNApp.isConnected)',
                      declaration(refresh, 'private func renderAttempt('))
        start = declaration(refresh, 'private func start() {')
        # A missing pairing file is explained in the same words, before there are any steps.
        order = ['V3RefreshPrerequisite.evaluate(', 'V3ConnectionProblem(failure, vpnAppInstalled: V3VPNApp.isInstalled,',
                 'connectionProblem = problem', 'steps = V3OperationSteps(operation: "refreshAll")']
        self.assertEqual(sorted(map(start.index, order)), list(map(start.index, order)))
        self.assertIn('note: steps.current == .network && V3VPNApp.isInstalled', refresh)
        for name in ('steps = nil', 'connectionProblem = nil'):
            self.assertIn(name, declaration(refresh, 'private func acknowledge() {'))
        self.assertIn('mayRetry(terminalFailure)', declaration(refresh, 'private func retryFailedAttempt() {'))
        self.assertIn('terminalFailure.retryDisposition == .prerequisite && connectionProblem?.canTryAgain == true',
                      declaration(refresh, 'private func mayRetry('))
        self.assertRegex(refresh, r'V3ConnectionHelp\(problem: connectionProblem, next: waitingForVPN \? \.goesOnByItself\s+'
                                  r': mayRetry\(terminalFailure\) \? \.tryAgain : \.startAgain\)')
        # The way to the pairing page frees the button, so Refresh All can start as soon as the file is there.
        pairing = declaration(refresh, 'private func openFailureRecovery(')
        pairing = pairing[pairing.index('case "pairing":'):pairing.index('default: break')]
        self.assertLess(pairing.index('acknowledge()'), pairing.index('status.pairingPresented = true'))
        # VoiceOver reads this hint for the button only, not for every step below it.
        self.assertEqual(refresh.count('.accessibilityHint('), 1)
        self.assertLess(refresh.index('.accessibilityHint('), refresh.index('V3OperationStepList('))

    def test_an_install_or_refresh_goes_on_by_itself_once_a_vpn_is_on(self):
        watcher = declaration(owner_source(VIEWS), 'func goesOnWithVPN(')
        # It says that it waits only while it does, and starts nothing behind another app.
        order = ['task(id: problem) {', 'guard let vpn = V3VPNReturn(problem: problem, vpnConnected: V3VPNApp.isConnected, now: Date())',
                 'waiting.wrappedValue = true', 'defer { waiting.wrappedValue = false }', 'while !Task.isCancelled {',
                 'vpn.next(vpnConnected: V3VPNApp.isConnected,', 'appActive: UIApplication.shared.applicationState == .active, now: Date())',
                 'case .stop: return', 'case .goOn: if goOn() { return }', 'Task.sleep(nanoseconds: 500_000_000)']
        self.assertEqual(sorted(map(watcher.index, order)), list(map(watcher.index, order)))
        shell = owner_source(SHELL)
        sheet = declaration(shell, 'struct V3OperationSheet: View {')
        refresh = declaration(shell, 'struct V3RefreshAllButton: View {')
        # Try Again without the tap: the same rules, and once for each tap. Only a tap may open
        # LocalDevVPN once more, so an install does not take the whole way of its button.
        install = '// Only a tap may open LocalDevVPN once more, so this is not the button\'s way.\n' \
                  '            guard !connectingVPN else { return false }\n            retry()'
        for screen, again, button, state in ((sheet, install, 'retryFromButton()', 'state'),
                                             (refresh, 'retryFailedAttempt()', 'retryFailedAttempt()', 'phase')):
            self.assertEqual(screen.count('.goesOnWithVPN('), 1)
            self.assertRegex(screen, r'\.goesOnWithVPN\(after: problemToGoOnFrom, waiting: \$waitingForVPN\) \{\s+'
                             + re.escape(again) + r'\s+if ' + state + r' == "failed" \{ return false \}\s+wentOnWithVPN = true\s+return true\s+\}')
            self.assertRegex(screen, r'Button \{ ' + re.escape(button) + r' \} label: \{\s*V3LocalizedText\([^{}]+\)\s*\}')
        self.assertIn('state == "failed" && retryAllowed && !connectingVPN && !wentOnWithVPN && !isDismissing ? connectionProblem : nil',
                      declaration(sheet, 'private var problemToGoOnFrom: V3ConnectionProblem? {'))
        self.assertIn('guard phase == "failed", !wentOnWithVPN, let terminalFailure, mayRetry(terminalFailure) else { return nil }',
                      declaration(refresh, 'private var problemToGoOnFrom: V3ConnectionProblem? {'))
        self.assertIn('wentOnWithVPN = false', declaration(sheet, 'private func retryFromButton() {'))
        self.assertIn('wentOnWithVPN = false', declaration(refresh, 'private func acknowledge() {'))

    def test_the_guide_lets_the_wireguard_tunnel_turn_on_by_itself(self):
        for language, name in README.items():
            page = (ROOT / name).read_text(encoding='utf-8')
            guide = page[page.index('<a id="wireguard"></a>'):]
            steps = re.findall(r'^\d\. .+$', guide[:guide.index('\n#### ', 40)], re.M)
            self.assertEqual([step[0] for step in steps], list('123456'), name)
            self.assertIn(f'**{ON_DEMAND[language]}**', steps[2], name)
            self.assertIn('**Wi-Fi**', steps[2], name)
            self.assertIn('26.4', steps[3], name)
            self.assertIn('**WireGuard EMP**', steps[4], name)

    def test_the_app_tells_people_with_wireguard_how_it_turns_on_by_itself(self):
        model, views, shell, strings = owner_source(MODEL), owner_source(VIEWS), owner_source(SHELL), catalog()
        tip = dict(re.findall(r'static let (\w+) = "([^"]+)"', declaration(model, 'enum V3WireGuardTip {')))
        for language, option in ON_DEMAND.items():
            text = strings[tip['text']]['localizations'][language]['stringUnit']['value']
            for needed in ('WireGuard', option, 'Wi-Fi'):
                self.assertIn(needed, text, language)
        view = declaration(views, 'struct V3WireGuardTipView: View {')
        for shown in ('V3LocalizedLabel(V3WireGuardTip.title, ', 'V3LocalizedText(V3WireGuardTip.text)'):
            self.assertIn(shown, view)
        # Where a VPN app is missing: in the first setup and when that stops an install or refresh.
        self.assertIn('if problem == .vpnAppMissing { V3WireGuardTipView() }',
                      declaration(views, 'struct V3ConnectionHelp: View {'))
        setup = declaration(shell, 'struct V3SetupAssistantView: View {')
        section = declaration(setup, SETUP_VPN)
        own, other = section.index('if V3VPNApp.isInstalled {'), section.index('} else if V3VPNApp.isConnected {')
        # With LocalDevVPN here as well, only for those who use WireGuard: the switch for it is on.
        used = 'if settings.bools["enableEMPforWireguard"] == true { V3WireGuardTipView() }'
        self.assertEqual(section[own:other].count(used), 1)
        self.assertNotIn('V3WireGuard', section[own:other].replace(used, ''), 'nobody else is bothered with it')
        self.assertEqual(setup.count('if await setup.reloadAndRecalculate(status: status) { await settings.load() }'), 1)
        # SideStore answers with this switch, under this name.
        service = owner_source('AltStore/AppDelegate.swift', 'SideStore')
        names = service[service.index('static let boolSettings: Set<String> = ['):]
        self.assertIn('"enableEMPforWireguard"', names[:names.index(']')])
        self.assertIn('for key in boolSettings { bools[key] = UserDefaults.standard.bool(forKey: key) }',
                      declaration(service, 'static func settingsGet() -> [String: Any] {'))
        for shown in ('V3LocalizedText(V3WireGuardTip.helper)', 'V3WireGuardTipView()'):
            self.assertIn(shown, section[other:section.index('} else { V3ConnectionHelp(')])
        # The guide does not tell them to enable an app they cannot get.
        now = '(vpnAppInstalled: V3VPNApp.isInstalled, vpnConnected: V3VPNApp.isConnected)'
        for shown in ('state: setup.tunnel.forAnyVPN' + now, 'V3LocalizedLabel(item.shownTitle' + now):
            self.assertEqual(setup.count(shown), 1, shown)
        # And in the settings: next to the switch for WireGuard while it is on, and at the connection.
        options = declaration(shell, 'struct V3CustomizationsView: View {')
        order = ['title: "WireGuard EMP", key: "enableEMPforWireguard")', 'V3LocalizedText(V3WireGuardTip.restart)',
                 'if store.bools["enableEMPforWireguard"] == true { V3WireGuardTipView() }']
        self.assertEqual(sorted(map(options.index, order)), list(map(options.index, order)))
        self.assertIn('if !V3VPNApp.isInstalled || store.bools["enableEMPforWireguard"] == true { V3WireGuardTipView() }',
                      declaration(shell, 'struct V3ConnectionView: View {'))
        self.assertEqual(shell.count('V3WireGuardTipView()') + views.count('V3WireGuardTipView()'), 5)

    def test_the_row_of_the_vpn_does_not_wait_for_sidestore(self):
        shell = owner_source(SHELL)
        reload = declaration(shell, 'func reloadAndRecalculate(status: V3SideStoreStatusStore) async -> Bool {')
        before, wait, after = reload.partition('await status.reloadAndWait()')
        self.assertTrue(wait)
        self.assertEqual(re.findall('.*refreshConnectionEvidence.*', before), ['        if tunnel.state != "unavailable" { refreshConnectionEvidence() }'])
        # Without Wi-Fi the row asks for that, and only another look at Wi-Fi ends it. The VPN itself never has this state.
        self.assertEqual(re.findall(r'\btunnel = V3SetupStepState\(state: "(\w+)", detail: "([^"]+)"\)', shell), [('unavailable', 'Needs Wi-Fi first')])
        self.assertNotIn('"unavailable"', declaration(shell, 'enum V3SetupConnectionEvidencePolicy {'))
        self.assertRegex(declaration(shell, 'func recalculate(status: V3SideStoreStatusStore) async {'),
                         r'network = V3SetupStepState\(state: "complete", detail: "Wi-Fi available"\)\n[^\n]+\n\s+refreshConnectionEvidence\(\)')

    def test_the_app_can_tell_whether_localdevvpn_is_installed(self):
        info = plistlib.loads(owner_source('LiveContainer/Info.plist').encode('utf-8'))
        self.assertIn('localdevvpn', info['LSApplicationQueriesSchemes'])
        views = owner_source(VIEWS)
        self.assertIn('URL(string: "localdevvpn://").map { UIApplication.shared.canOpenURL($0) } ?? false', views)
        shell = owner_source(SHELL)
        setup = declaration(shell, 'struct V3SetupAssistantView: View {')
        section = declaration(setup, SETUP_VPN)
        self.assertIn('V3ConnectionHelp(problem: .vpnAppMissing, next: .checksItself)', section)
        # Somebody with another VPN app is not told to install one.
        branches = ['if V3VPNApp.isInstalled {', '} else if V3VPNApp.isConnected {', '} else { V3ConnectionHelp(problem: .vpnAppMissing']
        self.assertEqual(sorted(map(section.index, branches)), list(map(section.index, branches)))
        self.assertIn('V3ConnectionLinks(links: [.guide])', section[section.index(branches[1]):section.index(branches[2])])
        self.assertIn('contains(setup.tunnel.state), V3VPNApp.isInstalled {', setup)
        connection = declaration(shell, 'struct V3ConnectionView: View {')
        self.assertIn('V3ConnectionLinks(', connection)
        self.assertIn('let _ = scenePhase', connection, 'looks again after a visit to the App Store')
        # "On" is asked of the interfaces of this device, for any VPN app.
        connected = declaration(views, 'static var isConnected: Bool {')
        for needed in ('getifaddrs(&first) == 0', 'freeifaddrs(first)', 'V3VPNTunnel.isVPN(interface: String(cString: entry.pointee.ifa_name),',
                       'ifa_flags & UInt32(IFF_UP) != 0', 'family: Int32(address.pointee.sa_family))'):
            self.assertIn(needed, connected)
        # "Open Pairing File" really opens it, from both screens.
        self.assertIn('case "pairing": status.pairingPresented = true',
                      declaration(shell, 'private func operationSheetDidDismiss() {'))

    def test_a_locked_phone_does_not_end_an_operation_on_screen(self):
        views = owner_source(VIEWS)
        notice = declaration(views, 'struct V3KeepOpenNotice: View {')
        # Counted once per notice, so two at once neither lock the phone early nor keep the screen on for good.
        appeared, left = declaration(notice, '.onAppear {'), declaration(notice, '.onDisappear {')
        self.assertLess(appeared.index('guard !counted else { return }'), appeared.index('V3ScreenAwake.hold()'))
        self.assertLess(left.index('guard counted else { return }'), left.index('V3ScreenAwake.release()'))
        awake = declaration(views, 'enum V3ScreenAwake {')
        self.assertIn('private static var awake = V3KeepAwake()', awake)
        self.assertIn('app.isIdleTimerDisabled = awake.appeared(idleTimerDisabled: app.isIdleTimerDisabled)', awake)
        self.assertIn('UIApplication.shared.isIdleTimerDisabled = awake.disappeared()', awake)
        # Refresh All goes on behind other pages, so it asks for itself, once for each start.
        run = declaration(declaration(owner_source(SHELL), 'struct V3RefreshAllButton: View {'), 'private func monitorRun(')
        self.assertIn('V3ScreenAwake.hold()\n        defer { V3ScreenAwake.release() }', run)
        self.assertLess(run.index('V3ScreenAwake.hold()'), run.index('while !Task.isCancelled'))
        steps = declaration(views, 'struct V3OperationStepList: View {')
        self.assertIn('if state == "working" {', steps)
        self.assertIn('if note.isEmpty { V3KeepOpenNotice(', steps)


if __name__ == '__main__':
    unittest.main()
