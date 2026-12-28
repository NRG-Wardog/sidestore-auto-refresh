"""What the app shows can be read: in the language of the person, in its direction, and at every text size."""
from pathlib import Path
import json
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.installation.test_connection_guide import LANGUAGES, MODEL, SHELL, VIEWS, catalog
from tests.owner_source import owner_root, owner_source
from tests.support.local_signin_owner_runtime import declaration
from tests.support.product_sources import ProductSource

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / 'tests/fixtures/v3_on_screen_text_harness.swift'
FAILURES = ROOT / 'tests/fixtures/v3_failure_texts_harness.swift'
TEXTS = 'LiveContainerSwiftUI/Utilities/V3Localization.swift'
SUPPORT = 'SideStoreSupport/SideStore.swift'
AUTOMATIC = ('LiveContainerSwiftUI/Models/V3AutomaticRefresh.swift', 'LiveContainerSwiftUI/Views/V3AutomaticRefreshView.swift')
REFRESH_PAGE = 'LiveContainerSwiftUI/Views/Settings/LCEmbeddedSideStoreRefreshView.swift'
SCREENS = (SHELL, VIEWS, MODEL, *AUTOMATIC, REFRESH_PAGE)
SCHEDULER = 'LiveContainerSwiftUI/App/AppDelegate.swift'
# SideStore's questions, and an example for every value that it puts into one of them.
ASKING = 'AltStore/AppDelegate.swift'
EXTENSIONS = 'SideStore/Core/Operations/PipelineExecutionHandler.swift'
UNSUPPORTED = 'SideStore/Core/Operations/Errors/VerificationError.swift'
PORTAL = 'Sources/DeveloperPortal/DeveloperPortalAPI.swift'
INSERTED = {
    'targetID': 'org.example.app', 'activeEffectiveID': 'org.example.app.TEAM', 'app.name': 'Example', 'permissions.count': '2',
    'list': 'com.example.one\ncom.example.two', 'appBundle.bundleIdentifier': 'org.example.app', 'sorted.count': '<count>',
    '$0.bundleIdentifier': 'org.example.app.widget', 'V3ReuseMainExplanation.offer(extensionCount: sorted.count)': '<offer>',
    'errorDescription': '<version>', 'appName': 'Example', 'compatibleVersion': '1.2',
    'originalGroup': 'group.example', 'correctedGroup': 'group.example.TEAM', '"\\(teamType)"': 'individual',
    'mismatchReason': 'differentTeam', '$0.name': '<name>', '$0.identifier': '<name>', '$0.serialNumber': '<name>',
    'ticket.runID': '00000000-0000-0000-0000-000000000001'}
# Calls that put their first text on the screen, and the rows that take it as "title:".
SHOWS = re.compile(r'(?<![\w.])(?:V3LocalizedText|V3LocalizedLabel|LocalizedStringKey|Text|Button|Label|Section|Toggle|TextField'
                   r'|SecureField|Picker|Link|DisclosureGroup|Menu|ProgressView|capacityRow)\('
                   r'|\.(?:navigationTitle|alert|confirmationDialog|accessibilityLabel|accessibilityHint|accessibilityValue)\('
                   r'|(?<![\w.])V3(?:Toggle|Text|Int|Picker)Row\([^"]*?title: ')
# A text that the code only compares, or that names a symbol, is not shown.
NOT_SHOWN = re.compile(r'(?:[!=]= *|(?:key|systemName|systemImage|verbatim): *|(?:contains|hasPrefix|hasSuffix|dropFirst)\( *|\[ *)$')
# A text that takes as many lines as it needs.
WHOLE = r'\s*\.fixedSize\(horizontal: false, vertical: true\)'
# A name, and the word on the small button of a source's app.
SAME_EVERYWHERE = {'SideStore', 'GET'}
# Texts in the app's own code that no screen shows as they are.
NOT_FOR_THE_SCREEN = {
    'Library', 'Application Support',  # Folders.
    'English', 'Remote Mac', 'On-Device', 'Configured Remote Server',  # A language in its own words, and the sign-in providers.
    'Failed: ', 'ID ошибки:',  # Starts of a line; the whole line has its words: "Failed: %@" and "Error ID:".
    # Only in a log, in an error ID or in the copied diagnostics.
    'Captured host localization context is unavailable', 'Connection readiness: ', 'VPN activation: ', 'VPN activation: not recorded',
    'DEBUG TEMPORARY ', 'DEBUG TEMPORARY failed step: ', 'SIGN-IN REPORT', 'SS-',
    'LiveContainer refresh',  # The name that iOS gets for the time after somebody leaves the app.
    # The screen says what V3ConnectionProblem makes of the failure instead.
    'Open LiveContainer in the foreground, then enable LocalDevVPN and retry refresh.', 'The LocalDevVPN activation link is unavailable.',
    'LiveContainer could not open LocalDevVPN. Open it, enable the connection, then retry refresh.',
    'No tunnel interface appeared after enabling LocalDevVPN. Open LocalDevVPN and retry refresh.'}


def literal(code, start, values=None):
    """The string literal that begins at this quote: its text, whether a value is inserted, and its end.
    With "values", the text has the example for every inserted value in it."""
    index, text, inserted = start + 1, '', False
    while code[index] != '"':
        if code[index] != '\\':
            text, index = text + code[index], index + 1
        elif code[index + 1] != '(':
            text, index = text + code[index:index + 2], index + 2
        else:
            inserted, value = True, expression(code, index + 2)
            text, index = text + (json.dumps(values[value])[1:-1] if values else ''), index + len(value) + 3
    return text, inserted, index + 1


def expression(code, start):
    """The code of one argument or value: everything before the comma or the bracket that ends it."""
    index, depth = start, 0
    while depth or code[index] not in ',)]}':
        if code[index] == '"':
            index = literal(code, index)[2]
            continue
        depth, index = depth + {**dict.fromkeys('([{', 1), **dict.fromkeys(')]}', -1)}.get(code[index], 0), index + 1
    return code[start:index]


def examples(code):
    """Every string literal of the code with its examples, and whether it has any."""
    index = 0
    while (index := code.find('"', index)) >= 0:
        text, inserted, index = literal(code, index, INSERTED)
        yield json.loads('"' + text.replace("\\'", "'") + '"'), inserted


def shown_literals(code, start):
    """Every literal without an inserted value in the first argument of a call, also in "a ? b : c"."""
    index, depth = start, 1
    while depth:
        if code[index] == '"':
            text, inserted, end = literal(code, index)
            if not inserted and not NOT_SHOWN.search(code[start:index]):
                yield json.loads('"' + text.replace("\\'", "'") + '"')
            index = end
            continue
        if code[index] == ',' and depth == 1:
            return
        depth, index = depth + {**dict.fromkeys('([{', 1), **dict.fromkeys(')]}', -1)}.get(code[index], 0), index + 1


def literals(code):
    """Every string literal of the code without an inserted value, and what stands before it on its line."""
    index = 0
    while index < len(code):
        if code.startswith('//', index):
            index = code.index('\n', index)
        elif code.startswith('"""', index):
            index = code.index('"""', index + 3) + 3
        elif code[index] == '"':
            text, inserted, end = literal(code, index)
            if not inserted:
                yield json.loads('"' + text.replace("\\'", "'").replace('\\u{', '\\\\u{') + '"'), code[code.rfind('\n', 0, index) + 1:index]
            index = end
        else:
            index += 1


def closure(code, start):
    """The code between the brace before this position and its partner."""
    index, depth = start, 1
    while depth:
        if code[index] == '"':
            index = literal(code, index)[2]
            continue
        depth, index = depth + {'{': 1, '}': -1}.get(code[index], 0), index + 1
    return code[start:index - 1]


class OnScreenTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.strings = catalog()

    def complete(self, key):
        row = self.strings.get(key, {}).get('localizations', {})
        return all({'stringUnit', 'variations', 'substitutions'} & set(row.get(language, {})) for language in LANGUAGES)

    def aliases(self):
        """Texts that the app says in other words."""
        source = re.search(r'displayAliases: \[String: String\] = \[\n(.*?)\n    \]\n', owner_source(TEXTS), re.S).group(1)
        found = dict(re.findall(r'"([^"]+)":\s+"([^"]+)",\n', source + '\n'))
        self.assertEqual(len(found), 176 + 84)
        self.assertEqual([text for text in found.values() if not self.complete(text)], [])
        return found

    def plain(self, language):
        """The texts of a language. Of a counted text the general form, as there is no plural table here."""
        texts = {}
        for key, row in self.strings.items():
            entry = row['localizations'].get(language, {})
            unit = entry.get('stringUnit') or entry.get('variations', {}).get('plural', {}).get('other', {}).get('stringUnit')
            if unit:
                texts[key] = unit['value']
        return texts

    def test_words_direction_and_results_in_every_language(self):
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        shell = owner_source(SHELL)
        attempt = declaration(shell, 'struct V3RefreshAllAttemptState {')
        reason = declaration(attempt, 'private static func targetReason(')
        explained = declaration(declaration(owner_source(SUPPORT),
                                            'public enum V3ProfileSelectionInvariant: String, CaseIterable {'),
                                'public var explanation: String {')
        self.assertIn('return detail + " No installation was started."', explained)
        # The start page says that the hold is gone and, on a line of its own, how the operation ended.
        self.assertIn('notice = "The recovery hold was cleared after your device check.\\n" +\n'
                      '                    V3OperationReconciliationPolicy.recoveredTitle(readback)\n', shell)
        ends = re.findall(r'return "([^"]+)"', declaration(declaration(
            shell, 'enum V3OperationReconciliationPolicy {'), 'static func recoveredTitle('))
        self.assertEqual(len(ends), 4)
        shown = {
            'keys': [key for key, row in self.strings.items() if 'en' in row.get('localizations', {})],
            'outcomes': sorted(set(re.findall(r'outcome(?: =|:) "(\w+)"', attempt)) |
                               set(*re.findall(r'outcome = [^\n]*\? "(\w+)" : "(\w+)"', attempt))),
            'reasons': [*re.findall(r'(?:return|reason:) "([^"\\]+)"', reason + attempt[attempt.index('outcome: "skipped"'):][:120]),
                        *(detail + ' No installation was started.' for detail in re.findall(r'detail = "([^"]+)"', explained))],
            'sentences': [
                'Profile renewal was verified for the attempted targets; 2 running app(s) were skipped. '
                'Future launch and certificate trust are not guaranteed.',
                *(f'The refresh hold was cleared after your device check. Recovered run state: {state}. No installation was repeated.'
                  for state in ('Completed', 'Failed', 'Cancelled', 'Unknown')),
                *(f'The recovery hold was cleared after your device check.\n{end}' for end in ends)]}
        self.assertIn('let recoveredState = ["completed": "Completed", "failed": "Failed", "cancelled": "Cancelled"][\n'
                      '                    record?["state"] as? String ?? ""] ?? "Unknown"\n', shell)
        self.assertEqual(shown['outcomes'], ['completed', 'failed', 'installed', 'skipped', 'unconfirmed', 'verified'])
        self.assertEqual(len(shown['reasons']), 19)
        shown['words'] = [self.aliases().get(reason, reason) for reason in shown['reasons']]
        self.assertEqual(sorted(set(shown['words']) - set(shown['reasons'])), [
            'Installed, but not confirmed. Check the app before you try again.',
            'It may already be changed. Check the app before you try again.'])
        shown['told'] = ['\n'.join(self.aliases().get(line, line) for line in text.split('\n')) for text in shown['sentences']]
        # A sentence with a number in it is found by its format, which has plainer words too.
        shown['told'][0] = 'This device confirmed the new expiration dates. Apps that were open were left out: 2.'
        self.assertEqual(sum(before != after for before, after in zip(shown['sentences'], shown['told'])), 2)
        self.assertGreater(len(shown['keys']), 2500)
        sources = {'Texts': owner_source(TEXTS), 'Results': 'import Foundation\n' + '\n'.join(declaration(shell, name) for name in (
            'struct V3RefreshAllTargetRow: Identifiable, Equatable {', 'struct V3RefreshAllOutcomeCounts: Equatable {',
            'enum V3RefreshResultText {', 'enum V3IssueAlertText {')) +
                       # The program goes through every way to start and every result.
                       '\n' + declaration(owner_source(REFRESH_PAGE), 'enum LiveContainerRefreshHistoryPresentation {').replace('private static let', 'static let'),
                   'Harness': HARNESS.read_text(encoding='utf-8')}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, source in sources.items():
                (root / f'{name}.swift').write_bytes(source.encode('utf-8'))
            for language in LANGUAGES:
                (root / f'{language}.lproj').mkdir()
                texts = self.plain(language)
                # The plural form of the English text; the app writes the same sentence with "app(s)" itself.
                texts = {key: key if language == 'en' and '%lld' in key else text for key, text in texts.items()}
                (root / f'{language}.lproj/Localizable.strings').write_bytes(plistlib.dumps(texts))
            (root / 'shown.json').write_text(json.dumps(shown), encoding='utf-8')
            built = subprocess.run([compiler, '-swift-version', '5', '-parse-as-library',
                                    *(str(root / f'{name}.swift') for name in sources), '-o', str(root / 'harness')],
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(root / 'harness'), str(root / 'shown.json')], capture_output=True, text=True,
                                    encoding='utf-8', timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('V3_ON_SCREEN_TEXT PASS', result.stdout)

    def questions(self):
        """What SideStore asks while somebody signs in or installs an app: the texts, and those with an example in them."""
        source = owner_source(ASKING, 'SideStore').replace('\r\n', '\n')
        asking = source[source.index('    private func ask(kind: String, '):source.index('// V3_DIRECT_INSTALL_EVIDENCE_V1')]
        found, kinds = set(), set()
        for call in re.finditer(r'(?<!func )\bask\(kind: "(\w+)", title: ', asking):
            kinds.add(call[1])
            title = expression(asking, call.end())
            message = re.compile(r',\s*message: ').match(asking, call.end() + len(title))
            found |= {*examples(title), *examples(expression(asking, message.end()))}
        self.assertEqual((len(kinds), len(re.findall(r'(?<!func )\bask\(kind: ', asking))), (16, 18))
        for label in re.finditer(r'"label": ', asking):
            found |= set(examples(expression(asking, label.end())))
        # Messages that are chosen before the question is asked.
        for name in ('private func chooseDeliveryMethod(', 'private func enterVerificationCode(', 'func resolveProvisioningError('):
            found |= {(text, False) for text, _ in literals(declaration(asking, name)) if re.match(r'[A-Z][\w-]* ', text)}
        for name in ('func v3ProvisioningGuidance(', 'func v3OperationErrorGuidance(', 'enum V3TwoFactorRetryPolicy {', 'enum V3AuthRepairURLPolicy {'):
            found |= {(text, False) for text, _ in literals(declaration(source, name)) if re.match(r'[A-Z][\w\'-]* ', text)}
        portal = declaration(owner_source(PORTAL, 'SideStore/Dependencies/SideSign'), 'public enum TwoFactorVerificationFailure: String, Sendable, Equatable {')
        found |= {(text, False) for text in re.findall(r'return "([^"]+)"', portal)}
        # Why a version does not run on this device.
        version, = (text for text, _ in found if '<version>' in text)
        found.remove((version, True))
        reasons = re.findall(r'NSLocalizedString\("(%@ (?:requires|does not support) iOS [^"]+)"', owner_source(UNSUPPORTED, 'SideStore'))
        self.assertIn('NSLocalizedString("This device is running iOS %@, but %@", comment: "")', owner_source(UNSUPPORTED, 'SideStore'))
        self.assertEqual(len(reasons), 3)
        for reason in reasons:
            reason = 'This device is running iOS 16.1, but ' + reason.replace('%@', 'Example', 1).replace('%@', '17.0')
            found.add((version.replace('<version>', reason), True))
        # Not the names of teams and certificates, and not the names of fields that no screen shows.
        texts = {text for text, inserted in found if not inserted and text.strip()} - {'step', 'mode', 'activeID', 'serials'}
        # LiveContainer names this one itself.
        self.assertIn('"label": key == "appendTeamID" ? "Append Team ID" : (row["label"] as? String ?? key)', owner_source(SHELL))
        texts = texts - {'appendTeamID'} | {'Append Team ID'}
        # It is a yes or no, so it is a switch. SideStore reads the two words that the switch gives.
        self.assertIn('answer["appendTeamID"] != "false"', source)
        form = declaration(owner_source(SHELL), 'struct V3PromptSection: View {')
        self.assertRegex(form, r'\} else if field\["key"\] == "appendTeamID" \{[^}]*?Toggle\(V3Localization\.prose\(field\["label"\] \?\? "", [^\n]*\n\s+'
                         + re.escape('get: { fields["appendTeamID"] != "false" }, set: { fields["appendTeamID"] = $0 ? "true" : "false" }'))
        return texts, sorted(text for text, inserted in found if inserted and '<name>' not in text)

    def test_every_failure_and_question_can_be_read(self):
        # Without words for the name of an action or a step, the whole sentence with it is lost.
        compiler = shutil.which('swiftc')
        if compiler is None:
            self.skipTest('Swift compiler unavailable')
        support, shell = owner_source(SUPPORT), owner_source(SHELL)
        operations, kinds = (re.findall(r'"(\w+)"', re.search(start + r': Set<String> = \[([^\]]+)\]', support).group(1))
                             for start in (r'private static let operations(?=: Set<String> = \["connect")', 'static let allowedKinds'))
        requests = re.findall(r'return "([^"]+)"', declaration(declaration(
            shell, 'enum V3DirectRecoveryPresentationPolicy {'), 'static func operationName('))
        self.assertEqual((len(operations), len(kinds), len(requests)), (25, 13, 9))
        for shown in ('"A previous \\(recovery.kind) may still be running"', '"Recover \\(record.kind)"',
                      '"A previous \\(V3DirectRecoveryPresentationPolicy.operationName(direct.operation)) has an unresolved result"'):
            self.assertEqual(shell.count(shown), 1, shown)
        names = {'operations': operations, 'sentences': [
            *(form.format(kind) for kind in kinds for form in ('A previous {} may still be running', 'Recover {}')),
            *(f'A previous {request} has an unresolved result' for request in requests),
            *re.findall(r'message: "(Refresh failed during [^"]+)"', owner_source(SCHEDULER))]}
        self.assertEqual(len(names['sentences']), 36)
        scheduler = owner_source(SCHEDULER)
        names['sentences'] += [text for text, inserted in examples(declaration(
            scheduler, 'static func acknowledgeUncertaintyAfterUserDeviceCheck(')) if inserted]
        self.assertEqual(len(names['sentences']), 38)
        # The pages of LiveContainer use its own copy of the code that this program runs.
        for shared in ('enum V3FailureGuidance {', 'enum V3AuthProvisioningRetryDispatchPolicy {', 'struct V3AuthAttemptFailureNotice: Equatable {',
                       'enum V3AuthPromptResponsePolicy {', 'enum V3AuthSessionUnavailablePolicy {'):
            self.assertEqual(declaration(shell, shared), declaration(owner_source(ASKING, 'SideStore'), shared), shared)
        # What the sign-in page knows, on a line of its own before the failure. In one line with it, both were lost.
        names['provisioning'] = [json.loads(f'"{text}"') for text in re.findall(
            r'"([^"]+could not confirm the provisioning result\.\\n)" \+\s+V3FailureGuidance\.message\(', shell)]
        self.assertEqual(len(names['provisioning']), 2)
        self.assertEqual(len(re.findall(r'essage = V3FailureGuidance\.text\(\s+V3AuthProvisioningRetryDispatchPolicy'
                                        r'\.whatHappened\(notDispatched\), then: notDispatched\.recovery\)\n', shell)), 3)
        self.assertEqual(shell.count('message = V3FailureGuidance.message(notDispatched)\n'), 1)
        # Nothing else puts a failure and its advice together, where the error ID could end up between them.
        self.assertNotRegex(shell, r'afeMessage(?: \+ "|\) \\\()')
        # SideStore asks, and LiveContainer shows the question.
        texts, names['questions'] = self.questions()
        self.assertGreater(len(texts), 150)
        self.assertEqual([text for text in sorted(texts) if not self.complete(self.aliases().get(text, text))], [])
        self.assertEqual(len(names['questions']), 13, names['questions'])
        extensions = owner_source(EXTENSIONS, 'SideStore')
        extensions = extensions[extensions.index('enum V3ReuseMainExplanation {'):extensions.index('// V3_REUSE_MAIN_EXPLANATION_END')]
        sources = {'Contract': '\n'.join(ProductSource(name).read_text() for name in (
            'v3_wire_contract.swift', 'combined_failure.swift', 'v3_behavioral_primitives.swift')) + '\n' + extensions,
            'Texts': owner_source(TEXTS), 'Harness': FAILURES.read_text(encoding='utf-8')}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, source in sources.items():
                (root / f'{name}.swift').write_bytes(source.encode('utf-8'))
            bundle = root / 'texts.bundle'
            for language in LANGUAGES:
                (bundle / f'{language}.lproj').mkdir(parents=True)
                (bundle / f'{language}.lproj/Localizable.strings').write_bytes(plistlib.dumps(self.plain(language)))
            (bundle / 'Info.plist').write_bytes(plistlib.dumps({
                'CFBundleIdentifier': 'test.failure-texts', 'CFBundleDevelopmentRegion': 'en', 'CFBundlePackageType': 'BNDL'}))
            (root / 'names.json').write_text(json.dumps(names), encoding='utf-8')
            built = subprocess.run([compiler, '-O', '-swift-version', '5', '-parse-as-library',
                                    *(str(root / f'{name}.swift') for name in sources), '-o', str(root / 'harness')],
                                   capture_output=True, text=True, timeout=300)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(root / 'harness'), str(bundle), str(root / 'names.json')], capture_output=True, text=True,
                                    encoding='utf-8', timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('V3_FAILURE_TEXTS PASS', result.stdout)

    def test_every_shown_text_has_its_translations(self):
        # Without one, a person reads English, or "Some details are unavailable", which happens in English too.
        missing = {}
        for path in SCREENS:
            code = owner_source(path)
            for call in SHOWS.finditer(code):
                for text in shown_literals(code, call.end()):
                    if re.search('[A-Za-z]{2}', text) and not text.startswith(('http', '\nError ID: ')) and not self.complete(text):
                        missing.setdefault(text, f'{path}:{code.count(chr(10), 0, call.start()) + 1}')
        self.assertEqual(set(missing), SAME_EVERYWHERE, missing)

    def test_plainer_words_reach_the_screen(self):
        # Only the app's own two text views know them. SwiftUI's Text("...") and Button("...") would show the old words.
        aliases, direct = self.aliases(), {}
        for path in SCREENS:
            code = re.sub(r'\bV3Localization\.prose\("[^"]+"', 'V3Localization.prose(words', owner_source(path))  # Knows them too.
            for call in SHOWS.finditer(code):
                if not call[0].startswith('V3Localized'):
                    direct.update({text: path for text in shown_literals(code, call.end()) if text in aliases})
            direct.update({text: path for text in re.findall(r'\bV3Localization\.string\("([^"\\]+)"', code) if text in aliases})
        self.assertEqual(direct, {})
        # The title of this button comes from a rule for every state, so it is no literal at the button.
        shell = owner_source(SHELL)
        self.assertEqual(shell.count('label: { V3LocalizedText(isTransitioning ? "Waiting..." : retryButtonTitle) }'), 2)
        self.assertEqual(len(re.findall(r'\bretryButtonTitle\b', shell)), 3)

    def test_the_component_agrees_about_its_setup_messages(self):
        # Its own check of the actual texts, in every language. The native build runs it too, but only after 23 minutes.
        if shutil.which('swiftc') is None:
            self.skipTest('Swift compiler unavailable')
        root, folder = owner_root('LiveContainer'), '.ci/comprehensive-diagnostics/'
        for path in (folder + 'generate_setup_localization_fixture.py', folder + 'setup_localization_harness.swift',
                     TEXTS, SHELL, SUPPORT, 'Resources/Localizable.xcstrings'):
            owner_source(path)  # Exactly the pinned files.
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, '-B', str(root / folder / 'generate_setup_localization_fixture.py'),
                                     '--candidate-root', str(root), '--output', directory, '--run'],
                                    capture_output=True, text=True, encoding='utf-8', timeout=600)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads((Path(directory) / 'cases.json').read_text(encoding='utf-8'))
        self.assertEqual((report['status'], report['case_count']), ('pass', len(set(report['cases']))))
        # These are shown in plainer words, and the check knows which ones.
        plainer = {key for key in self.aliases() if f'actual-source-copy-en-{key}' in report['cases']}
        self.assertEqual(len(plainer), 5)
        self.assertTrue({f'actual-source-copy-{language}-{key}' for language in LANGUAGES for key in plainer} <= set(report['cases']))

    def test_every_text_of_the_app_has_words(self):
        # Texts reach the screen through variables too, so every one in the app's own code counts.
        # The sentences with a name in them do not count: "Keep All" is not "Keep" and the name of something.
        aliases = self.aliases()

        def known(text):
            if self.complete(text) or text in aliases:
                return True
            text = text.strip('\n').rsplit('\nError ID: ', 1)[0]
            return not text.strip() or self.complete(text) or '\n' in text and all(known(line) for line in text.split('\n'))
        root, found, unknown = owner_root('LiveContainer'), 0, {}
        paths = [path.relative_to(root).as_posix() for path in sorted((root / 'LiveContainerSwiftUI').rglob('V3*.swift'))] + [REFRESH_PAGE]
        self.assertTrue(set(SCREENS) <= set(paths))
        for path in [*paths, SCHEDULER]:
            for text, before in literals(owner_source(path)):
                # One word with a capital letter, or more; not the name of a type, and not a line of the log.
                if not re.match(r'[A-Z][a-z]+[.!?]*$|[A-Z][\w-]*[ :-]', text) or re.search(r'\b(?:NSLog|print)\(', before):
                    continue
                found += 1
                if not known(text):
                    unknown[text] = path
        self.assertGreater(found, 1500)
        self.assertEqual(set(unknown), NOT_FOR_THE_SCREEN, unknown)

    def test_the_screens_use_these_texts(self):
        views = owner_source('LiveContainerSwiftUI/Utilities/V3LanguageSettings.swift')
        for view in ('struct V3LocalizedText: View {', 'struct V3LocalizedLabel: View {'):
            self.assertEqual(declaration(views, view).count('Text(verbatim: V3OnScreenText.of('), 1, view)
        notifications = owner_source(SCHEDULER)
        for part in ('title', 'body'):
            self.assertIn(f'content.{part} = V3OnScreenText.of(V3Localization.prose({part}, language: language), language: language)', notifications)
        refresh = declaration(owner_source(SHELL), 'struct V3RefreshAllButton: View {')
        row = declaration(refresh, 'private func targetRow(')
        for use in ('V3RefreshResultText.outcome(row, language: language)', 'V3RefreshResultText.reason(row, language: language)',
                    'expirationPresentation(row)'):
            self.assertEqual(row.count(use), 1, use)
        self.assertNotRegex(row, r'Text\((?:row\.(?:outcome|reason)|expiration\.text)')
        # VoiceOver reads the same line, with the date.
        self.assertRegex(row, r'accessibilityLabel\(Text\(verbatim: \[[^\n]*outcome\)", reason, expiration\?\.text \?\? ""\]')
        self.assertNotIn('Text(counts.summary)', refresh)
        # The state of the refreshes is shown on the start page and read by VoiceOver on the button.
        self.assertIn('return [buttonTitle, health.replacingOccurrences(of: "_", with: " ").capitalized]\n'
                      '            .map { V3Localization.prose($0, language: .resolve(displayLocale.identifier)) }.joined(separator: ", ")', refresh)
        states = set(re.findall(r'(?:defaults\.set\(|health: )"([A-Z_]+)"', notifications)) | {'UNKNOWN'}
        self.assertGreaterEqual(len(states), 10, states)
        self.assertEqual([state for state in sorted(states) if not self.complete(state.replace('_', ' ').title())], [])
        # The colour says how sure a date is; the words come from the texts tested above.
        dates = declaration(refresh, 'private func expirationPresentation(')
        for state, words, colour in (('expired', 'expired(expires', 'red'), ('verified', 'expires(expires, before: previous', 'secondary'),
                                     ('unverified', 'onlyReported(expires', 'orange'), ('unavailable', 'onlyBefore(previous', 'secondary')):
            self.assertRegex(dates, rf'case \.{state}:\s+guard let [^\n]+\s+return \(V3RefreshResultText\.{re.escape(words)}, language: language\), \.{colour}\)')

    def test_the_same_failure_is_said_once(self):
        # A page that shows two messages leaves the second one out when it says the same.
        shell = owner_source(SHELL)
        pages = [name for name in re.findall(r'^(?:private )?struct (\w+): View \{$', shell, re.M)
                 if all(shown in (page := declaration(shell, f'struct {name}: View {{')) for shown in ('V3LocalizedText(message)', 'V3LocalizedText(store.message)'))]
        self.assertEqual(pages, ['V3AnisetteView'])
        for name in pages:
            self.assertRegex(declaration(shell, f'struct {name}: View {{'),
                             r'if !store\.message\.isEmpty, store\.message != message \{\s+Section \{ V3LocalizedText\(store\.message\)')
        # The sign-in page tells a failure of the attempt, and below it what is wrong with the provisioning.
        self.assertEqual(shell.count('V3LocalizedText(auth.provisioningMessage)'), 1)
        below = declaration(shell, 'if auth.hasProvisioningProblem {')
        self.assertIn('let isToldAbove = !auth.provisioningMessage.isEmpty && auth.currentAttemptFailure.message.hasSuffix(auth.provisioningMessage)\n', below)
        self.assertRegex(below, r'if !isToldAbove \{\s+V3LocalizedText\(auth\.provisioningMessage\)')
        self.assertIn('if !isToldAbove, !auth.provisioningTechnical.isEmpty {', below)

    def test_an_alert_has_one_text(self):
        # iOS shows only the first text of an alert or a dialog. Everything after it would be missing.
        root, messages = owner_root('LiveContainer'), 0
        for path in sorted((root / 'LiveContainerSwiftUI').rglob('*.swift')):
            name = path.relative_to(root).as_posix()
            code = owner_source(name)
            for start in re.finditer(r'message:\s*\{', code):
                message = closure(code, start.end())
                # The number of a run is for diagnostics, and nobody misses it here.
                shown = re.findall(r'(?<![\w.])(?:Text|Label|V3LocalizedText|V3LocalizedLabel)\(',
                                   message.replace('Text(verbatim: "run_id=" + ticket.runID)', ''))
                self.assertEqual(len(shown), 1 + message.count('} else {'), f'{name}: {message}')
                messages += 1
        self.assertGreater(messages, 25)
        alert = declaration(owner_source(SHELL), 'private struct V3IssueAlert: ViewModifier {')
        self.assertRegex(alert, r'Text\(verbatim: V3IssueAlertText\.message\(status\.issue\?\.whatHappened \?\? status\.error \?\? "",\s+'
                                r'advice: status\.issue\?\.whatToDo \?\? "",\s+language: \.resolve\(displayLocale\.identifier\)\)\)')

    def test_a_page_over_another_one_has_the_direction_of_the_chosen_language(self):
        # iOS gives such a page the direction of the phone's language. With Hebrew chosen on an English phone,
        # the setup and the screen of an installation had Hebrew words, but ran from left to right.
        shell, chosen, pages, of_ios = owner_source(SHELL), '.modifier(V3PageDirection())', [], []
        for owner in ('struct V3PageDirection: ViewModifier {', 'struct V3UnifiedShell: View {'):
            for line in ('.environment(\\.layoutDirection, languageState.selected.isRightToLeft ? .rightToLeft : .leftToRight)\n',
                         '.background(V3HostLanguageUIKitBridge(language: languageState.selected))\n'):
                self.assertEqual(declaration(shell, owner).count(line), 1, f'{owner} {line}')
        for call in re.finditer(r'\.(?:sheet|fullScreenCover)\(', shell):
            end = call.end()
            while shell[end := end + len(expression(shell, end))] == ',':
                end += 1
            page = closure(shell, re.compile(r'\)\s*\{').match(shell, end).end())
            name = (re.search(r'\bV3\w+(?:View|Sheet|Picker)(?=\()', page) or ['the review of a replacement'])[0]
            # The file picker and the share sheet come from iOS. The preview of the diagnostics sets its direction itself.
            if name in ('V3FilePicker', 'V3ActivitySheet'):
                of_ios.append(name)
                self.assertIn(f'struct {name}: UIViewControllerRepresentable {{', shell)
                continue
            pages.append(name)
            if name == 'V3DiagnosticPreviewSheet':
                page = declaration(shell, f'struct {name}: View {{')
                # What it shows are the words of the code.
                self.assertRegex(page, r'Text\(text\)(?:\n\s+\.[^\n]+)+\n\s+\.environment\(\\\.layoutDirection, \.leftToRight\)\n')
            self.assertEqual(page.count(chosen), 1, f'{name}: {page}')
        self.assertEqual(sorted(set(pages)), [
            'V3AnisetteView', 'V3CertificatesView', 'V3ConnectionView', 'V3DiagnosticPreviewSheet', 'V3OperationSheet',
            'V3PairingView', 'V3SetupAssistantView', 'V3SignInView', 'the review of a replacement'])
        self.assertEqual((len(pages), len(of_ios)), (10, 5))

    def test_a_hebrew_line_does_not_take_its_direction_from_an_english_name(self):
        # iOS takes the direction of a line from its first letters. Only the app's own two text views set it; in
        # SwiftUI's Text("...") the name and the full stop stood at the wrong ends of the sentence.
        root, hebrew, wrong = owner_root('LiveContainer'), self.plain('he'), {}
        shell = owner_source(SHELL)
        rows = tuple(sorted(set(re.findall(r'\b(V3(?:Toggle|Text|Int|Picker)Row)\(store: ', shell))))
        self.assertEqual(rows, ('V3TextRow', 'V3ToggleRow'))
        for row in rows:
            self.assertIn('V3LocalizedText(title)', declaration(shell, f'struct {row}: View {{'))
        for path in sorted((root / 'LiveContainerSwiftUI').rglob('*.swift')):
            name = path.relative_to(root).as_posix()
            code = owner_source(name).replace('V3OnScreenText.of("', 'V3OnScreenText.of(verbatim: "')  # Sets it too.
            for call in SHOWS.finditer(code):
                if call[0].startswith(('V3Localized', *rows)):
                    continue
                for text in shown_literals(code, call.end()):
                    letters = re.sub(r'[^A-Za-z\u05d0-\u05ea]', '', re.sub(r'%(?:\d\$)?(?:@|l*d)', '', hebrew.get(text, '')))
                    if re.match('[A-Za-z]', letters) and re.search('[\u05d0-\u05ea]', letters):
                        wrong[text] = name
        self.assertEqual(wrong, {})

    def test_arrows_and_large_text(self):
        for path in SCREENS:
            self.assertNotRegex(owner_source(path), r'"(?:chevron|arrow)\.(?:right|left)[."]', 'not mirrored in Hebrew: ' + path)
        # The list draws the arrow of a row that opens a screen; a second one next to it only confuses.
        setup = declaration(owner_source(SHELL), 'struct V3SetupAssistantView: View {')
        self.assertNotIn('chevron', declaration(setup, 'private func rowContent('))
        # Very large text gets its own line instead of a break inside a word.
        step = declaration(owner_source(VIEWS), 'struct V3StepRow: View {')
        self.assertRegex(step, r'if textSize\.isAccessibilitySize \{[^}]*VStack\(alignment: \.leading, spacing: 2\) \{ name; stopped \}')
        row = declaration(owner_source(VIEWS), 'struct V3ValueRow<Value: View>: View {')
        self.assertRegex(row, r'if textSize\.isAccessibilitySize \{\s+VStack\(alignment: \.leading, spacing: 2\) \{ name; value \}' + WHOLE)
        operation = declaration(owner_source(SHELL), 'struct V3OperationSheet: View {')
        for name in ('Status', 'Progress'):
            self.assertIn(f'V3ValueRow(Text("{name}")) {{\n', operation)
        self.assertIn('V3ValueRow(Text("Status")) { V3LocalizedText(statusText)', declaration(owner_source(SHELL), 'struct V3SignInView: View {'))
        # The name of a step, and the reason and the dates in the list of Refresh All, are never cut off.
        self.assertRegex(declaration(step, 'private var name: some View {'), WHOLE)
        listed = declaration(declaration(owner_source(SHELL), 'struct V3RefreshAllButton: View {'), 'private func targetRow(')
        self.assertRegex(listed, r'\}\s+\}' + WHOLE)
        for shown in ('Text(verbatim: outcome)', 'Text(verbatim: reason)', 'Text(verbatim: expiration.text)'):
            line, = [line for line in listed.splitlines() if shown in line]
            self.assertNotIn('lineLimit', line)
        # How a refresh started and how it ended were two narrow columns, and long words were cut off.
        self.assertRegex(declaration(owner_source(REFRESH_PAGE), 'private func historyContent('),
                         r'VStack\([^)]*\) \{\s+Text\(verbatim: LiveContainerRefreshHistoryPresentation\.title\([^{}]*\)\)\)' + WHOLE)
        self.assertIn('V3ValueRow(Text(LocalizedStringKey(title))) {\n', declaration(owner_source(AUTOMATIC[1]), 'private func row('))


if __name__ == '__main__':
    unittest.main()
