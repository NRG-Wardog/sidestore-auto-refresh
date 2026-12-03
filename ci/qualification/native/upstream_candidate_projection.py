"""Finite reviewed current-source binding; immutable upstream contract remains intact.
No runtime assertion, original case, frozen baseline or success marker is changed.
"""
import sys as _native_sys
from pathlib import Path as _NativePath
_native_root = next((p for p in _NativePath(__file__).resolve().parents if (p / 'ci/native_paths.py').is_file()), None)
if _native_root is not None:
    _native_sys.path.insert(0, str(_native_root))
import copy,hashlib,importlib.util,json
from pathlib import Path
from ci.build.project_candidate_contracts import project
from ci.build.verify_candidate_graph import HERE,load_candidate_graph,require
from ci.qualification.native.local_wifi_fixture_projection import PATH as WIFI_PATH, SHA as WIFI_SHA, ROLE as WIFI_ROLE, TEST_PATH as WIFI_TEST_PATH, TEST_SHA as WIFI_TEST_SHA
MM='SideStore/Dependencies/minimuxer/'
ALLOWED_MM={MM+p for p in ('.ci/verify-upstream-sync.py','Sources/DeviceProvider.swift','Sources/MinimuxerApi.swift')}
ALLOWED_VPN={MM+p for p in ('Sources/MinimuxerApi.swift','Sources/MinimuxerImpl.swift','Sources/Services/NetworkObserverService.swift')}|{'SideStore/SideStore/Core/Operations/PipelineExecutor.swift','SideStore/tests/vpn_transport_recovery/generate_fixture.py'}
OBSERVATION_MAPPER='SideStore/SideStore/Core/DeviceApi/MinimuxerWrapper.swift'
OBSERVATION_MAPPER_SHA='af45d7ab0ecb68028f7c105cc1291e0de9949e74f3294f928fe48bca82e0373d'
SELECTION_PATH='SideStore/SideStore/Core/Operations/PipelineOperations/RefreshAppOperation.swift'
SELECTION_SHA='f15da0a64815bd181fa80b1f1c2988cc6e4623c1a649f1aa0c107697ec0d89fc'
SELECTION_ROLE='selection'
REVIEWED_COLD_VPN_FIXTURE = {
    'SideStore/tests/vpn_transport_recovery/policy_cases.swift':
        '3e2faae34a572938518652012a1a4aa7b0f5f70ced44087ae58c8363791c4b5f',
    'SideStore/tests/vpn_transport_recovery/test_contract.py':
        '61aa854f323f33d5052373af8560c81a6366228924b276a2aa7a13022918f378',
}

ALLOWED_VPN=ALLOWED_VPN|{OBSERVATION_MAPPER,SELECTION_PATH}
def sha(data):return hashlib.sha256(data).hexdigest()
def bind(inputs,allowed,graph,sources):
 result,changes=project({'input_sha256':inputs},graph,sources)
 require(set(changes)<=allowed,'Unreviewed upstream runtime input change')
 return result['input_sha256'],changes
def reviewed_vpn_rows(original):
 result=copy.deepcopy(original)
 for role,path,digest in ((WIFI_ROLE,WIFI_PATH,WIFI_SHA),(SELECTION_ROLE,SELECTION_PATH,SELECTION_SHA)):
  require(role not in result,'Duplicate reviewed fixture role')
  require(all(row['path']!=path for row in result.values()),'Duplicate reviewed fixture path')
  result[role]={'path':path,'sha256':digest}
 return result
def validate_observation_dependencies(sources):
 require(sha((sources/SELECTION_PATH).read_bytes())==SELECTION_SHA,'Unreviewed selection fixture dependency bytes')
 require(sha((sources/OBSERVATION_MAPPER).read_bytes())==OBSERVATION_MAPPER_SHA,'Unreviewed observation mapper bytes')
def reviewed_cold_fixture_changes(sources,vpn_inputs):
 fixture_changes={path for path in REVIEWED_COLD_VPN_FIXTURE
                  if sha((sources/path).read_bytes()) != vpn_inputs[path]}
 if fixture_changes:
  require(fixture_changes == set(REVIEWED_COLD_VPN_FIXTURE), 'Incomplete reviewed cold VPN fixture change')
  require(all(sha((sources/path).read_bytes()) == value for path, value in REVIEWED_COLD_VPN_FIXTURE.items()),
          'Unreviewed cold VPN case or control bytes')
 return fixture_changes
def current_spec(sources,graph=None):
 sources=Path(sources).resolve(strict=True);graph=load_candidate_graph() if graph is None else graph
 frozen_path=(HERE.parents[1]/'build/upstream-sync-contract.json');frozen=json.loads(frozen_path.read_text());result=copy.deepcopy(frozen)
 mm_inputs={MM+k:v for k,v in frozen['minimuxer_fake_tests']['source_inputs'].items()}
 mm,mm_changes=bind(mm_inputs,ALLOWED_MM,graph,sources)
 result['minimuxer_fake_tests']['source_inputs']={k.removeprefix(MM):v for k,v in mm.items()}
 vpn_inputs=dict(frozen['vpn_transport_regression']['source_inputs'])
 require(WIFI_PATH not in vpn_inputs,'Duplicate Wi-Fi dependency in frozen baseline')
 require(sha((sources/WIFI_PATH).read_bytes())==WIFI_SHA,'Unreviewed Wi-Fi fixture dependency bytes')
 require(sha((sources/WIFI_TEST_PATH).read_bytes()) in (WIFI_TEST_SHA, REVIEWED_COLD_VPN_FIXTURE[WIFI_TEST_PATH]),
         'Unreviewed additive Wi-Fi extraction control bytes')
 require(SELECTION_PATH not in vpn_inputs,'Duplicate selection dependency in frozen baseline')
 from ci.qualification.native.preservation_selection_projection import validate_upstream_dependencies
 selection_successor=validate_upstream_dependencies(sources)
 vpn_inputs[WIFI_PATH]=None
 vpn_inputs[SELECTION_PATH]=None
 fixture_changes=reviewed_cold_fixture_changes(sources,vpn_inputs)
 vpn,vpn_changes=bind(vpn_inputs,ALLOWED_VPN|{WIFI_PATH,WIFI_TEST_PATH}|fixture_changes,graph,sources)
 target=result['vpn_transport_regression'];target['source_inputs']=vpn
 generator=sources/'SideStore/tests/vpn_transport_recovery/generate_fixture.py'
 module_spec=importlib.util.spec_from_file_location('_reviewed_vpn_projection_generator',generator)
 module=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(module)
 generated,paths=module.generate_source(sources)
 # Only the exact reviewed cold-probe fixture and control successor is admitted.
 generated+=(generator.parent/'policy_cases.swift').read_text()
 rows={k:{'path':p.relative_to(sources).as_posix(),'sha256':sha(p.read_bytes())} for k,p in paths.items()}
 original=reviewed_vpn_rows(frozen['vpn_transport_regression']['input_rows'])
 require(set(rows)==set(original),'VPN fixture input role closure changed')
 for name,row in rows.items():
  require(row['path']==original[name]['path'],'VPN fixture role path changed')
  require(row['sha256']==vpn[row['path']],'VPN fixture input unbound')
 target['input_rows']=rows;target['generated_sha256']=sha(generated.encode())
 if not vpn_changes:require(target['generated_sha256']==frozen['vpn_transport_regression']['generated_sha256'],'Unchanged VPN source generated different bytes')
 # Changed sections have exactly the same shape and executable expectations.
 require({k:v for k,v in result['minimuxer_fake_tests'].items() if k!='source_inputs'}=={k:v for k,v in frozen['minimuxer_fake_tests'].items() if k!='source_inputs'},'MM runtime semantics changed')
 require({k:v for k,v in target.items() if k not in ('source_inputs','input_rows','generated_sha256')}=={k:v for k,v in frozen['vpn_transport_regression'].items() if k not in ('source_inputs','input_rows','generated_sha256')},'VPN runtime semantics changed')
 report={'schema':'reviewed-current-upstream-runtime-projection-v1','frozen_contract_sha256':sha(frozen_path.read_bytes()),'source_graph':graph['owners'],'minimuxer_rebound_inputs':mm_changes,'vpn_rebound_inputs':vpn_changes,'vpn_generated_before_sha256':frozen['vpn_transport_regression']['generated_sha256'],'vpn_generated_after_sha256':target['generated_sha256'],'original_cases_and_markers_unchanged':True,'runtime_executed':False,'projection_helper_sha256':sha(Path(__file__).read_bytes())}
 if selection_successor is not None:report['preservation_selection_successor']=selection_successor
 from ci.qualification.native.database_recovery_upstream_projection import bind as bind_tests, specification as test_specification
 test_successor=bind_tests(sources,test_specification(sources)['case_names'],frozen['sidestore_test_count'])
 if test_successor is not None:
  result['sidestore_test_count']=test_successor['count']
  report['preservation_upstream_tests_successor']=test_successor
  if test_successor['schema']=='reviewed-database-recovery-upstream-tests-v1':
   report['original_cases_and_markers_unchanged']=False
   report['original_runtime_cases_and_markers_unchanged']=True
   report['reviewed_source_case_map']=dict(test_successor['case_map'])
 return result,report

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--sources',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
 current,report=current_spec(args.sources);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
 print('CURRENT_UPSTREAM_SOURCE_PROJECTION_PASS_RUNTIME_NOT_EXECUTED')
