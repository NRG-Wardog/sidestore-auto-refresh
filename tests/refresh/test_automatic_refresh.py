"""What automatic refresh says about itself, when it starts, and what happens when an app closes LiveContainer.

The scheduler itself runs in test_refresh_scheduler; here is what people see of it, and the code that asks it.
None of this is proof that iOS starts a refresh on a real device.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.owner_source import owner_source
from tests.support.product_sources import declaration_end

HOST = 'LiveContainerSwiftUI/App/AppDelegate.swift'
MODEL = 'LiveContainerSwiftUI/Models/V3AutomaticRefresh.swift'
VIEW = 'LiveContainerSwiftUI/Views/V3AutomaticRefreshView.swift'
PAGE = 'LiveContainerSwiftUI/Views/Settings/LCEmbeddedSideStoreRefreshView.swift'
SHELL = 'LiveContainerSwiftUI/Views/V3UnifiedShell.swift'
APP = 'LiveContainerSwiftUI/Models/LCAppModel.swift'
LIST = 'LiveContainerSwiftUI/Views/AppList/LCAppListView.swift'

STATES = r'''
@main struct States {
    typealias Facts = V3AutomaticRefreshFacts
    typealias State = V3AutomaticRefreshState

    static func main() {
        // One fact after the other, from what only takes time to what has to be done first.
        var facts = Facts()
        precondition(State(facts) == .off)
        let steps: [(State, (inout Facts) -> Void)] = [
            (.on, { $0.isOn = true }),
            (.missing, { $0.isMissing = true }),
            (.lowPower, { $0.lowPowerMode = true }),
            (.restricted, { $0.backgroundRefresh = .restricted }),
            (.notAllowed, { $0.backgroundRefresh = .off }),
            (.refreshByHand, { $0.waitsForRefreshByHand = true }),
            (.impossible, { $0.isPossible = false }),
            (.reopen, { $0.waitsForReopening = true }),
            (.unknownResult, { $0.hasUnknownResult = true }),
            (.running, { $0.isRunning = true }),
        ]
        for (state, change) in steps {
            change(&facts)
            precondition(State(facts) == state, "\(State(facts)) instead of \(state)")
        }
        precondition(Set(steps.map { $0.0.rawValue } + ["off"]).count == State.allCases.count)
        // Somebody who does not use automatic refresh hears nothing about what it needs, but does hear about a
        // refresh by hand that was cut off.
        facts = Facts()
        facts.lowPowerMode = true
        facts.backgroundRefresh = .off
        facts.waitsForRefreshByHand = true
        precondition(State(facts) == .off)
        facts.hasUnknownResult = true
        precondition(State(facts) == .unknownResult)

        for state in State.allCases {
            precondition(!state.title.isEmpty && !state.title.hasSuffix(".") && state.advice.hasSuffix("."), "\(state)")
            precondition(!state.symbol.contains(" "))
        }
        precondition(Set(State.allCases.map(\.advice)).count == State.allCases.count)
        precondition(State.allCases.filter(\.needsAttention).count == 8)
        let needs = V3AutomaticRefreshNeeds.steps(hasAnotherLiveContainer: false)
        precondition(needs.count == 4 && V3AutomaticRefreshNeeds.steps(hasAnotherLiveContainer: true).count == 5)
        // An older copy writes into the same plan. Each one that may be old has a step with its own name.
        let copies = ["LiveContainer2", "LiveContainer3"]
        precondition(V3AutomaticRefreshNeeds.steps(hasAnotherLiveContainer: true, copies: copies).count == 7)
        for copy in copies {
            let steps = V3AutomaticRefreshNeeds.steps(hasAnotherLiveContainer: false, copies: [copy])
            precondition(steps.count == 5 && steps[4].hasPrefix("Look at \(copy) in Settings, under Multiple LiveContainers."), steps[4])
        }
        for word in ["Background App Refresh", "Low Power Mode", "Wi-Fi", "LocalDevVPN", "WireGuard", "charge", "app switcher"] {
            precondition(needs.contains { $0.contains(word) }, word)
        }
        print("AUTOMATIC_REFRESH_STATES PASS")
    }
}
'''


def block(source, anchor):
    if source.count(anchor) != 1:
        raise ValueError(f'{source.count(anchor)} times: {anchor}')
    start = source.index(anchor)
    return source[start:declaration_end(source, start)]


def in_order(code, *parts):
    """Every part once, one after the other."""
    places = []
    for part in parts:
        if code.count(part) != 1:
            raise ValueError(f'{code.count(part)} times: {part}')
        places.append(code.index(part))
    if places != sorted(places):
        raise ValueError(f'not in this order: {parts}')


def verify_opening(model, app_list):
    """An app that takes LiveContainer's place asks the scheduler first, and nothing is prepared before the answer."""
    in_order(block(model, 'func runApp(multitask: Bool? = nil,'),
             'let multitask = classicMode == 0 ? (multitask ?? shouldLaunchInMultitaskMode) : false',
             'if !multitask, await !LiveContainerAutoRefreshScheduler.mayCloseForAnApp() {',
             'if let delegate, await delegate.showRefreshRunningAlert() != true { return }',
             'await LiveContainerAutoRefreshScheduler.closeForAnApp()',
             'isAppRunning = true',
             'UserDefaults.standard.set(bundleIdOverride, forKey: "selected")',
             'LCSharedUtils.launchToGuestApp(withClassicMode: classicMode)')
    question = app_list[app_list.index('.alert("A refresh is running", isPresented: $refreshRunningAlert.show) {'):]
    question = question[:question.index('.alert(', 1)]
    in_order(question, 'Button("Open Anyway", role: .destructive) { refreshRunningAlert.close(result: true) }',
             'Button("Wait", role: .cancel) { refreshRunningAlert.close(result: false) }')
    in_order(block(app_list, 'func showRefreshRunningAlert() async -> Bool? {'), 'return await refreshRunningAlert.open()')


def verify_start(host):
    """iOS also starts the app without a screen. Only an open screen may start a refresh without iOS's own task."""
    launch = block(host, 'func application(_ application: UIApplication, didFinishLaunchingWithOptions')
    in_order(launch, 'LiveContainerAutoRefreshScheduler.register()',
             'forName: UIScene.didActivateNotification',
             'LiveContainerAutoRefreshScheduler.screenBecameActive()',
             'forName: UIScene.didEnterBackgroundNotification',
             'LiveContainerAutoRefreshScheduler.cancelWaitingStart()')
    if 'execute(' in block(host, 'static func recoverAfterLaunchOrResume() {'):
        raise ValueError('settling an earlier refresh starts a new one')


class AutomaticRefreshTests(unittest.TestCase):
    def test_the_state_names_what_has_to_be_done_first(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'States.swift').write_text(owner_source(MODEL) + STATES, encoding='utf-8')
            built = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library', str(root / 'States.swift'), '-o', str(root / 'states')],
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(root / 'states')], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('AUTOMATIC_REFRESH_STATES PASS', result.stdout)

    def test_an_app_does_not_cut_a_refresh_off_unasked(self):
        model, app_list = owner_source(APP), owner_source(LIST)
        verify_opening(model, app_list)
        guard = 'if !multitask, await !LiveContainerAutoRefreshScheduler.mayCloseForAnApp() {'
        for broken in (model.replace(guard, 'if false {'),
                       model.replace('await delegate.showRefreshRunningAlert() != true { return }', 'await delegate.showRefreshRunningAlert() != true { }'),
                       model.replace('            await LiveContainerAutoRefreshScheduler.closeForAnApp()\n', ''),
                       model.replace('        // Without a window of its own', '        await MainActor.run { isAppRunning = true }\n        // Without a window of its own')):
            self.assertNotEqual(broken, model)
            with self.assertRaises(ValueError):
                verify_opening(broken, app_list)
        swapped = app_list.replace('refreshRunningAlert.close(result: true)', 'refreshRunningAlert.close(result: false)')
        self.assertNotEqual(swapped, app_list)
        with self.assertRaises(ValueError):
            verify_opening(model, swapped)

    def test_nothing_starts_before_a_screen_is_open(self):
        host = owner_source(HOST)
        verify_start(host)
        for broken in (host.replace('                LiveContainerAutoRefreshScheduler.screenBecameActive()\n', ''),
                       host.replace('                LiveContainerAutoRefreshScheduler.cancelWaitingStart()\n', ''),
                       host.replace('        LiveContainerAutoRefreshScheduler.schedule()\n        NotificationCenter',
                                    '        LiveContainerAutoRefreshScheduler.schedule()\n        LiveContainerAutoRefreshScheduler.screenBecameActive()\n        NotificationCenter'),
                       host.replace('        verifyPendingHostHandoff()\n        observeMissedDeadline(now: Date())\n',
                                    '        verifyPendingHostHandoff()\n        Task { @MainActor in await execute(source: "launch_or_resume") }\n')):
            self.assertNotEqual(broken, host)
            with self.assertRaises(ValueError):
                verify_start(broken)

    def test_the_page_and_home_only_read(self):
        view = owner_source(VIEW)
        for writes in ('.set(', 'removeObject(', '.schedule()', 'runNow(', 'post(name:', '.register('):
            self.assertNotIn(writes, view)
        # The same state on both pages, and the refresh page always has the text for somebody who helps.
        page, shell = owner_source(PAGE), owner_source(SHELL)
        for screen, use in ((page, 'V3AutomaticRefreshStatusView(facts: facts)'), (shell, 'V3AutomaticRefreshStatusView(facts: facts, isSummary: true)')):
            self.assertEqual(screen.count(use), 1, use)
        status = page[page.index('Section("Status") {'):page.index('Label("Refresh All", systemImage: "arrow.clockwise")')]
        copy = status.index('Button(LocalizedStringKey(copied ? "Copied" : "Copy Refresh Diagnostics")) {')
        errors = status.index('if !lastError.isEmpty {')
        self.assertGreater(copy, errors + len(block(status, 'if !lastError.isEmpty {')))
        self.assertIn('technical += LiveContainerAutoRefreshScheduler.planDiagnostics()', page)
        # A refresh that is running has the same mark as one with an unknown result.
        self.assertIn('if !uncertainMutation.isEmpty, !facts.isRunning {', status)
        self.assertIn('.disabled(manualRefreshRequest != nil || facts.isRunning)', page)
        # The state follows what the scheduler plans, does and writes down, and what iOS allows.
        reader = block(view, 'struct V3AutomaticRefreshReader<Content: View>: View {')
        for change in ('runStateChangedNotification', 'planChangedNotification', 'LiveContainerRefreshHistoryStore.didChange',
                       'didBecomeActiveNotification', 'backgroundRefreshStatusDidChangeNotification', 'NSProcessInfoPowerStateDidChange'):
            self.assertEqual(reader.count(change), 1, change)


if __name__ == '__main__':
    unittest.main()
