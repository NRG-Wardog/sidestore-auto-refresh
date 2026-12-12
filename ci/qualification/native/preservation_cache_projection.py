"""Exact preserved-cache successor over the immutable legacy proof chain."""
import sys as _native_sys
from pathlib import Path as _NativePath
_native_root = next((p for p in _NativePath(__file__).resolve().parents if (p / 'ci/native_paths.py').is_file()), None)
if _native_root is not None:
    _native_sys.path.insert(0, str(_native_root))
from ci.qualification.native import legacy_replacement_cache_projection as prior
from ci.qualification.native.legacy_replacement_cache_projection import binding
PATH='SideStore/tests/cache_compatibility/reviewed-preservation-registry-host-delta.json'
SHA='0511095d5e7c02f313206e7e553b426b53638f3dc3421d79273a2b0dd7882e7a'
INSTALL='SideStore/SideStore/Core/Operations/PipelineOperations/InstallAppOperation.swift'
INSTALL_SHA='0ff400f5fec250c35d9a2fc0b8aec95d7c9177ac76f173669abe1228fe505448'
RUNNER='SideStore/SideStore/Core/Operations/PipelineRunner.swift'
RUNNER_SHA='af4766d57bfec9c72ff16d93127bfd1ac2a42a7efc2b67acfc648e17ff2d7348'
KEY='reviewed_preservation_registry_cache_host_change'
def require(ok,why):
 if not ok:raise ValueError(why)
def descriptor():
 return {'delta_path':PATH,'delta_sha256':SHA,'install_path':INSTALL,'install_sha256':INSTALL_SHA,'runner_path':RUNNER,'runner_sha256':RUNNER_SHA}
def preservation_binding(contract):
 if KEY not in contract:return False
 require(contract[KEY]==descriptor(),'Unknown preservation cache successor')
 require(all(contract['input_sha256'].get(p)==h for p,h in [(PATH,SHA),(INSTALL,INSTALL_SHA),(RUNNER,RUNNER_SHA)]),'Unbound preservation cache inputs')
 require(prior.legacy_binding(contract),'Missing legacy cache proof layer')
 return True
def inputs(contract,original):
 result=prior.inputs(contract,original)
 if preservation_binding(contract):
  require(PATH not in result['fixture'] and INSTALL not in result['production'],'Duplicate preservation cache input')
  result['fixture'].append(PATH);result['production'].append(INSTALL)
 return result
def add(contract):
 result=prior.add(contract)
 if PATH in result['input_sha256']:
  require(KEY not in result,'Preservation cache already projected')
  result[KEY]=descriptor();preservation_binding(result)
  section=result['additive_suite_inputs']['cache-compatibility']
  require(PATH not in section['fixture'] and INSTALL not in section['production'],'Duplicate preservation cache input')
  section['fixture'].append(PATH);section['production'].append(INSTALL)
 return result
def verify_proof(value,contract):
 result=prior.verify_proof(value,contract)
 if preservation_binding(contract):
  require(value.get('reviewed_preservation_registry_delta_sha256')==SHA,'Preservation cache proof differs')
 else:require('reviewed_preservation_registry_delta_sha256' not in value,'Unexpected preservation cache proof')
 return result
