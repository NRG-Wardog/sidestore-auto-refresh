"""Issue forms that GitHub accepts, and the workflow that sets the type of what they create."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[3]
FORMS = ROOT/'.github/ISSUE_TEMPLATE'
WORKFLOW = ROOT/'.github/workflows/issue-type.yml'
# A question that only this form asks, and the type of the issues written with it.
EXPECTED = {'bug_report.yml': ('Reproduction steps', 'Bug'),
            'feature_request.yml': ('Proposed change', 'Feature'),
            'device_verification.yml': ('Native scheduled refresh result', 'Task')}


class IssueFormTests(unittest.TestCase):
    def setUp(self):
        self.forms = {path.name: path.read_text(encoding='utf-8')
                      for path in FORMS.iterdir() if path.name != 'config.yml'}
        self.workflow = WORKFLOW.read_text(encoding='utf-8')

    def test_forms_have_nothing_that_github_refuses(self):
        self.assertEqual(set(self.forms), set(EXPECTED))
        for name, text in self.forms.items():
            with self.subTest(form=name):
                # GitHub refuses the whole form for this key outside an organization.
                self.assertNotRegex(text, r'(?m)^type:')
                # YAML reads these words as true or false, and GitHub refuses the whole form.
                self.assertNotRegex(text, r'(?im)^\s*- (yes|no|on|off|true|false|null|~)\s*$')

    def test_neither_title_nor_label_repeats_the_type(self):
        for name, text in self.forms.items():
            with self.subTest(form=name):
                self.assertNotRegex(text, r'(?m)^title:')
                labels = re.findall(r'(?m)^labels: \[(.*)\]$', text)
                self.assertEqual(len(labels), len(re.findall(r'(?m)^labels:', text)))
                for label in re.findall(r'"([^"]*)"', ' '.join(labels)):
                    self.assertRegex(label, r'^area: ')

    def test_workflow_knows_each_form_by_a_question_of_its_own(self):
        known = re.findall(r"^ +\*'### ([^']+)'\*\) type=([A-Z][a-z]+) ;;$", self.workflow, re.M)
        self.assertEqual(sorted(known), sorted(EXPECTED.values()))
        for name, (question, _) in EXPECTED.items():
            asked_in = [form for form, text in self.forms.items()
                        if re.search(rf'(?m)^      label: {re.escape(question)}$', text)]
            self.assertEqual(asked_in, [name], question)

    def test_text_of_an_issue_is_never_run(self):
        self.assertEqual(re.findall(r'\$\{\{(.*?)\}\}', self.workflow),
                         [' github.token ', ' github.event.issue.number || inputs.number '])
        self.assertIn('[[ "$NUMBER" =~ ^[0-9]+$ ]] ||', self.workflow)
        self.assertIn('\npermissions: {}\n', self.workflow)
        self.assertEqual(re.findall(r'(?m)^ +([a-z-]+): write$', self.workflow), ['issues'])
        self.assertNotIn('uses:', self.workflow)


if __name__ == '__main__':
    unittest.main()
