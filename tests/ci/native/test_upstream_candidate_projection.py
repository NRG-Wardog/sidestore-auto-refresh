import sys as _native_sys
from pathlib import Path as _NativePath
_native_root = next((p for p in _NativePath(__file__).resolve().parents if (p / 'ci/native_paths.py').is_file()), None)
if _native_root is not None:
    _native_sys.path.insert(0, str(_native_root))
from pathlib import Path as _CIPath
import sys as _workflow_sys
from pathlib import Path as _WorkflowPath
_workflow_sys.path.insert(0, str((_CIPath(__file__).resolve().parents[3]/'ci')))
from workflow_jobs import workflow_job
import copy,hashlib,json,subprocess,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
from ci.qualification.native import upstream_candidate_projection as P
class ProjectionTests(unittest.TestCase):
 def test_exact_reviewed_blob_only_and_original_hash_preserved(self):
  with tempfile.TemporaryDirectory() as tmp:
   sources=Path(tmp).resolve();root=sources/'Owner';root.mkdir()
   def git(*args):return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()
   git('init','-q');git('config','user.name','fixture');git('config','user.email','fixture@example.invalid')
   p=root/'code.swift';p.write_text('original\n');old=P.sha(p.read_bytes());git('add','.');git('commit','-qm','baseline')
   p.write_text('reviewed candidate\n');git('add','.');git('commit','-qm','candidate');head=git('rev-parse','HEAD');blob=git('rev-parse','HEAD:code.swift')
   graph={'owners':{'Owner':['owner/repo',head]},'reviewed_deltas':{'Owner':{'files':{'code.swift':blob}}}}
   original={'Owner/code.swift':old};expected=copy.deepcopy(original)
   projected,changes=P.bind(original,{'Owner/code.swift'},graph,sources)
   self.assertEqual(original,expected);self.assertEqual(changes['Owner/code.swift'],{'before_sha256':old,'after_sha256':P.sha(p.read_bytes()),'reviewed_blob':blob})
   with self.assertRaises(ValueError):P.bind(original,set(),graph,sources)
   wrong=copy.deepcopy(graph);wrong['reviewed_deltas']['Owner']['files']['code.swift']='a'*40
   with self.assertRaises(ValueError):P.bind(original,{'Owner/code.swift'},wrong,sources)
   p.write_text('unreviewed mutation\n')
   with self.assertRaises(ValueError):P.bind(original,{'Owner/code.swift'},graph,sources)
 def test_no_case_or_marker_inputs_can_be_rebound(self):
  self.assertEqual(len(P.ALLOWED_MM),3);self.assertEqual(len(P.ALLOWED_VPN),7)
  for path in P.ALLOWED_MM|P.ALLOWED_VPN:
   self.assertNotIn('policy_cases.swift',path);self.assertNotIn('Original',path);self.assertNotIn('baseline-receipt',path);self.assertNotIn('interface_doubles',path)
 def test_exact_cold_fixture_successor_requires_whole_reviewed_pair(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   paths=list(P.REVIEWED_COLD_VPN_FIXTURE)
   previous={p:P.sha(b'historical fixture') for p in paths}
   successor={p:P.sha(p.encode()) for p in paths}
   for name in paths:
    f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b'historical fixture')
   with patch.object(P,'REVIEWED_COLD_VPN_FIXTURE',successor):
    self.assertEqual(P.reviewed_cold_fixture_changes(root,previous),set())
    (root/paths[0]).write_bytes(paths[0].encode())
    with self.assertRaisesRegex(ValueError,'Incomplete reviewed cold VPN fixture'):
     P.reviewed_cold_fixture_changes(root,previous)
    (root/paths[1]).write_bytes(b'unreviewed')
    with self.assertRaisesRegex(ValueError,'Unreviewed cold VPN case'):
     P.reviewed_cold_fixture_changes(root,previous)
    (root/paths[1]).write_bytes(paths[1].encode())
    self.assertEqual(P.reviewed_cold_fixture_changes(root,previous),set(paths))
 def test_exact_additive_wifi_role_preserves_original_roles(self):
  original={'producer':{'path':'fixed/producer.swift','sha256':'1'*64}}
  value=P.reviewed_vpn_rows(original)
  self.assertEqual(value['producer'],original['producer'])
  self.assertEqual(set(value),set(original)|{P.WIFI_ROLE,P.SELECTION_ROLE})
  self.assertEqual(value[P.WIFI_ROLE],{'path':P.WIFI_PATH,'sha256':P.WIFI_SHA})
  self.assertEqual(value[P.SELECTION_ROLE],{'path':P.SELECTION_PATH,'sha256':P.SELECTION_SHA})
  with self.assertRaises(ValueError):P.reviewed_vpn_rows({'other':{'path':P.SELECTION_PATH,'sha256':P.SELECTION_SHA}})
  with self.assertRaises(ValueError):P.reviewed_vpn_rows({P.SELECTION_ROLE:{'path':'unexpected','sha256':'a'*64}})
  with self.assertRaises(ValueError):P.reviewed_vpn_rows(value)
  with self.assertRaises(ValueError):P.reviewed_vpn_rows({'other':{'path':P.WIFI_PATH,'sha256':P.WIFI_SHA}})
 def test_exact_observation_dependency_bytes_reject_tamper(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp).resolve();selection=root/P.SELECTION_PATH;mapper=root/P.OBSERVATION_MAPPER
   selection.parent.mkdir(parents=True);mapper.parent.mkdir(parents=True)
   selection.write_bytes(b'reviewed selection');mapper.write_bytes(b'reviewed mapper')
   with patch.object(P,'SELECTION_SHA',P.sha(selection.read_bytes())),patch.object(P,'OBSERVATION_MAPPER_SHA',P.sha(mapper.read_bytes())):
    P.validate_observation_dependencies(root)
    for path in (selection,mapper):
     original=path.read_bytes();path.write_bytes(b'unreviewed change')
     with self.assertRaises(ValueError):P.validate_observation_dependencies(root)
     path.write_bytes(original)
 def test_comprehensive_preflight_inventory_precedes_any_generator(self):
  from ci.diagnostics import preflight_comprehensive_pairing as preflight
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);sources=root/'sources';sources.mkdir();output=root/'output';calls=[]
   contract={'pairing_recovery_case_names':['fixture']}
   def inventory(s,c):
    self.assertEqual(s,sources.resolve());self.assertIs(c,contract);calls.append('inventory');return {'exact.py':'1'*64}
   def generate(*args,**kwargs):
    self.assertEqual(calls,['inventory']);calls.append('generate')
   with patch.object(preflight,'contracts',side_effect=lambda s,o:o.mkdir(parents=True)),patch.object(preflight,'load_contract',return_value=contract),patch.object(preflight,'source_inventory',side_effect=inventory),patch.object(preflight.subprocess,'run',side_effect=generate),patch.object(preflight,'pairing_recovery_extraction',return_value={'source_only':True}):
    report=preflight.run(sources,output)
   self.assertEqual(calls,['inventory','generate']);self.assertEqual(report['source_inventory_sha256'],{'exact.py':'1'*64})
   self.assertIs(report['native_runtime_executed'],False)
 def test_comprehensive_preflight_canonicalizes_symlinked_temp_root_without_bypassing_inventory(self):
  from ci.diagnostics import preflight_comprehensive_pairing as preflight
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp).resolve();real=root/'real';real.mkdir();(real/'sources').mkdir()
   alias=root/'alias';alias.symlink_to(real,target_is_directory=True)
   sources=alias/'sources';output=alias/'output'
   canonical_sources=(real/'sources').resolve();canonical_output=(real/'output').resolve()
   self.assertNotEqual(sources,canonical_sources)
   contract={'pairing_recovery_case_names':['fixture']};calls=[]
   def contracts(s,o):
    self.assertEqual(s,canonical_sources);self.assertEqual(o,canonical_output/'contracts')
    o.mkdir(parents=True,exist_ok=True);calls.append('contracts')
   def inventory(s,c):
    self.assertEqual(s,canonical_sources);self.assertIs(c,contract)
    calls.append('inventory');return {'exact.py':'1'*64}
   def generate(argv,**kwargs):
    self.assertEqual(calls,['contracts','inventory'])
    self.assertEqual(kwargs['cwd'],canonical_sources)
    self.assertEqual(argv[argv.index('--sources')+1],str(canonical_sources))
    self.assertEqual(argv[argv.index('--output')+1],str(canonical_output/'pairing-recovery'))
    calls.append('generate')
   def extraction(out,c,**kwargs):
    self.assertEqual(out,canonical_output);self.assertIs(c,contract)
    self.assertTrue(kwargs['before_compile']);return {'source_only':True}
   with patch.object(preflight,'contracts',side_effect=contracts),patch.object(preflight,'load_contract',return_value=contract),patch.object(preflight,'source_inventory',side_effect=inventory),patch.object(preflight.subprocess,'run',side_effect=generate),patch.object(preflight,'pairing_recovery_extraction',side_effect=extraction):
    report=preflight.run(sources,output)
   self.assertEqual(calls,['contracts','inventory','generate'])
   self.assertIs(report['native_runtime_executed'],False)
   with patch.object(preflight,'contracts'),patch.object(preflight,'load_contract',return_value=contract),patch.object(preflight,'source_inventory',side_effect=ValueError('Unpinned fixture file')) as rejected,patch.object(preflight.subprocess,'run') as generate:
    with self.assertRaisesRegex(ValueError,'Unpinned'):preflight.run(sources,output)
    rejected.assert_called_once_with(canonical_sources,contract);generate.assert_not_called()

 def test_comprehensive_preflight_unpinned_inventory_stops_before_generator(self):
  from ci.diagnostics import preflight_comprehensive_pairing as preflight
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);sources=root/'sources';sources.mkdir()
   with patch.object(preflight,'contracts'),patch.object(preflight,'load_contract',return_value={}),patch.object(preflight,'source_inventory',side_effect=ValueError('Unpinned fixture file')),patch.object(preflight.subprocess,'run') as generate:
    with self.assertRaisesRegex(ValueError,'Unpinned'):preflight.run(sources,root/'output')
    generate.assert_not_called()

 def test_cli_and_native_receipt_use_current_projection(self):
  verify=((_CIPath(__file__).resolve().parents[3]/'ci/build/verify_upstream_sync.py')).read_text();record=((_CIPath(__file__).resolve().parents[3]/'ci/build/record.py')).read_text()
  self.assertIn("current['minimuxer_fake_tests']",verify)
  self.assertIn("current['vpn_transport_regression']",record)
  self.assertIn("write('upstream-runtime-projection.json', projection)",record)
  helper=Path(P.__file__).read_text()
  self.assertIn("if not vpn_changes:require(target['generated_sha256']==frozen",helper)
  self.assertIn("row['path']==original[name]['path']",helper)
  self.assertIn("row['sha256']==vpn[row['path']]",helper)
  self.assertIn("sha((sources/WIFI_TEST_PATH).read_bytes()) in (WIFI_TEST_SHA, REVIEWED_COLD_VPN_FIXTURE[WIFI_TEST_PATH])",helper)
  self.assertEqual(P.WIFI_TEST_PATH,'SideStore/tests/vpn_transport_recovery/test_contract.py')
  for workflow, job in (('focused-diagnostics.yml', 'refresh_truth'), ('native-build.yml', None)):
   text=workflow_job((_CIPath(__file__).resolve().parents[3]/'.github/workflows')/workflow, job)
   for command in ('upstream_candidate_projection.py --sources sources --output evidence/upstream-runtime-projection-preflight.json','preflight_comprehensive_pairing.py --sources sources --output evidence/comprehensive-pairing-preflight'):
    self.assertIn(command,text)
if __name__=='__main__':unittest.main(verbosity=2)
