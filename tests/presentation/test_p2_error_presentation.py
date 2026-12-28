"""Selected-language prose and raw diagnostic separation. Native execution is explicit."""
import hashlib,json,os,plistlib,re,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HOST=Path(os.environ['MAINTAINED_LIVE_CONTAINER_TEST_SOURCE']) if os.environ.get('MAINTAINED_LIVE_CONTAINER_TEST_SOURCE') else None
AVAILABLE=bool(HOST and (HOST/'LiveContainerSwiftUI/Utilities/V3Localization.swift').is_file())
@unittest.skipUnless(AVAILABLE,'not_applicable: selected source has no P2 localization')
class ErrorPresentationTests(unittest.TestCase):
 def test_display_boundary_is_fail_closed_and_keeps_original_snapshot(self):
  s=(HOST/'LiveContainerSwiftUI/Utilities/V3Localization.swift').read_text()
  boundary=s.split('static func prose(',1)[1].split('// Explicit reviewed display formats.',1)[0]
  self.assertIn('?? unavailableDetails(language: language, bundle: bundle)',boundary)
  self.assertIn('selectedString',boundary)
  self.assertNotIn('for code in [language.rawValue, "en"]',boundary)
  self.assertIn('let original: String',s)
  self.assertIn('var errorDescription: String? { original }',s)
  self.assertIn('(error as? Self) ?? .raw(error.localizedDescription)',s)
  self.assertIn('suffix.prefix { !$0.isWhitespace }',s)
  self.assertIn('translatedProse(remainder, language: language, bundle: bundle, depth: depth + 1)',s)
  self.assertNotIn('let message = prose(',boundary)
  self.assertNotIn('AppleLanguages', '\n'.join(l for l in s.splitlines() if not l.lstrip().startswith('//')))
  picker=(HOST/'LiveContainerSwiftUI/Utilities/V3LanguageSettings.swift').read_text()
  self.assertIn('value.rendered(language: .resolve(locale.identifier))',picker)
  self.assertIn('@ObservedObject private var languageState = V3HostLanguageState.shared',picker)
  self.assertIn('V3HostLanguageState(defaults: V3Localization.hostDefaults)',picker)
  self.assertNotIn('.id(',picker)
 def test_nested_error_arguments_are_never_opaque(self):
  rows=json.loads((ROOT/'tests/fixtures/p2_localization_contracts/dynamic-format-contract.json').read_text())['entries']
  for key,index in [('Failed to contact SideJITServer: %@',0),('Failed to contact JitStreamer-EB server: %@',0),('Failed to move %@ to %@. %@',2),('Source is not reachable: %@. %@',1)]:
   row=next(x for x in rows if x['formatKey']==key)
   self.assertTrue(row['localizeArguments'][index],key)
  row=next(x for x in rows if x['formatKey']=='Error ID: %@')
  self.assertIsNone(re.fullmatch(row['pattern'],'Error ID: SS-X Provider prose must not be an ID'))
 def test_new_catalog_keys_keep_placeholders_in_every_language(self):
  catalog=json.loads((HOST/'Resources/Localizable.xcstrings').read_text())['strings']
  keys=['Some details are unavailable in the selected language.','Install %@','Update %@','Back up %@','Restore %@','Enable JIT for %@','Remove %@ from library and erase its backups','Delete %@ and erase its data and backups','%@ completed successfully.','%@, expires %@','SideStore status: %@, %@']
  for key in keys:
   helper=(HOST/'LiveContainerSwiftUI/Utilities/V3Localization.swift').read_text()
   language_cases=helper.split('enum V3AppLanguage:',1)[1].split('static let storageKey',1)[0]
   languages=re.findall(r'=\s*"([^"]+)"',language_cases)
   self.assertTrue(languages)
   self.assertEqual(len(languages),len(set(languages)))
   for language in languages:
    value=catalog[key]['localizations'][language]['stringUnit']['value']
    self.assertEqual(value.count('%@'),key.count('%@'))
    self.assertTrue(value)
 def test_dynamic_shell_surfaces_and_opaque_values_are_separate(self):
  s=(HOST/'LiveContainerSwiftUI/Views/V3UnifiedShell.swift').read_text()
  for old in ['            Text(progress)\n','                    Text(ping).font','                Text(title).font(.headline)','            Text(title).font(.subheadline)','Toggle(title, isOn:', '" (exp "']:
   self.assertFalse(old in s,old)
  for raw in ['Text(app.name)','Text(app.bundleID)','Text(cert.serial)','Text(auth.team)','Text(option["label"] ?? "")']:
   self.assertIn(raw,s)
  self.assertIn('.navigationTitle(V3Localization.prose(request.title',s)
  self.assertIn('SideStore status: %@, %@',s)
 def test_provenance_is_explicit_for_names_and_wire_fallbacks(self):
  shell=(HOST/'LiveContainerSwiftUI/Views/V3UnifiedShell.swift').read_text()
  self.assertIn('if kind == "team" { Text(option["label"] ?? "") }',shell)
  self.assertIn('String(identifier.dropFirst("remove:".count))',shell)
  self.assertIn('detail: status.account, detailIsOpaque: true',shell)
  self.assertIn('if state.detailIsOpaque { Text(state.detail) }',shell)
  self.assertIn('if accountPresent == true { opaqueHealthRows.insert("Account") }',shell)
  self.assertIn('if teamPresent == true { opaqueHealthRows.insert("Team") }',shell)
  from tests.support.product_sources import read_product_source
  runtime=read_product_source('v3_headless_runtime.swift')
  health=runtime.split('static func health()',1)[1].split('static func ',1)[0]
  self.assertIn('"activeAccountPresent": activeAccount != nil',health)
  self.assertIn('"activeTeamPresent": team != nil',health)
  self.assertIn('"account": account, "team": team?.name ?? "No active team"',health)
 def test_historical_compiled_translations_are_preserved_by_current_source(self):
  import sys
  sys.path.insert(0,str(ROOT/'scripts'))
  import p2_localization_contract as compiled
  catalog_path=HOST/'Resources/Localizable.xcstrings'
  catalog=json.loads(catalog_path.read_text())['strings']
  # The compiled manifest seals the original 2,088-key P2 fixture, not
  # the growing maintained owner catalog. Preserve that historical binding
  # and every original translation without blessing a replacement hash.
  self.assertEqual(compiled.TRANSLATION_MANIFEST['sourceCatalogSHA256'],
                   'a99d3776639f767c0b9a85432be6d129a5a95b437d0919304383ac9f4c39d9ba')
  for language in compiled.LANGUAGES:
   expected={key:row['localizations'][language]['stringUnit']['value'] for key,row in catalog.items() if 'stringUnit' in row['localizations'][language] and not row['localizations'][language].get('substitutions')}
   self.assertEqual(len(compiled.REQUIRED_TRANSLATIONS[language]),2081)
   self.assertTrue(set(compiled.REQUIRED_TRANSLATIONS[language]) <= set(expected))
   for key,value in compiled.REQUIRED_TRANSLATIONS[language].items():
    self.assertEqual(expected[key],value,(language,key))
   plurals={key:row['localizations'][language]['variations']['plural']
            for key,row in catalog.items() if 'plural' in row['localizations'][language].get('variations',{})}
   self.assertTrue(set(compiled.PLURAL_KEYS) <= set(plurals))
   for key,forms in plurals.items():
    self.assertIn('other',forms,(language,key))
    for form in forms.values():
     compiled.validate_int64_format(form['stringUnit']['value'],expect_count=True)
   self.assertEqual(set(expected) | set(plurals) | set(compiled.COMPOUND_PLURAL_KEYS),set(catalog))
   compounds={key:row['localizations'][language] for key,row in catalog.items() if row['localizations'][language].get('substitutions')}
   self.assertEqual(set(compounds),set(compiled.COMPOUND_PLURAL_KEYS))
   for key,row in compounds.items():
    expected_row={'NSStringLocalizedFormatKey':row['stringUnit']['value']}
    self.assertEqual(set(row['substitutions']),{'arg1','arg2'})
    for name,substitution in row['substitutions'].items():
     number=substitution['argNum'];self.assertEqual(number,int(name[-1]));self.assertEqual(substitution['formatSpecifier'],'lld')
     expected_row['NSStringLocalizedFormatKey']=expected_row['NSStringLocalizedFormatKey'].replace('%#@'+name+'@',f'%{number}$#@{name}@')
     expected_row[name]={'NSStringFormatSpecTypeKey':'NSStringPluralRuleType','NSStringFormatValueTypeKey':'lld',**{category:unit['stringUnit']['value'].replace('%arg',f'%{number}$lld') for category,unit in substitution['variations']['plural'].items()}}
    self.assertEqual(compiled.COMPOUND_PLURALS[language][key],expected_row)
 def test_host_store_capture_does_not_fall_back_after_nil_host_selector(self):
  helper=(HOST/'LiveContainerSwiftUI/Utilities/V3Localization.swift').read_text()
  self.assertIn('retainedHostObject("lcUserDefaults")',helper)
  self.assertIn('retainedHostObject("lcMainBundle")',helper)
  self.assertIn('preconditionFailure("Captured host localization context is unavailable")',helper)
  self.assertIn('V3Localization.hostDefaults.set(value.rawValue, forKey: storageKey)',helper)
  for rel in ['LiveContainerSwiftUI/Utilities/V3LanguageSettings.swift','LiveContainerSwiftUI/Views/V3UnifiedShell.swift']:
   self.assertIn('@ObservedObject private var languageState = V3HostLanguageState.shared',(HOST/rel).read_text())
  picker=(HOST/'LiveContainerSwiftUI/Utilities/V3LanguageSettings.swift').read_text()
  state=picker.split('// V3_LIVE_HOST_LANGUAGE_BEGIN',1)[1].split('// V3_LIVE_HOST_LANGUAGE_END',1)[0]
  self.assertIn('V3HostLanguageState(defaults: V3Localization.hostDefaults)',state)
  self.assertNotIn('UserDefaults.standard',state)
  self.assertNotIn('AppleLanguages',state)
  self.assertIn('defaults.set(language.rawValue, forKey: V3AppLanguage.storageKey)',state)
  self.assertIn('publish(language)',state)
  window=(HOST/'MultitaskSupport/MultitaskAppWindow.swift').read_text()
  self.assertIn('@ObservedObject private var hostLanguageState = V3HostLanguageState.shared',window)
  self.assertIn('let hostLanguage = hostLanguageState.selected',window)
  self.assertIn('Locale(identifier: hostLanguage.rawValue)',window)
  self.assertIn('hostLanguage.isRightToLeft ? .rightToLeft : .leftToRight',window)
 def test_alarm_delta_only_binds_new_presentation_resources(self):
  source=(HOST/'LiveContainerSwiftUI/App/LiveContainerAutoRefreshAlarm.swift').read_text()
  new='''        let presentationLocale = Locale(identifier: V3AppLanguage.selected.rawValue)
        let presentationBundle = LocalizedStringResource.BundleDescription.atURL(V3Localization.hostBundle.bundleURL)
        let alert = AlarmPresentation.Alert(
            title: LocalizedStringResource("Automatic refresh needs checking", locale: presentationLocale, bundle: presentationBundle),
            secondaryButton: AlarmButton(text: LocalizedStringResource("Refresh Now", locale: presentationLocale, bundle: presentationBundle), textColor: .white, systemImageName: "arrow.clockwise"),'''
  old='''        let alert = AlarmPresentation.Alert(
            title: "Automatic refresh needs checking",
            secondaryButton: AlarmButton(text: "Refresh Now", textColor: .white, systemImageName: "arrow.clockwise"),'''
  # Two more changes. Another LiveContainer takes back the alarm an earlier version planned for it.
  withdraw='''
    /// V3_SECONDARY_REFRESH_OWNERSHIP_V1: a second LiveContainer withdraws only
    /// the alarm an earlier version scheduled for it. The shared alarm state
    /// describes the primary's alarm, so nothing is written here. No alarm to
    /// cancel is the normal case and is not an error.
    static func withdrawInSecondaryContainer() {
        try? AlarmManager.shared.cancel(id: alarmID)
    }
'''
  without_alarms='    static func withdrawInSecondaryContainer() {}\n'
  # The alarm rings when a refresh is missing for a whole day, so it is compared with that time.
  warning=('LiveContainerAutoRefreshScheduler.warningDate() == deadline else {',
           '(defaults.object(forKey: LiveContainerAutoRefreshScheduler.deadlineKey) as? Date) == deadline else {')
  for part in (new,withdraw,without_alarms,warning[0]): self.assertEqual(source.count(part),1)
  before=source.replace(new,old).replace(withdraw,'').replace(without_alarms,'').replace(*warning)
  self.assertEqual(hashlib.sha256(before.encode()).hexdigest(),'e67daa3dfcf257cb0256bf4f3dd6f69407c9d72368ba699e672b158eda75f004')
 @unittest.skipUnless(shutil.which('swiftc'),'Swift compiler unavailable; native error switching not validated')
 def test_native_error_locale_switch_persistence_and_async_snapshots(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);bundle=root/'Fixture.bundle';bundle.mkdir()
   (bundle/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'org.fixture.p2-errors','CFBundleDevelopmentRegion':'en'}))
   catalog=json.loads((HOST/'Resources/Localizable.xcstrings').read_text())['strings']
   helper=(HOST/'LiveContainerSwiftUI/Utilities/V3Localization.swift').read_text()
   language_cases=helper.split('enum V3AppLanguage:',1)[1].split('static let storageKey',1)[0]
   languages=re.findall(r'=\s*"([^"]+)"',language_cases)
   self.assertTrue(languages)
   self.assertEqual(len(languages),len(set(languages)))
   for language in languages:
    folder=bundle/(language+'.lproj');folder.mkdir()
    values={key:entry['localizations'][language]['stringUnit']['value'] for key,entry in catalog.items() if 'stringUnit' in entry['localizations'][language]}
    (folder/'Localizable.strings').write_bytes(plistlib.dumps(values))
   harness=r'''
let bundle = Bundle(path: CommandLine.arguments[1])!
let oldSelection = UserDefaults.standard.object(forKey: V3AppLanguage.storageKey)
defer { if let oldSelection { UserDefaults.standard.set(oldSelection, forKey: V3AppLanguage.storageKey) } else { UserDefaults.standard.removeObject(forKey: V3AppLanguage.storageKey) } }
let opaqueName = "Untranslated User App %@ • שלום"
let deferred = V3DisplayMessage.localized("Install %@", opaqueName)
let snapshot = deferred.original
let providerText = "Unexpected provider prose, password=never-display-this"
let unknown = V3DisplayMessage.raw(providerText).appendingDiagnostic("SS-TEST-42")
let unknownOriginal = unknown.original
let unsafeProviderFormat = "Unknown provider prose 100% %@ %n"
let zeroArgument = V3DisplayMessage.localized(unsafeProviderFormat)
precondition(zeroArgument.original == unsafeProviderFormat)
let collidingName = V3DisplayMessage.localized("Install %@", "Cancel")
for language in V3AppLanguage.allCases + [.english] {
    FileHandle.standardError.write(Data(("locale-check: " + language.rawValue + "\n").utf8))
    V3AppLanguage.persist(language)
    precondition(V3AppLanguage.selected == language)
    precondition(UserDefaults.standard.string(forKey: V3AppLanguage.storageKey) == language.rawValue)
    let fallback = V3Localization.string("Some details are unavailable in the selected language.", language: language, bundle: bundle)
    precondition(V3Localization.prose(providerText, language: language, bundle: bundle) == fallback)
    precondition(zeroArgument.rendered(language: language, bundle: bundle) == fallback)
    precondition(collidingName.rendered(language: language, bundle: bundle).contains("Cancel"))
    let unknownRecovery = V3Localization.prose(providerText + "\n\nDownload the last version compatible with this device instead?", language: language, bundle: bundle)
    precondition(unknownRecovery.contains(fallback))
    precondition(unknownRecovery.contains(V3Localization.string("Download the last version compatible with this device instead?", language: language, bundle: bundle)))
    precondition(!unknownRecovery.contains(providerText))
    let display = unknown.rendered(language: language, bundle: bundle)
    precondition(display.contains("SS-TEST-42") && !display.contains(providerText))
    precondition(unknown.original == unknownOriginal && deferred.original == snapshot)
    let localized = deferred.rendered(language: language, bundle: bundle)
    precondition(localized.contains(opaqueName))
    let format = V3Localization.string("Install %@", language: language, bundle: bundle)
    let explicitLocaleExpected = String(format: format, locale: Locale(identifier: language.rawValue), arguments: [opaqueName])
    let implicitLocaleExpected = String(format: format, opaqueName)
    let diagnostics: [String: Any] = ["language": language.rawValue,
        "actualCodePoints": localized.unicodeScalars.map { Int($0.value) },
        "explicitLocaleCodePoints": explicitLocaleExpected.unicodeScalars.map { Int($0.value) },
        "implicitLocaleCodePoints": implicitLocaleExpected.unicodeScalars.map { Int($0.value) }]
    FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: diagnostics, options: [.sortedKeys]))
    FileHandle.standardOutput.write(Data("\n".utf8))
    precondition(localized == explicitLocaleExpected)
    let recovered = V3DisplayMessage.preserving(deferred)
    precondition(recovered.original == snapshot && recovered.rendered(language: language, bundle: bundle) == localized)
    let asynchronous = V3DisplayMessage.raw(providerText)
    precondition(asynchronous.rendered(language: language, bundle: bundle) == fallback)
    let repeated = "Copied" + String(repeating: "\nError ID: SS-TEST-42", count: 1000)
    let bounded = V3Localization.prose(repeated, language: language, bundle: bundle)
    precondition(bounded.count < 2000)
    let nested = "Failed to contact SideJITServer: " + providerText
    precondition(V3Localization.prose(nested, language: language, bundle: bundle) == fallback)
    let message = "Copied\nError ID: SS-TEST-42 Cancel"
    let withRecovery = V3Localization.prose(message, language: language, bundle: bundle)
    precondition(withRecovery.contains(V3Localization.string("Cancel", language: language, bundle: bundle)))
    precondition(!withRecovery.contains("\u{2066}SS-TEST-42 Cancel\u{2069}"))
    precondition(message == "Copied\nError ID: SS-TEST-42 Cancel")
}
print("native-error-presentation-passed")
'''
   source=root/'main.swift';source.write_text(helper+'\n'+harness)
   compiled=subprocess.run(['swiftc',str(source),'-o',str(root/'test')],capture_output=True,text=True,timeout=120)
   self.assertEqual(compiled.returncode,0,compiled.stdout+'\n'+compiled.stderr)
   result=subprocess.run([str(root/'test'),str(bundle)],capture_output=True,text=True,timeout=30)
   self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
   self.assertIn('native-error-presentation-passed',result.stdout)
if __name__=='__main__':unittest.main()
