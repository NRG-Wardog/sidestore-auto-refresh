"""Exact direct-host dispatch successor; historical VPN fixture cases stay intact."""
import sys as _native_sys
from pathlib import Path as _NativePath
_native_root = next((p for p in _NativePath(__file__).resolve().parents if (p / 'ci/native_paths.py').is_file()), None)
if _native_root is not None:
    _native_sys.path.insert(0, str(_native_root))
import copy
import hashlib
PATH = 'LiveContainer/.ci/vpn-refresh-recovery/generate_fixture.py'
BEFORE = 'be7b3efc7e790764ddf8e1cd051088879847cf6086de72ba5491a954927f4433'
PREVIOUS = 'bde3b70f7d5dc25ce67fa9ec98b30e6deebc07d71975128b9161902b688e926a'
AFTER = '455aaa2de48c9c2c862d992b8df000dbd8e834159a2c5a4ae4202cd3ae710b87'
OLD = "    client_bytes = (root / CLIENT).read_bytes()\n    assert hashlib.sha1(b'blob ' + str(len(client_bytes)).encode() + b'\\0' + client_bytes).hexdigest() == 'ed031c9f09879ab81f5feeacb141c72ceb076a38'\n    native_dispatch = helper.block(client_bytes.decode(), '- (void)refreshAllAppsWithIdentifier:')\n    assert '[self performRefreshForRealWithIdentifier:identifier mangledTypeName:mangledTypeName server:handler.server];' in native_dispatch\n    assert 'if (refreshRunID.length) [defaults setObject:refreshRunID' in native_dispatch\n"
NEW = "    client_bytes = (root / CLIENT).read_bytes().replace(b'\\r\\n', b'\\n')\n    client_blob = hashlib.sha1(b'blob ' + str(len(client_bytes)).encode() + b'\\0' + client_bytes).hexdigest()\n    if client_blob == 'ed031c9f09879ab81f5feeacb141c72ceb076a38':\n        native_dispatch = helper.block(client_bytes.decode(), '- (void)refreshAllAppsWithIdentifier:')\n        assert '[self performRefreshForRealWithIdentifier:identifier mangledTypeName:mangledTypeName server:handler.server];' in native_dispatch\n        assert 'if (refreshRunID.length) [defaults setObject:refreshRunID' in native_dispatch\n    else:\n        # Exact reviewed direct-host successor, not an arbitrary selector bypass.\n        assert client_blob == '5bf22356b3413d4377b26ed96ae8b63522855bd9'\n        native_dispatch = helper.block(client_bytes.decode(), '- (void)refreshAllAppsWithIdentifier:(NSString*)identifier mangledTypeName:(NSString *)mangledTypeName refreshRunID:(NSString* _Nonnull)refreshRunID admissionID:')\n        assert '[service refreshForHost:runID admissionID:dispatchAdmissionID progress:' in native_dispatch\n        assert 'NSString *runID = [refreshRunID copy];' in native_dispatch\n        assert 'NSString *dispatchAdmissionID = [admissionID copy];' in native_dispatch\n        assert '[server finishHostRefresh:error runID:runID admissionID:dispatchAdmissionID verification:verification];' in native_dispatch\n        assert 'performRefreshForRealWithIdentifier:' not in native_dispatch\n        assert '[defaults setObject:' not in native_dispatch\n"

OWNED_PREFLIGHT_INVERSE = (("    assert 'let preflight = try await LiveContainerNetworkPreflight.check(' in host\n    assert 'hasBackgroundTask: task != nil, activationAlreadyAttempted: preflight.activationAttempted,' in host\n", "    assert 'let activationAttempted = try await LiveContainerNetworkPreflight.check(' in host\n    assert 'hasBackgroundTask: task != nil, activationAlreadyAttempted: activationAttempted,' in host\n"), ('    assert \'scheduledBackground: source == "bgprocessing" && task is BGProcessingTask\' in host\n    assert \'recordNetworkPreflight(preflight.ledgerStatus\' in host\n    assert \'return .deferredToOwnedProbe\' in preflight\n    assert \'return .tunnelInterfaceObserved(activationAttempted: activationAttempted)\' in preflight\n    assert \'activationAttempted = true\' in preflight\n', "    assert 'return activationAttempted' in preflight and 'activationAttempted = true' in preflight\n"))

REPLACEMENTS = (
    ("def sha(path): return hashlib.sha256(path.read_bytes().replace(b'\\r\\n', b'\\n')).hexdigest()\n",
     "def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()\n"),
    ("               'enum LiveContainerVPNOnDemandReadinessPolicy {',\n", ''),
    ("    policy, on_demand_policy, waiter, marker = [helper.block(host, x) for x in anchors]\n",
     "    policy, waiter, marker = [helper.block(host, x) for x in anchors]\n"),
    (NEW, OLD),
    ("    swift += platform + '\\n' + original + '\\n' + cold_constant + policy + '\\n'\n"
     "    swift += on_demand_policy + '\\n@MainActor\\n' + waiter\n",
     "    swift += platform + '\\n' + original + '\\n' + cold_constant + policy + '\\n@MainActor\\n' + waiter\n"),
)

def require(ok, why):
    if not ok: raise ValueError(why)

def validate_source(sources):
    data = (sources / PATH).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest == BEFORE: return False
    require(digest in (PREVIOUS, AFTER), 'Unreviewed direct refresh VPN generator')
    text = data.decode()
    if digest == AFTER:
        for current, previous in OWNED_PREFLIGHT_INVERSE:
            require(text.count(current) == 1, 'Owned preflight fixture hunk missing or duplicated')
            text = text.replace(current, previous, 1)
        require(hashlib.sha256(text.encode()).hexdigest() == PREVIOUS,
                'Owned preflight inverse changed predecessor')
    for current, previous in REPLACEMENTS:
        require(text.count(current) == 1, 'Direct refresh source hunk missing or duplicated')
        text = text.replace(current, previous, 1)
    prior = text.encode()
    require(hashlib.sha256(prior).hexdigest() == BEFORE,
            'Direct refresh inverse changes historical VPN assertions or cases')
    return True

def normalize(contract):
    # Only this exact reviewed generator may carry the historical proof. Actual
    # inputs keep their successor hash in exported source/evidence manifests.
    inputs = contract.get('input_sha256', {})
    if inputs.get(PATH) not in (AFTER, PREVIOUS): return contract
    result = copy.deepcopy(contract)
    result['input_sha256'][PATH] = BEFORE
    return result
