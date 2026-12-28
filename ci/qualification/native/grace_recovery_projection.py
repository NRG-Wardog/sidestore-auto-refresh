"""Exact additive grace-to-host activation cases; historical89 stay ordered."""
import sys as _native_sys
from pathlib import Path as _NativePath
_native_root = next((p for p in _NativePath(__file__).resolve().parents if (p / 'ci/native_paths.py').is_file()), None)
if _native_root is not None:
    _native_sys.path.insert(0, str(_native_root))
import copy, hashlib, json
from pathlib import Path
KEY = 'reviewed_grace_recovery_cases'
FILES = {'LiveContainer/.ci/vpn-refresh-recovery/generate_fixture.py': 'be7b3efc7e790764ddf8e1cd051088879847cf6086de72ba5491a954927f4433', 'LiveContainer/.ci/vpn-refresh-recovery/cases.swift': '6425415121c90b606e57ffd914251e283acffa5c6ff72cf435c28a2a8b7e2c8d', 'SideStore/tests/vpn_transport_recovery/generate_fixture.py': 'da2d81a0313beec7cce0cabafbb8b03f94f00da3de200599c3b16eecebf3cec1'}
COLD_FIXTURE = 'SideStore/tests/vpn_transport_recovery/generate_fixture.py'
COLD_FIXTURE_SHA = '419b468ed675484af79bb54aaf0a0b31efacae732c40b3f18e045a9ded8ffe1c'


def reviewed_files(contract):
    if contract['input_sha256'].get(COLD_FIXTURE) == COLD_FIXTURE_SHA:
        return {**FILES, COLD_FIXTURE: COLD_FIXTURE_SHA}
    return FILES


ADDED = ['grace_wifi_negative_never_authorizes_vpn_activation', 'grace_eleven_pending_preserves_two_target_wire', 'grace_first_tap_opens_once_then_rechecks', 'grace_no_mutation_before_ready_then_one_admission', 'grace_still_off_never_reopens_or_mutates', 'grace_mixed_manifest_does_not_activate', 'grace_partial_success_does_not_activate', 'grace_uncertain_mutation_does_not_activate', 'required_wifi_nonwifi_default_reaches_typed_vpn_failure', 'required_wifi_nonwifi_default_opens_once_then_rechecks', 'required_wifi_nonwifi_default_mutation_admitted_once', 'required_wifi_unknown_never_opens_or_mutates', 'required_wifi_unsatisfied_never_opens_or_mutates', 'required_wifi_wrong_interface_never_opens_or_mutates', 'remote_preserves_default_wifi_acceptance', 'remote_preserves_default_nonwifi_rejection', 'background_cold_vpn_defers_to_owned_probe', 'background_tunnel_does_not_defer', 'foreground_cold_vpn_does_not_defer', 'foreground_activation_does_not_defer', 'cold_background_reaches_owned_probe_without_mutating']
def require(ok, why):
    if not ok: raise ValueError(why)
def historical():
    value = json.loads((Path(__file__).parent / 'setup-state-recovery-contract.json').read_text())['case_names']['vpn-refresh-recovery']
    require(len(value) == 89 and hashlib.sha256(json.dumps(value, separators=(',', ':')).encode()).hexdigest() == '1c7acb45302f5ce41b9d77a9e887a7e14d1a04f01b34d09c745f90ad750e83f7', 'Historical VPN case closure changed')
    return value
def expected_names():
    names = historical() + ADDED
    require(hashlib.sha256(json.dumps(names[:97], separators=(',', ':')).encode()).hexdigest() == 'cd2264979fc998974133bff3730081f97a97ac2c30c1923eff1ced4252a6bee1', 'Previous 97 VPN cases changed or reordered')
    return names
def binding(contract):
    from ci.qualification.native.direct_refresh_projection import normalize as normalize_direct
    contract=normalize_direct(contract)
    value = contract.get(KEY)
    if value is None: return False
    files = reviewed_files(contract)
    require(value == {'source_sha256': files, 'additional_cases': ADDED}, 'Unknown grace recovery extension')
    require(all(contract['input_sha256'].get(p) == h for p,h in files.items()), 'Unbound grace recovery fixture')
    require(contract['case_names']['vpn-refresh-recovery'] == expected_names(), 'Grace recovery exact case closure differs')
    return True
def count(contract):
    return 110 if binding(contract) else 89
def add(contract):
    result = copy.deepcopy(contract)
    require(KEY not in result and result['case_names']['vpn-refresh-recovery'] == historical(), 'Original VPN cases must be retained')
    result[KEY] = {'source_sha256': dict(reviewed_files(result)), 'additional_cases': list(ADDED)}
    result['case_names']['vpn-refresh-recovery'] = expected_names()
    binding(result)
    return result
