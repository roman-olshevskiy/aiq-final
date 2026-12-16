"""Offline provider audit/budget tests; fake HTTP only."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from tools.c07_budget import AuditMeter, usage_cost

ROOT=Path(__file__).resolve().parents[1]
PRICE=json.loads((ROOT/'protocols/c07-pricing.json').read_text())


class FakeResponse:
    def __init__(self,status=200,usage=None,text='ok'):
        self.status_code=status;self.text=text;self.headers={'request-id':'fixture-provider-request'}
        self.body={'model':PRICE['model'],'usage':usage or {'input_tokens':1000,'output_tokens':100},'content':[{'text':text}]}
    def json(self):return self.body


class ProviderAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.meter=AuditMeter(self.folder,PRICE,['fixture-secret'])
        self.payload={'model':PRICE['model'],'max_tokens':1024,'messages':[{'role':'user','content':'fixture'}]}
        self.url='https://api.anthropic.com/v1/messages';self.calls=0
    def authorize(self,amount=0.50):
        (self.folder/'authorization.json').write_text(json.dumps({'paid_authorized':True,'maximum_usd':amount}))
    def post(self,**kwargs):
        def fake(url,**kw):self.calls+=1;return FakeResponse(**kwargs)
        return self.meter.post(fake,self.url,json=self.payload,headers={'x-api-key':'fixture-secret'})

    # Input buckets from Anthropic are disjoint; both cache durations must use their own prices.
    def test_cache_buckets_and_long_tier(self):
        usage={'input_tokens':1000,'output_tokens':100,'cache_read_input_tokens':2000,'cache_creation_input_tokens':3000,
               'cache_creation':{'ephemeral_5m_input_tokens':2000,'ephemeral_1h_input_tokens':1000}}
        self.assertAlmostEqual(usage_cost(usage,PRICE),0.00062)
        self.assertAlmostEqual(usage_cost({'input_tokens':100001,'output_tokens':100},PRICE),0.0502505)

    # Disarmed observer must never invoke the supplied HTTP transport.
    def test_disarmed_blocks_network(self):
        with self.assertRaises(PermissionError):self.post()
        self.assertEqual(self.calls,0)

    # A cap smaller than the next reservation stops before any payable request.
    def test_budget_reservation_blocks_network(self):
        self.authorize(0.01)
        with self.assertRaises(PermissionError):self.post()
        self.assertEqual(self.calls,0)

    # Full raw request/response and usage are retained, while credentials are removed.
    def test_success_and_redaction(self):
        self.authorize();self.payload['messages'][0]['content']='fixture-secret'
        self.post(text='fixture-secret')
        records=self.meter.records();self.assertEqual(len(records),1)
        self.assertEqual(records[0]['request_id'],'fixture-provider-request')
        self.assertAlmostEqual(records[0]['cost_usd'],0.00015)
        self.assertFalse(records[0]['uncertain']);self.assertEqual(self.calls,1)
        self.assertNotIn('fixture-secret',(self.folder/'provider.jsonl').read_text())
        self.assertFalse((self.folder/'provider-pending.json').exists())

    # HTTP/provider errors count as uncertain expenditure and block the next attempt instead of retrying.
    def test_error_stops_next_http(self):
        self.authorize()
        with self.assertRaises(RuntimeError):self.post(status=500)
        self.assertTrue(self.meter.records()[0]['uncertain'])
        with self.assertRaises(PermissionError):self.post()
        self.assertEqual(self.calls,1)

    # Missing usage cannot be silently converted to a zero charge.
    def test_missing_usage_is_not_zero(self):
        self.authorize()
        def fake(url,**kw):self.calls+=1;resp=FakeResponse();resp.body.pop('usage');return resp
        with self.assertRaises(ValueError):self.meter.post(fake,self.url,json=self.payload)
        self.assertTrue(self.meter.records()[0]['uncertain'])
        self.assertEqual(self.meter.records()[0]['accounted_usd'],0.025)

    # An interrupted request marker must forbid automatic resume.
    def test_pending_request_blocks_resume(self):
        self.authorize();(self.folder/'provider-pending.json').write_text('{}')
        with self.assertRaises(PermissionError):self.post()
        self.assertEqual(self.calls,0)

    # Unexpected model, output budget or prompt size is rejected before HTTP.
    def test_unreviewed_request_shapes_are_blocked(self):
        self.authorize()
        for change in [{'model':'another-model'},{'max_tokens':2048},{'messages':[{'content':'x'*50001}]}]:
            with self.subTest(change=list(change)):
                original=copy.deepcopy(self.payload);self.payload.update(change)
                with self.assertRaises(ValueError):self.post()
                self.payload=original
        self.assertEqual(self.calls,0)


if __name__=='__main__':unittest.main()
