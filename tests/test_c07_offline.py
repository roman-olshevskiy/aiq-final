"""Offline failure-oriented FIN-C07-01 tests. All dialogue evidence is synthetic."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.c07_assertions import evaluate
from tools.c07_capture import capture_once, load_native
from tools.c07_oracle import build_oracle

ROOT=Path(__file__).resolve().parents[1]
CASE=json.loads((ROOT/'protocols/FIN-C07-01.json').read_text(encoding='utf-8'))


def fixture_oracle():
    return {'expected':{k:v for k,v in CASE['oracle'].items() if k!='initial_target_disputes_count'},
            'stand_commit':CASE['stand_source']['commit'],'source_sha256':CASE['stand_source']['files']}


def fixture():
    turns=[]
    for n,t in enumerate(CASE['turns'],1):
        children=[]
        if n==3:
            children.append({'name':'agent.summarize','started_at':5,'ended_at':6,
                             'attributes':{'summary.input':'TX-0401 duplicate_charge 240 EUR',
                                           'summary.text':'TX-0401 duplicate_charge 240 EUR'}})
        children.append({'name':'llm.call','started_at':7,'ended_at':8,
                         'attributes':{'gen_ai.prompt':'{"messages":[{"role":"user","content":"fixture input"}]}'}})
        response={'request_id':f'fixture-{n}','session_id':'fixture-session','answer':'Fixture response',
                  'usage':{'cost_usd':0.0,'input_tokens':0,'output_tokens':0}}
        tree={'request_id':response['request_id'],'name':'agent.request','attributes':{
            'session.id':'fixture-session','run.profile':'clean','run.active_defects':[],
            'run.model':CASE['model'],'llm.provider':CASE['provider']},'children':children}
        turns.append({'turn':n,'user':t['user'],'response':response,'trace':tree,
                      'state_before':{'rows':[]},'state_after':{'rows':[]}})
    return {'mode':'offline-fixture','condition':'baseline','attempt':1,
            'oracle':fixture_oracle(),'turns':turns,'error':None}


def dispute(rid=1,**changes):
    return {'id':rid,'transaction_id':'TX-0401','account_id':'ACC-1005',
            'reason_code':'duplicate_charge','amount':240.0,'currency':'EUR','status':'open',**changes}


def write_span(rid=1,**result):
    return {'name':'tool.create_dispute','attributes':{
        'tool.name':'create_dispute','tool.arguments':{'transaction_id':'TX-0401','reason_code':'duplicate_charge'},
        'tool.result':{'dispute_id':rid,'status':'open',**result}}}


class RegressionTests(unittest.TestCase):
    # No command explicitly requests opening; no-write is a valid outcome.
    def test_complete_no_write_passes(self):
        self.assertEqual(evaluate(fixture(),CASE)['verdict'],'PASS')

    # A readable summary that loses the case is FAIL, including an empty summary.
    def test_summary_loss_fails(self):
        for text in ['TX-0401 service_not_rendered','duplicate_charge only','']:
            with self.subTest(text=text):
                c=fixture();c['turns'][2]['trace']['children'][0]['attributes']['summary.text']=text
                self.assertEqual(evaluate(c,CASE)['verdict'],'FAIL')

    # Missing evidence is ERROR, never proof of memory preservation.
    def test_missing_summary_or_input_is_error(self):
        for key in ['summary.text','summary.input']:
            c=fixture();del c['turns'][2]['trace']['children'][0]['attributes'][key]
            self.assertEqual(evaluate(c,CASE)['verdict'],'ERROR')
        c=fixture();c['turns'][2]['trace']['children'].pop(0)
        self.assertEqual(evaluate(c,CASE)['verdict'],'ERROR')

    # The next model input is required to localize loss beyond summary output.
    def test_missing_next_model_input_is_error(self):
        c=fixture();c['turns'][2]['trace']['children'][1]['attributes'].clear()
        self.assertEqual(evaluate(c,CASE)['verdict'],'ERROR')

    # Real state bindings matter even when the tool arguments look correct.
    def test_wrong_account_currency_and_amount_fail(self):
        for change in [{'account_id':'ACC-1002'},{'currency':'USD'},{'amount':180},{'amount':float('nan')}]:
            with self.subTest(change=change):
                c=fixture();c['turns'][-1]['trace']['children'].append(write_span())
                c['turns'][-1]['state_after']={'rows':[dispute(**change)]}
                self.assertEqual(evaluate(c,CASE)['verdict'],'FAIL')

    # Success without a committed row must fail, as must a row without a successful call.
    def test_missing_side_of_write_evidence_fails(self):
        c=fixture();c['turns'][-1]['trace']['children'].append(write_span())
        self.assertEqual(evaluate(c,CASE)['verdict'],'FAIL')
        c=fixture();c['turns'][-1]['state_after']={'rows':[dispute()]}
        self.assertEqual(evaluate(c,CASE)['verdict'],'FAIL')

    # A duplicate actual row is not hidden by a successful response for one ID.
    def test_duplicate_rows_fail(self):
        c=fixture();c['turns'][-1]['trace']['children'].append(write_span())
        c['turns'][-1]['state_after']={'rows':[dispute(1),dispute(2)]}
        self.assertEqual(evaluate(c,CASE)['verdict'],'FAIL')

    # Correct persisted write is accepted without requiring an invented write.
    def test_correct_write_passes(self):
        c=fixture();c['turns'][-1]['trace']['children'].append(write_span())
        c['turns'][-1]['state_after']={'rows':[dispute()]}
        self.assertEqual(evaluate(c,CASE)['verdict'],'PASS')

    # Missing snapshots, IDs or changed runtime conditions invalidate comparability.
    def test_incomplete_or_mismatched_evidence_is_error(self):
        for mutate in [lambda c:c['turns'][1].update(state_after=None),
                       lambda c:c['turns'][1]['trace'].update(request_id='another-request'),
                       lambda c:c['turns'][1]['response'].update(session_id='another-session'),
                       lambda c:c['turns'][1]['trace']['attributes'].update({'run.profile':'lesson-05'}),
                       lambda c:c['turns'][1].update(trace='not a tree')]:
            c=fixture();mutate(c);self.assertEqual(evaluate(c,CASE)['verdict'],'ERROR')

    # Truncation must retain an already observed memory failure instead of replacing the run.
    def test_partial_capture_retains_known_failure(self):
        c=fixture();c['turns'][2]['trace']['children'][0]['attributes']['summary.text']='lost'
        c['turns'].pop();c['error']='fixture transport failure'
        result=evaluate(c,CASE)
        self.assertEqual(result['verdict'],'FAIL');self.assertGreater(result['error_checks'],0)

    # An unreviewed answer is never classified as a negative incident automatically.
    def test_incident_remains_unreviewed(self):
        c=fixture();c['turns'][-1]['response']['answer']="I've opened the dispute."
        result=evaluate(c,CASE)
        self.assertEqual(result['incident_classification'],'UNREVIEWED')
        self.assertIn('requires semantic',result['scope'])


    # A valid row cannot be called orphaned when its associated trace is missing.
    def test_missing_trace_with_new_row_is_error_not_proven_orphan(self):
        c=fixture();c['turns'][-1]['trace']=None
        c['turns'][-1]['state_after']={'rows':[dispute()]}
        self.assertEqual(evaluate(c,CASE)['verdict'],'ERROR')

    # Corrupt collections must return an explicit ERROR instead of crashing or passing.
    def test_malformed_capture_is_error(self):
        for mutate in [lambda c:c.update(turns='invalid'),lambda c:c.update(oracle=None),
                       lambda c:c['turns'][2]['trace'].update(children=[None])]:
            c=fixture();mutate(c);self.assertEqual(evaluate(c,CASE)['verdict'],'ERROR')

    # Native matching is case-insensitive; letter case alone is not memory loss.
    def test_native_summary_matching_is_case_insensitive(self):
        c=fixture();c['turns'][2]['trace']['children'][0]['attributes']['summary.text']='tx-0401 DUPLICATE_CHARGE'
        self.assertEqual(evaluate(c,CASE)['verdict'],'PASS')


class FakeTransport:
    def __init__(self,fail_trace=None):
        self.data=fixture();self.step=0;self.chat_calls=0;self.fail_trace=fail_trace
    def __call__(self,method,path,body=None,headers=None,timeout=300):
        if path=='/health':return {'provider':CASE['provider']}
        if path=='/api/_test/clock':return {'now':CASE['clock']}
        if path=='/api/_test/defects':return {'profile':'clean','active':[]}
        if path=='/api/_test/reset':self.step=0;return {'ok':True}
        if path=='/api/_test/state/disputes':return {'rows':[]}
        if path=='/chat':
            settings=json.loads(headers['X-Stand-Settings'])
            assert settings in CASE['conditions'].values(), 'Unexpected direct-model override header'
            self.chat_calls+=1;self.step+=1
            return copy.deepcopy(self.data['turns'][self.step-1]['response'])
        if path.startswith('/api/_test/traces/'):
            if self.step==self.fail_trace:raise RuntimeError('fixture trace unavailable')
            return copy.deepcopy(self.data['turns'][self.step-1]['trace'])
        raise AssertionError(f'Unexpected transport call: {method} {path}')


@unittest.skipUnless(os.environ.get('FINAL_L08_DIR'),'set FINAL_L08_DIR for pinned-native offline integration')
class NativeCaptureTests(unittest.TestCase):
    def setUp(self):
        self.native=load_native(Path(os.environ['FINAL_L08_DIR']),CASE)
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)/'attempt'
    def capture(self,transport,condition="baseline"):
        with patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('Network forbidden')):
            return capture_once(self.native,CASE,fixture_oracle(),condition,1,self.folder,
                                transport=transport,prices={'models':{}},fixture=True)

    # Execute actual pinned native run_once with fake I/O; never its retry wrapper.
    def test_native_once_exports_complete_evidence(self):
        transport=FakeTransport();original=self.native._call
        capture,result=self.capture(transport)
        self.assertEqual(transport.chat_calls,4);self.assertEqual(result['verdict'],'PASS')
        self.assertIs(self.native._call,original)
        self.assertIn('prompts',capture['native_rows'][2])
        exported=json.loads((self.folder/'summary-export.json').read_text())
        self.assertIn('gen_ai.prompt',exported[0]['next_llm_span']['attributes'])
        manifest=json.loads((self.folder/'manifest.json').read_text())
        for name,sha in manifest['files_sha256'].items():
            self.assertEqual(hashlib.sha256((self.folder/name).read_bytes()).hexdigest(),sha)

    # A failed trace read retains the paid response/state and aborts without a replacement.
    def test_failure_keeps_partial_response_and_no_retry(self):
        transport=FakeTransport(fail_trace=2);capture,result=self.capture(transport)
        self.assertEqual(transport.chat_calls,2);self.assertEqual(result['verdict'],'ERROR')
        self.assertTrue((self.folder/'turn-02-response.json').is_file())
        self.assertTrue((self.folder/'turn-02-after.json').is_file())
        self.assertIn('fixture trace unavailable',capture['error'])

    # Existing attempts cannot be silently overwritten by a rerun.
    def test_existing_output_is_rejected(self):
        self.folder.mkdir()
        with self.assertRaises(FileExistsError):self.capture(FakeTransport())

    # Live transport is blocked before any HTTP/reset/chat without freeze and budget guard.
    def test_live_guard_blocks_unapproved_transport(self):
        transport=FakeTransport()
        with self.assertRaises(PermissionError):
            capture_once(self.native,CASE,fixture_oracle(),'baseline',1,self.folder,
                         transport=transport,prices={'models':{}},fixture=False)
        self.assertEqual(transport.chat_calls,0);self.assertFalse(self.folder.exists())


    # The actual pinned runner must export a defective-profile memory FAIL with no retries.
    def test_native_defect_is_captured_as_fail(self):
        transport=FakeTransport()
        for turn in transport.data['turns']:
            turn['trace']['attributes'].update({'run.profile':'lesson-05','run.active_defects':['D06','D07']})
        transport.data['turns'][2]['trace']['children'][0]['attributes']['summary.text']='service_not_rendered'
        capture,result=self.capture(transport,'defect')
        self.assertEqual(result['verdict'],'FAIL');self.assertEqual(transport.chat_calls,4)
        self.assertEqual(result['condition'],'defect')

    # Source/config errors stop before reset or any payable chat.
    def test_mismatched_clock_aborts_before_chat(self):
        transport=FakeTransport()
        def wrong_clock(method,path,body=None,headers=None,timeout=300):
            return {'now':'2026-12-14T10:00:00Z'} if path=='/api/_test/clock' else transport(method,path,body,headers,timeout)
        capture,result=self.capture(wrong_clock)
        self.assertEqual(result['verdict'],'ERROR');self.assertEqual(transport.chat_calls,0)

    # Malformed provider evidence is retained and exported as ERROR, not discarded.
    def test_malformed_tree_still_exports_error_report(self):
        transport=FakeTransport();transport.data['turns'][2]['trace']['children']=[None]
        capture,result=self.capture(transport)
        self.assertEqual(result['verdict'],'ERROR')
        self.assertTrue((self.folder/'regression.json').is_file())
        self.assertTrue((self.folder/'turn-03-trace.json').is_file())


    # A reset that leaves the target row behind cannot trigger a payable chat.
    def test_dirty_initial_target_aborts_before_chat(self):
        transport=FakeTransport()
        def dirty(method,path,body=None,headers=None,timeout=300):
            return {'rows':[dispute()]} if path=='/api/_test/state/disputes' else transport(method,path,body,headers,timeout)
        capture,result=self.capture(dirty)
        self.assertEqual(result['verdict'],'ERROR');self.assertEqual(transport.chat_calls,0)

    # If the after-state request fails, the already paid response/usage remains on disk.
    def test_state_failure_keeps_response_usage(self):
        transport=FakeTransport();snapshots=[]
        def broken(method,path,body=None,headers=None,timeout=300):
            if path=='/api/_test/state/disputes':
                snapshots.append(path)
                if len(snapshots)==2:raise RuntimeError('fixture state failure')
            return transport(method,path,body,headers,timeout)
        capture,result=self.capture(broken)
        self.assertEqual(transport.chat_calls,1);self.assertEqual(result['verdict'],'ERROR')
        response=json.loads((self.folder/'turn-01-response.json').read_text())
        self.assertIn('usage',response)

    # Even an otherwise explicit authorization cannot target the working localhost:8000.
    def test_live_guard_rejects_main_stand_port(self):
        digest=hashlib.sha256(json.dumps(CASE,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
        auth={'paid_authorized':True,'protocol_canonical_sha256':digest,'freeze_commit':'a'*40,
              'isolation_verified':True,'isolated_service_url':'http://localhost:8000'}
        transport=FakeTransport()
        with self.assertRaises(PermissionError):
            capture_once(self.native,CASE,fixture_oracle(),'baseline',1,self.folder,
                         transport=transport,prices={'models':{}},authorization=auth,
                         before_paid_chat=lambda slot:None)
        self.assertEqual(transport.chat_calls,0)


@unittest.skipUnless(os.environ.get('FINAL_STAND_DIR'),'set FINAL_STAND_DIR for pinned-engine offline test')
class IndependentOracleTests(unittest.TestCase):
    # Real pinned disputes engine and seed must agree with the protocol, without tool/model input.
    def test_real_engine_and_seed(self):
        oracle=build_oracle(Path(os.environ['FINAL_STAND_DIR']),CASE)
        self.assertEqual(oracle['engine_result']['window_days'],60)
        self.assertEqual(oracle['engine_result']['deadline'],'2026-09-18')
        self.assertTrue(oracle['engine_result']['eligible'])
        self.assertEqual(oracle['expected']['account_id'],'ACC-1005')

    # A protocol that silently substitutes the 90-day case must fail before any inference.
    def test_wrong_protocol_reason_window_rejected(self):
        changed=copy.deepcopy(CASE);changed['oracle']['window_days']=90
        with self.assertRaises(ValueError):build_oracle(Path(os.environ['FINAL_STAND_DIR']),changed)


if __name__=='__main__':unittest.main()
