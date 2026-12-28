"""The native build demands exact lists of cases and texts, late in a run of an hour.

Each list is compared with the component here, on every computer and without a compiler, so a
case or a text that was added on one side only shows at once.
"""
import ast
import re
import unittest

from ci.diagnostics.verify_setup_state_recovery import SSA_VPN_SETUP_KEYS
from ci.qualification.native.refresh_truth_receipt import LC_TRUTH_CASES, SUITES
from tests.owner_source import owner_source


class NativeBuildListTests(unittest.TestCase):
    def test_every_case_of_the_refresh_truth_suite_is_listed(self):
        script, count = SUITES['LiveContainer']
        suite = owner_source(script)
        self.assertEqual(len(re.findall(r'^    def test_', suite, re.M)), count)
        # The suite's own rule for the names it prints, then the names of its retry cases.
        cases = owner_source('.ci/refresh-truth/runtime_cases.swift')
        runtime = list(dict.fromkeys(re.findall(r',\s*"([a-z][a-z0-9_]+)"\)\s*$', cases, re.M)))
        retry = suite[suite.index('\nfunc checkAdmission('):suite.index('RETRY_ADMISSION_RUNTIME_PASS')]
        admission = re.findall(r'\("([a-z][a-z0-9_]+)",', retry)
        self.assertGreater(min(len(runtime), len(admission)), 20)
        self.assertEqual([name for name in LC_TRUTH_CASES if not name.endswith('_control')], runtime + admission)

    def test_every_vpn_text_of_the_setup_assistant_is_listed(self):
        contract = owner_source('.ci/comprehensive-diagnostics/test_setup_localization_contract.py').replace('\r\n', '\n')
        reviewed = re.search(r'^LOCAL_VPN_SETUP_KEYS = (\{.*?^\})$', contract, re.M | re.S)
        self.assertEqual(sorted(SSA_VPN_SETUP_KEYS), sorted(ast.literal_eval(reviewed.group(1))))


if __name__ == '__main__':
    unittest.main()
