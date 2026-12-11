"""Exact preservation selection successor; historical selection pins stay immutable."""
import sys as _native_sys
from pathlib import Path as _NativePath
_native_root = next((p for p in _NativePath(__file__).resolve().parents if (p / 'ci/native_paths.py').is_file()), None)
if _native_root is not None:
    _native_sys.path.insert(0, str(_native_root))
import copy,hashlib
from ci.qualification.native import refresh_observation_vpn_projection as prior
PATH=prior.PATH
SHA='cb4e013f9ebbf50c83cd3b27130feb53a7ec65d984d0245b56ec0132fab5cd01'
ISSUE84_SHA='4aed6fb7e4156ec053ef3504636942d89c2a2d66ea11547f6231dd8f801f9ff3'
KEY='reviewed_preservation_selection_dependency'
MAPPER='SideStore/SideStore/Core/DeviceApi/MinimuxerWrapper.swift'
MAPPER_SHA='72ca7e68613bf103004507460efc6628c9f168dd6042dbfa589d33d34c5a49ab'
def require(ok,why):
 if not ok:raise ValueError(why)
def descriptor(selected=None):
 selected=SHA if selected is None else selected
 require(selected in (SHA,ISSUE84_SHA),'Unreviewed selection digest')
 return {'path':PATH,'prior_sha256':prior.SHA,'sha256':selected,'mapper_path':MAPPER,'mapper_sha256':MAPPER_SHA}
def binding(contract):
 if KEY not in contract:return False
 selected=contract['input_sha256'].get(PATH)
 require(selected in (SHA,ISSUE84_SHA) and contract[KEY]==descriptor(selected),'Unknown preservation selection successor')
 require(contract['input_sha256'].get(MAPPER)==MAPPER_SHA,'Unbound preservation selection successor')
 require(prior.KEY in contract,'Preservation selection missing prior observation layer')
 return True
def normalized(contract):
 result=copy.deepcopy(contract)
 if binding(result):
  result.pop(KEY)
  result['input_sha256'][PATH]=prior.SHA
  prior.binding(result)
 return result
def add(contract):
 selected=contract['input_sha256'].get(PATH)
 if selected not in (SHA,ISSUE84_SHA):return prior.add(contract)
 require(KEY not in contract,'Preservation selection already projected')
 require(contract['input_sha256'].get(MAPPER)==MAPPER_SHA,'Unbound preservation mapper successor')
 old=copy.deepcopy(contract);old['input_sha256'][PATH]=prior.SHA
 result=prior.add(old)
 result['input_sha256'][PATH]=selected;result[KEY]=descriptor(selected)
 normalized(result)
 return result
def inputs(contract,original):
 return prior.inputs(normalized(contract),original)
def validate_upstream_dependencies(sources):
 # Keep the original validator unchanged for its original exact source. The
 # sole new alternative binds this exact source pair. The additional native
 # install helper leaves the extracted MinimuxerError mapper unchanged.
 from ci.qualification.native import upstream_candidate_projection as upstream
 require(upstream.SELECTION_PATH==PATH and upstream.SELECTION_SHA==prior.SHA,'Historical selection identity changed')
 actual=hashlib.sha256((sources/PATH).read_bytes()).hexdigest()
 if actual==prior.SHA:
  upstream.validate_observation_dependencies(sources)
  return None
 require(actual in (SHA,ISSUE84_SHA),'Unreviewed preservation selection fixture dependency bytes')
 require(upstream.OBSERVATION_MAPPER==MAPPER,'Historical mapper path changed')
 require(hashlib.sha256((sources/MAPPER).read_bytes()).hexdigest()==MAPPER_SHA,'Unreviewed observation mapper successor bytes')
 return descriptor(actual)
