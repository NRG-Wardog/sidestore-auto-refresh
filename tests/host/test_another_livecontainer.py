"""LiveContainer2 and LiveContainer3 open shared apps and nothing else. They say so, show how an app gets
there, follow the folder with the shared apps, and offer no SideStore action that they cannot do."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.installation.test_connection_guide import LANGUAGES, SHELL, catalog, translated
from tests.owner_source import owner_root, owner_source
from tests.settings.test_v3_settings_layout import mask
from tests.support.local_signin_owner_runtime import declaration

HARNESS = Path(__file__).resolve().parents[1] / 'fixtures/another_livecontainer_harness.swift'
RULES = 'LiveContainerSwiftUI/Models/V3SecondaryContainer.swift'
PAGES = 'LiveContainerSwiftUI/Views/V3SecondaryContainerView.swift'
APP = 'LiveContainerSwiftUI/Models/LCAppModel.swift'
LIST = 'LiveContainerSwiftUI/Views/AppList/LCAppListView.swift'
SETTINGS = 'LiveContainerSwiftUI/Views/Settings/LCSettingsView.swift'
OTHERS = 'LiveContainerSwiftUI/Views/Settings/LCMultiLCManagementView.swift'
HERE, FIRST = 'V3ContainerPlacement.isSecondary', '!V3ContainerPlacement.isSecondary'
# What SideStore does or shows, and where the first LiveContainer has it.
PARTS = {SHELL: ['V3HomeView()', 'V3SourcesView()'], LIST: ['V3InstalledAppsSection('],
         SETTINGS: ['V3AccountSettings(', 'LCEmbeddedSideStoreRefreshView()']}
# Ways to SideStore that a button, a link, iOS or an older version can still reach.
WAYS = {SHELL: ['func perform(_ operation: String', 'func stageSharedIPA(', 'func reload(manual: Bool = true) {',
                'func reloadAndWait(manual: Bool = true)', 'func cleanupOrphanedStagedIPAs() async {',
                'private func routePendingSetup() {']}


def conditions(source, offset):
    """The conditions around a place in the code, from the inside out."""
    masked, depth, found = mask(source), 0, []
    index = offset
    while index > 0:
        index -= 1
        if masked[index] == '}':
            depth += 1
        elif masked[index] == '{':
            if depth:
                depth -= 1
                continue
            head = source[masked.rfind('\n', 0, index) + 1:index].strip()
            head = head[head.rfind('{') + 1:].strip()
            if head.endswith('else'):
                # The branch belongs to the condition before it.
                end = masked.rindex('}', 0, index)
                level, start = 1, end
                while level:
                    start -= 1
                    level += {'}': 1, '{': -1}.get(masked[start], 0)
                line = source[masked.rfind('\n', 0, start) + 1:start]
                found.append('not ' + line[line.rfind('if ') + 3:].strip())
            elif re.search(r'(?:^|\s)if ', head):
                found.append(head[head.rfind('if ') + 3:].strip())
    return found


def shown_in_another(sources):
    """Every SideStore part that another LiveContainer would show or start."""
    found = []
    for path, parts in PARTS.items():
        for part in parts:
            uses = [use.start() for use in re.finditer(r'(?<![\w.])' + re.escape(part), mask(sources[path]))]
            if not uses or any(not {FIRST, f'not {HERE}'} & set(conditions(sources[path], use)) for use in uses):
                found.append(part)
    for path, ways in WAYS.items():
        for way in ways:
            body = declaration(sources[path], way)
            body = re.sub(r'\s*//[^\n]*', '', body[body.index('{') + 1:]).lstrip()
            # Another reason to do nothing may come first.
            body = re.sub(r'^guard (?!' + re.escape(FIRST) + r')[^\n]* else \{ return[^\n]*\}\n\s*', '', body)
            if not body.startswith(f'guard {FIRST}'):
                found.append(way)
    for load in ('betaUpdateState.load(', 'idleTimeoutState.load('):
        if not re.search(r'\.task \{\s+guard ' + re.escape(FIRST) + r' else \{ return \}\s+await ' + re.escape(load), sources[SETTINGS]):
            found.append(load)
    links = declaration(sources[SHELL], 'private func dispatchURL(')
    if not re.search(r'\{\s+guard ' + re.escape(FIRST) + r' \|\| !V3SecondaryContainerGuide\.belongsToFirst\(url\) else \{\s+'
                     r'status\.explainFirstLiveContainer\(\)\s+return\s+\}', links):
        found.append('dispatchURL')
    pages = re.sub(r'//[^\n]*', '', sources[PAGES])
    found += [word for word in ('V3ServiceBridge', 'status.', '.perform(', 'runNow', 'V3SignIn', 'V3Setup') if word in pages]
    return found


class AnotherLiveContainerTests(unittest.TestCase):
    def sources(self):
        return {path: owner_source(path) for path in (SHELL, LIST, SETTINGS, PAGES)}

    def test_the_list_follows_the_shared_apps_and_their_data(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        adopt = declaration(owner_source(APP), '    private func adoptDataFolders() {')
        parts = {'Rules': owner_source(RULES), 'Harness': HARNESS.read_text(encoding='utf-8'),
                 'Follow': 'import Foundation\n' + declaration(owner_source(PAGES), 'extension SharedModel {')
                           + '\nextension LCAppModel {\n' + adopt.replace('private func', 'func') + '\n}\n'}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name, source in parts.items():
                (root / f'{name}.swift').write_bytes(source.encode('utf-8'))
            built = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library',
                                    *(str(root / f'{name}.swift') for name in parts), '-o', str(root / 'harness')],
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stderr)
            (root / 'phone').mkdir()
            result = subprocess.run([str(root / 'harness'), str(root / 'phone')], capture_output=True, text=True,
                                    encoding='utf-8', timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ANOTHER_LIVECONTAINER PASS', result.stdout)
        guides = {name: json.loads(text) for name, text in re.findall(r'^GUIDE (\w+) (.*)$', result.stdout, re.M)}
        self.assertEqual(set(guides), {'here', 'elsewhere'})
        strings = catalog()
        for guide in guides.values():
            self.assertEqual([text for text in [guide['title'], *guide['steps']] if not translated(text, strings)], [])
        self.assertEqual(guides['here']['steps'][:3], guides['elsewhere']['steps'][:3])

    def test_the_steps_name_what_is_on_the_screen(self):
        """Somebody who reads a step finds exactly that word on the page, in every language."""
        strings, rules = catalog(), owner_source(RULES)
        names = {'In LiveContainer, open Apps.': ['Apps'],
                 'Under LiveContainer Guests, hold the app and tap Settings.': ['LiveContainer Guests', 'lc.tabView.settings'],
                 'Tap Convert to Shared App, then Move.': ['lc.appSettings.toSharedApp', 'lc.common.move'],
                 'Come back here. The app is now under Apps.': ['Apps'],
                 'Open the other LiveContainer. The app is under Apps there.': ['Apps']}
        steps = re.findall(r'"([^"]+)"', declaration(rules, 'var steps: [String] {'))
        self.assertEqual(sorted(names), sorted(steps))

        def words(key, language):
            return strings[key]['localizations'][language]['stringUnit']['value']
        for step, shown in names.items():
            for language in LANGUAGES:
                for name in shown:
                    self.assertIn(words(name, language), words(step, language), (language, name))
        shell, settings = owner_source(SHELL), owner_source('LiveContainerSwiftUI/Views/AppList/AppSettings/LCAppSettingsView.swift')
        self.assertIn('LCAppListView().tabItem { Label("Apps", ', shell)
        self.assertIn('Text("LiveContainer Guests")', declaration(shell, 'struct V3InstalledAppsSection: View {'))
        self.assertRegex(owner_source('LiveContainerSwiftUI/Views/AppList/LCAppBanner/LCAppBannerViewController.swift'),
                         r'UIAction\(\s+title: V3Localization\.prose\("lc\.tabView\.settings"\)')
        self.assertIn('Button("lc.appSettings.toSharedApp".loc) {\n                            Task { await moveToAppGroup()}', settings)
        alert = settings[settings.index('.alert("lc.appSettings.toSharedApp".loc, isPresented: $moveToAppGroupAlert.show) {'):]
        self.assertIn('Text("lc.common.move".loc)', alert[:alert.index('} message: {')])

    def test_every_text_is_translated(self):
        rules = owner_source(RULES)
        title = declaration(rules, 'var title: String { isFromAnotherBuild')
        self.assertIn('? "\\(name) may be from an earlier version" : "Open \\(name) once" }', title)
        texts = {text for text in re.findall(r'"([^"\n]*)"', rules.replace(title, '')) if ' ' in text}
        texts |= {'%@ may be from an earlier version', 'Open %@ once'}
        texts |= set(re.findall(r'error = "([^"]+)" \+ "\\nError ID: SS-MULTI-D001"', owner_source(SHELL)))
        self.assertEqual(len(texts), 18, texts)
        strings = catalog()
        self.assertEqual([text for text in texts if not translated(text, strings)], [])

    def test_the_first_livecontainer_notices_an_older_copy(self):
        # Only a copy writes down its build, at every start, in the store that all of them share.
        start = declaration(owner_source('LiveContainerSwiftUI/App/AppDelegate.swift'),
                            'func application(_ application: UIApplication, didFinishLaunchingWithOptions')
        self.assertRegex(start, r'if V3ContainerPlacement\.isSecondary \{\s+V3ContainerBuilds\.remember\(V3ContainerBuilds\.own, '
                                r'for: LCUtils\.appUrlScheme\(\), in: LCUtils\.appGroupUserDefault\)\s+\}')
        page, rules = owner_source(OTHERS), owner_source(RULES)
        self.assertEqual(page.count('if !olderCopies.isEmpty {\n                Section { ForEach(olderCopies) { V3OlderCopyNotice(copy: $0) } }'), 1)
        # The same look that finds the installed ones, so the notice goes away after the next return to the page.
        self.assertIn('olderCopies = V3ContainerBuilds.older(than: V3ContainerBuilds.own, installed: installedSchemes.sorted(),',
                      declaration(page, 'private func refreshInstallationObservations() {'))
        # A copy that only has to be opened comes without the colour and the sign of a warning.
        notice = declaration(owner_source(PAGES), 'struct V3OlderCopyNotice: View {')
        for shown in ('V3LocalizedLabel(copy.title, systemImage: copy.isFromAnotherBuild ? "exclamationmark.triangle.fill" : "info.circle.fill")',
                      '.foregroundColor(copy.isFromAnotherBuild ? .orange : .primary)', 'V3LocalizedText(copy.advice)'):
            self.assertEqual(notice.count(shown), 1, shown)
        self.assertEqual(rules.count('LCBuilderCommit'), 1)
        # The page of automatic refresh names the one that is meant, which can be LiveContainer3 alone.
        self.assertIn('copies: V3AutomaticRefreshNeeds.copiesToLookAt))',
                      owner_source('LiveContainerSwiftUI/Views/Settings/LCEmbeddedSideStoreRefreshView.swift'))
        named = declaration(owner_source('LiveContainerSwiftUI/Views/V3AutomaticRefreshView.swift'), 'static var copiesToLookAt: [String] {')
        self.assertIn('let installed = ["livecontainer2", "livecontainer3"].filter {', named)
        self.assertIn('return V3ContainerBuilds.older(than: V3ContainerBuilds.own, installed: installed, in: LCUtils.appGroupUserDefault).map(\\.name)', named)

    def test_the_question_before_the_installation_can_be_read(self):
        # It was put together from English parts, and iOS showed them in every language.
        page = owner_source(OTHERS)
        self.assertIn('V3Localization.prose($0.summary)', page)
        self.assertIn('errorInfo = V3Localization.prose(preflight.summary)', page)
        self.assertIn('errorInfo = V3Localization.prose(v3Status.error ?? "The install could not be started.")', page)
        summary = declaration(owner_source('LiveContainerSwiftUI/Utilities/V3SourceAppPresentation.swift'), 'var summary: String {')
        texts = {re.sub(r'\\\([^()]*\)', '%lld', text) for text in re.findall(r'"((?:[^"\\]|\\[^n])*)"', summary)}
        texts = {text for text in texts if len(text) > 6} - {' of %lld'} | {'Active apps: %lld of %lld', 'The install could not be started.'}
        self.assertEqual(len(texts), 11, texts)
        self.assertEqual([text for text in sorted(texts) if not translated(text, catalog())], [])

    def test_no_sidestore_part_is_offered(self):
        self.assertEqual(shown_in_another(self.sources()), [])

    def test_the_first_livecontainer_keeps_its_pages(self):
        shell = owner_source(SHELL)
        tabs = declaration(shell, 'struct V3UnifiedTabs: View {')
        tabs = tabs[tabs.index('TabView('):tabs.index('.environmentObject(status)')]
        self.assertEqual(re.findall(r'(\w+)\(\)(?: \}\s+\}\s+| )?\.tabItem \{ Label\("(\w+)"', tabs),
                         [('V3HomeView', 'Home'), ('LCAppListView', 'Apps'), ('V3SourcesView', 'Sources'), ('LCSettingsView', 'Settings')])
        # Its home page never has to ask any more which LiveContainer it is in.
        self.assertNotIn('isSecondary', declaration(shell, 'private struct V3HomeView: View {'))
        self.assertIn('V3SharedAppSteps(guide: .elsewhere)', owner_source(OTHERS))

    def test_the_other_page_leads_back_and_shows_the_way(self):
        pages, app_list = owner_source(PAGES), owner_source(LIST)
        home = declaration(pages, 'struct V3SecondaryHomeView: View {')
        for needed in ('V3SecondaryContainerNotice()', 'sharedModel.selectedTab = .apps', 'V3SharedAppSteps(guide: .here)'):
            self.assertIn(needed, home)
        back = declaration(pages, 'struct V3OpenFirstLiveContainer: View {')
        self.assertIn('URL(string: "livecontainer://")', back)
        self.assertIn('V3LocalizedText(V3SecondaryContainerGuide.missing)', back)
        self.assertRegex(app_list, r'if sharedModel\.multiLCStatus == 2 \{\s+V3SharedAppCard\(\)')
        # It looks again when it comes back, and before the first LiveContainer starts an app here.
        tabs = declaration(owner_source(SHELL), 'struct V3UnifiedTabs: View {')
        active = tabs[tabs.index('UIApplication.didBecomeActiveNotification)) { _ in'):]
        self.assertIn('sharedModel.followSharedApps()', active[:active.index('.onReceive(')])
        launch = declaration(app_list, 'func launchAppWithBundleId(')
        self.assertLess(launch.index('sharedModel.followSharedApps()'), launch.index('for app in sharedModel.apps'))
        # The data folder that the other one made is looked for before a new one is made.
        run = declaration(owner_source(APP), 'func runApp(')
        self.assertRegex(run, r'if uiContainers\.isEmpty && uiIsShared \{\s+adoptDataFolders\(\)\s+\}\s+if uiContainers\.isEmpty \{')

    def test_the_placement_check_of_the_component_passes(self):
        path = 'tests/test_container_placement.py'
        owner_source(path)
        result = subprocess.run([sys.executable, '-B', str(owner_root() / path)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stderr, r'Ran 4 tests[^\n]*\n\nOK\n')

    def test_a_part_that_comes_back_is_noticed(self):
        """Each change puts one way to SideStore back into LiveContainer2."""
        changes = [
            (SHELL, 'if V3ContainerPlacement.isSecondary { V3SecondaryHomeView() } else { V3HomeView() }', 'V3HomeView()', 'V3HomeView()'),
            (SHELL, 'if V3ContainerPlacement.isSecondary { V3SecondaryHomeView() } else { V3HomeView() }',
             'if V3ContainerPlacement.isSecondary { V3HomeView() } else { V3SecondaryHomeView() }', 'V3HomeView()'),
            (SHELL, 'if !V3ContainerPlacement.isSecondary {\n                V3SourcesView()', 'if true {\n                V3SourcesView()', 'V3SourcesView()'),
            (LIST, 'if !V3ContainerPlacement.isSecondary {\n                    V3InstalledAppsSection(',
             'if V3ContainerPlacement.isSecondary {\n                    V3InstalledAppsSection(', 'V3InstalledAppsSection('),
            (SETTINGS, 'Section { V3SecondaryContainerNotice() }\n', 'V3AccountSettings(betaUpdateState: betaUpdateState)\n', 'V3AccountSettings('),
            (SETTINGS, 'if !V3ContainerPlacement.isSecondary {\n                    Section {\n                        NavigationLink { LCEmbedded',
             'if sharedModel.multiLCStatus != 1 {\n                    Section {\n                        NavigationLink { LCEmbedded',
             'LCEmbeddedSideStoreRefreshView()'),
            (SETTINGS, 'guard !V3ContainerPlacement.isSecondary else { return }\n            await betaUpdateState', 'await betaUpdateState', 'betaUpdateState.load('),
            (SETTINGS, 'guard !V3ContainerPlacement.isSecondary else { return }\n            await idleTimeoutState', 'await idleTimeoutState', 'idleTimeoutState.load('),
            (SHELL, '        guard !V3ContainerPlacement.isSecondary || !V3SecondaryContainerGuide.belongsToFirst(url) else {',
             '        guard !V3ContainerPlacement.isSecondary else {', 'dispatchURL'),
            (SHELL, 'guard !V3ContainerPlacement.isSecondary,\n              LCUtils.appGroupUserDefault.bool(forKey: "V3PendingSetupAssistant")',
             'guard LCUtils.appGroupUserDefault.bool(forKey: "V3PendingSetupAssistant")', 'private func routePendingSetup() {'),
            (PAGES, 'V3OpenFirstLiveContainer()\n        }\n        .frame', 'Button("x") { status.reload() }\n        }\n        .frame', 'status.'),
        ]
        for way in WAYS[SHELL][:5]:
            body = declaration(owner_source(SHELL), way)
            changes.append((SHELL, body, body.replace(f'guard {FIRST}', 'guard true', 1), way))
        for path, old, new, noticed in changes:
            with self.subTest(noticed=noticed, change=new[:60]):
                sources = self.sources()
                self.assertGreaterEqual(sources[path].count(old), 1, old)
                sources[path] = sources[path].replace(old, new, 1)
                self.assertIn(noticed, shown_in_another(sources))


if __name__ == '__main__':
    unittest.main()
