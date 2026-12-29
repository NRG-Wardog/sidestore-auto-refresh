"""Current user-guide links and release identity, without network access."""
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
# Update with a published release, never from an unqualified candidate.
EXPECTED_RELEASE = "v6.0.2"
GUIDES = [ROOT / name for name in
          ('README.md', 'README.he.md', 'README.ru.md', 'README.zh-CN.md', 'README.zh-TW.md')]

QUESTIONS = [ROOT / path.name.replace('README', 'FAQ') for path in GUIDES]


class DocumentationTests(unittest.TestCase):
    def test_current_guides_select_one_matching_release_asset(self):
        english = GUIDES[0].read_text()
        releases = re.findall(r'releases/download/(v\d+\.\d+\.\d+)/LiveContainer-SideStore-(v\d+\.\d+\.\d+)\.ipa', english)
        self.assertTrue(releases, 'English guide must link the installable release asset')
        version = EXPECTED_RELEASE
        for path in GUIDES:
            text = path.read_text()
            assets = re.findall(r'releases/download/(v\d+\.\d+\.\d+)/LiveContainer-SideStore-(v\d+\.\d+\.\d+)\.ipa', text)
            self.assertTrue(assets, path.name)
            self.assertEqual(set(assets), {(version, version)}, path.name)
            self.assertIn('releases/tag/' + version, text, path.name)

    def test_docs_contains_only_general_architecture(self):
        self.assertEqual({p.relative_to(ROOT / "docs").as_posix() for p in (ROOT / "docs").rglob("*") if p.is_file()}, {"README.md"})

    def test_current_documentation_links_exist(self):
        paths = GUIDES + QUESTIONS + [ROOT / 'CONTRIBUTING.md', ROOT / 'ci/README.md', ROOT / 'docs/README.md']
        for path in paths:
            for target in re.findall(r'\]\(([^\s)]+)(?:\s+"[^"]*")?\)', path.read_text()):
                url = urlsplit(target.strip('<>'))
                if url.scheme or url.netloc or not url.path:
                    continue
                resolved = (path.parent / unquote(url.path)).resolve()
                self.assertTrue(resolved.is_relative_to(ROOT), (path.name, target))
                self.assertTrue(resolved.exists(), (path.name, target))

    def test_questions_match_in_every_language(self):
        def shape(path):
            text = path.read_text(encoding='utf-8')
            return re.findall(r'(?m)^(?:##+ |\d+\. |- |<a id="[^"]+")', text)
        for guide, page in zip(GUIDES, QUESTIONS):
            self.assertEqual(shape(page), shape(QUESTIONS[0]), page.name)
            self.assertIn(f']({page.name})', guide.read_text(encoding='utf-8'))
            for name, anchor in re.findall(r'\]\(([\w.-]*)#([\w-]+)\)', page.read_text(encoding='utf-8')):
                target = ROOT / name if name else page
                self.assertIn(f'<a id="{anchor}">', target.read_text(encoding='utf-8'), (page.name, name, anchor))
        for form in ('bug_report.yml', 'feature_request.yml'):
            text = (ROOT / '.github/ISSUE_TEMPLATE' / form).read_text(encoding='utf-8')
            linked = re.findall(r'blob/main/(FAQ[\w.-]*\.md)\)', text)
            self.assertEqual(sorted(linked), sorted(page.name for page in QUESTIONS), form)

    def test_update_and_network_safety_remain_visible(self):
        text = GUIDES[0].read_text()
        for required in ('LiveProcess', 'same subnet', '/32', 'Save & Apply', 'Allow Intermediate Addresses'):
            self.assertIn(required, text)
        self.assertRegex(text.lower(), r'do not delete|don.t delete')
        self.assertIn('signing identity', text.lower())
        self.assertIn('identifiers', text.lower())


if __name__ == '__main__':
    unittest.main()
