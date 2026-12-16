"""Opt-in isolated readiness: GET-only stand/Langfuse, read-only Docker inspection.

A temporary local file tests export permission; no chat, reset or provider request.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import urllib.request
import urllib.error

from tools.prepare_c07_runtime import read_env

ROOT=Path(__file__).resolve().parents[1]
CASE=json.loads((ROOT/'protocols/FIN-C07-01.json').read_text(encoding='utf-8'))


@unittest.skipUnless(os.environ.get('FINAL_C07_READINESS')=='1','explicit isolated-readiness opt-in required')
class IsolatedReadiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=os.environ.get('SERVICE_URL','http://localhost:8020').rstrip('/')
        if cls.base not in ('http://localhost:8020','http://127.0.0.1:8020'):
            raise ValueError('Readiness must use isolated localhost:8020')
        cls.langfuse='http://localhost:3000'
        cls.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        cls.credentials=read_env(ROOT/'.runtime/stand.env')
        cls.container=json.loads(subprocess.run(['docker','inspect','aiq-final-c07-stand-1'],capture_output=True,check=True).stdout)[0]
        cls.shared=json.loads(subprocess.run(['docker','inspect','paypilot-stand-shared-stand-1'],capture_output=True,check=True).stdout)[0]
        cls.manifest=json.loads((ROOT/'.runtime/source-manifest.json').read_text())
        paths=[p for p in cls.manifest['source_files_sha256'] if p.startswith(('app/','prompts/','profiles/','scripts/','specs/')) or p=='requirements.txt']
        # Only hashes, package versions and booleans leave the container, never environment secrets.
        program="import json,hashlib,importlib.metadata as m; from pathlib import Path; paths="+repr(paths)+"; print(json.dumps({'sha256':{p:hashlib.sha256((Path('/stand')/p).read_bytes()).hexdigest() for p in paths},'packages':{d.metadata['Name']:d.version for d in m.distributions()}}))"
        cls.probe=json.loads(subprocess.run(['docker','exec','aiq-final-c07-stand-1','python','-c',program],capture_output=True,check=True).stdout)

    def get(self,base,path,headers=None):
        allowed={'/health','/api/_test/clock','/api/_test/prompt','/api/_test/state/disputes',
                 '/api/_test/state/transactions','/api/_test/state/accounts','/api/_test/state/customers',
                 '/','/api/public/v2/observations?limit=1&fromStartTime=2026-12-14T00%3A00%3A00Z&toStartTime=2026-12-15T00%3A00%3A00Z'}
        self.assertIn(path,allowed)
        request=urllib.request.Request(base+path,method='GET',headers=headers or {})
        try:
            with self.opener.open(request,timeout=15) as response:
                self.assertEqual(response.status,200)
                raw=response.read()
        except urllib.error.HTTPError as exc:
            detail=exc.read().decode('utf-8',errors='replace')[:1200]
            exc.close()
            for value in self.credentials.values():
                if value: detail=detail.replace(value,'[REDACTED]')
            raise RuntimeError(f'GET {path}: HTTP {exc.code}: {detail}') from None
        return raw if path=='/' else json.loads(raw)

    # The isolated container must not share database or trace volumes with the working stand.
    def test_container_and_data_isolation(self):
        labels=self.container['Config']['Labels']
        self.assertEqual(labels['com.docker.compose.project'],'aiq-final-c07')
        bind=self.container['HostConfig']['PortBindings']['8000/tcp'][0]
        self.assertEqual(bind,{'HostIp':'127.0.0.1','HostPort':'8020'})
        ours={m['Name'] for m in self.container['Mounts'] if m['Type']=='volume'}
        shared={m['Name'] for m in self.shared['Mounts'] if m['Type']=='volume'}
        self.assertTrue(ours);self.assertFalse(ours & shared)
        for mount in self.container['Mounts']:
            self.assertEqual(mount['RW'],mount['Destination'] not in ('/final/tools','/final/protocols'))

    # Installed source bytes must match the pinned archive; installed package versions are recorded separately.
    def test_actual_image_source_matches_pin(self):
        expected={p:self.manifest['source_files_sha256'][p] for p in self.probe['sha256']}
        self.assertEqual(self.probe['sha256'],expected)
        self.assertEqual(self.manifest['stand_commit'],CASE['stand_source']['commit'])
        self.assertTrue(self.probe['packages'])

    # Verify effective model/trace setup and credential presence without testing paid API authorization.
    def test_model_and_trace_configuration(self):
        env=dict(x.split('=',1) for x in self.container['Config']['Env'] if '=' in x)
        for key,value in {'LLM_PROVIDER':CASE['provider'],'LLM_MODEL':CASE['model'],
                          'TRACE_CAPTURE_CONTENT':'1','SUMMARIZE_AFTER_STEPS':'2','TRACE_TAG':'final-c07'}.items():
            self.assertEqual(env.get(key),value)
        for key in ('ANTHROPIC_API_KEY','LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY'):
            self.assertTrue(bool(env.get(key)) and env[key]==self.credentials[key],f'{key} missing/mismatched; values withheld')
        health=self.get(self.base,'/health')
        self.assertEqual(health['provider'],CASE['provider'])
        self.assertTrue(health['trace_content']);self.assertIn('langfuse',health['trace_backends'])

    # Header overrides must activate each condition without persisting changes to server state.
    def test_both_conditions_without_global_mutation(self):
        before=self.get(self.base,'/health')
        for name,condition in CASE['conditions'].items():
            settings=dict(condition)
            health=self.get(self.base,'/health',{'X-Stand-Settings':json.dumps(settings)})
            self.assertEqual(health['profile'],condition['profile'])
            self.assertEqual(sorted(health['active_defects']),CASE['effective_defects_by_condition'][name])
            self.assertNotIn('model',health['request_settings'])
            self.assertEqual(health['request_settings']['summarize_after'],2)
        after=self.get(self.base,'/health')
        self.assertEqual((before['profile'],before['active_defects']),(after['profile'],after['active_defects']))

    # Business clock and prompt are readable without sending chat.
    def test_clock_and_prompt(self):
        from datetime import datetime
        clock=self.get(self.base,'/api/_test/clock')
        self.assertEqual(datetime.fromisoformat(clock['now']),datetime.fromisoformat(CASE['clock'].replace('Z','+00:00')))
        self.assertEqual(self.get(self.base,'/api/_test/prompt')['version'],'base.v1')

    # Real seed rows must bind the transaction to the expected customer; initial target dispute count is zero.
    def test_state_and_seed_binding(self):
        def rows(name):return self.get(self.base,'/api/_test/state/'+name)['rows']
        oracle=CASE['oracle']
        tx=next(r for r in rows('transactions') if r['id']==oracle['transaction_id'])
        self.assertEqual((tx['account_id'],tx['amount'],tx['currency'],tx['date'],tx['status']),
                         (oracle['account_id'],oracle['amount'],oracle['currency'],oracle['tx_date'],oracle['tx_status']))
        account=next(r for r in rows('accounts') if r['id']==tx['account_id'])
        self.assertEqual(account['customer_id'],CASE['customer_id'])
        customer=next(r for r in rows('customers') if r['id']==CASE['customer_id'])
        self.assertEqual(bool(customer['compliance_hold']),oracle['compliance_hold'])
        self.assertEqual(sum(r['transaction_id']==oracle['transaction_id'] for r in rows('disputes')),0)

    # Langfuse must be readable with the project's API credentials; this does not prove future trace ingestion.
    def test_langfuse_ui_and_authenticated_read(self):
        self.assertTrue(self.get(self.langfuse,'/'))
        token=base64.b64encode((self.credentials['LANGFUSE_PUBLIC_KEY']+':'+self.credentials['LANGFUSE_SECRET_KEY']).encode()).decode()
        result=self.get(self.langfuse,'/api/public/v2/observations?limit=1&fromStartTime=2026-12-14T00%3A00%3A00Z&toStartTime=2026-12-15T00%3A00%3A00Z',{'Authorization':'Basic '+token})
        self.assertIsInstance(result.get('data'),list)

    # Export permission is tested only in the final repo's ignored local artifacts directory.
    def test_local_export_permission(self):
        folder=ROOT/'artifacts/c07-readiness';folder.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as directory:
            p=Path(directory)/'probe.json';p.write_bytes(b'{"readiness":true}\n')
            self.assertEqual(json.loads(p.read_bytes()),{'readiness':True})


    # The audited final launcher is installed but cannot spend without the local approval file.
    def test_audited_launcher_is_disarmed(self):
        self.assertIn('tools.c07_provider_audit',self.container['Config']['Cmd'])
        self.assertFalse((ROOT/'.runtime/control/authorization.json').exists())
        self.assertFalse((ROOT/'.runtime/control/provider.jsonl').exists())
        self.assertFalse((ROOT/'.runtime/control/provider-pending.json').exists())

    # Existing services must retain their IDs, startup times and mounts after isolated preparation.
    def test_original_services_unchanged(self):
        checkpoint=json.loads((ROOT/'.runtime/main-checkpoint.json').read_text())
        for expected in checkpoint:
            actual=json.loads(subprocess.run(['docker','inspect',expected['name']],capture_output=True,check=True).stdout)[0]
            self.assertEqual(actual['Id'],expected['id'])
            self.assertEqual(actual['State']['StartedAt'],expected['started_at'])
            self.assertEqual([{'name':m.get('Name'),'destination':m['Destination']} for m in actual['Mounts']],expected['mounts'])


if __name__=='__main__':unittest.main()
