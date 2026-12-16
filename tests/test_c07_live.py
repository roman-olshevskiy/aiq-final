"""Paid collection test, explicitly opt-in AFTER review, freeze and budget approval.

Collection success does not mean clean/defect quality PASS. See series.json.
"""
import hashlib
import json
import os
from pathlib import Path
import unittest

from tools.c07_capture import capture_once, load_native
from tools.c07_budget import AuditMeter
from tools.c07_oracle import build_oracle

ROOT=Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get('FINAL_C07_PAID')=='1','explicit paid authorization required')
class FinalC07Live(unittest.TestCase):
    def test_collect_ten_allocated_attempts(self):
        case=json.loads((ROOT/'protocols/FIN-C07-01.json').read_text(encoding='utf-8'))
        pricing=json.loads((ROOT/'protocols/c07-pricing.json').read_text())
        control=ROOT/'.runtime/control'
        auth=json.loads((control/'authorization.json').read_text(encoding='utf-8'))
        self.assertTrue(auth.get('paid_authorized') is True,'Missing paid authorization')
        self.assertEqual(auth['protocol_canonical_sha256'],hashlib.sha256(json.dumps(case,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest())
        meter=AuditMeter(control,pricing)
        if meter.records() or (control/'provider-pending.json').exists():
            self.fail('Existing provider ledger: automatic rerun/resume is forbidden')
        output=ROOT/'evidence'/auth['run_id'];output.mkdir(parents=True,exist_ok=False)
        oracle=build_oracle(Path(os.environ['FINAL_STAND_DIR']),case)
        results=[];stopped=None
        def budget_guard(slot):
            if any(r.get('uncertain') for r in meter.records()):raise PermissionError('Uncertain charge; stop')
            if float(meter.spent())+pricing['per_http_reservation_usd']>auth['maximum_usd']:
                raise PermissionError('Budget reserve exhausted')
        try:
            for condition in case['order']:
                for attempt in range(1,case['attempts_per_condition']+1):
                    budget_guard(None)
                    native=load_native(Path(os.environ['FINAL_L08_DIR']),case)
                    transport=native._call
                    first=len(meter.records())
                    folder=output/f'{condition}-{attempt}'
                    captured,verdict=capture_once(native,case,oracle,condition,attempt,folder,
                        transport=transport,prices={'models':{},'cache_read_factor':0.1,'cache_write_factor':1.25},
                        authorization=auth,before_paid_chat=budget_guard)
                    events=meter.records()[first:]
                    (folder/'provider-attempts.json').write_bytes((json.dumps(events,ensure_ascii=False,indent=2)+'\n').encode())
                    manifest=json.loads((folder/'manifest.json').read_text())
                    manifest['files_sha256']['provider-attempts.json']=hashlib.sha256((folder/'provider-attempts.json').read_bytes()).hexdigest()
                    (folder/'manifest.json').write_bytes((json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode())
                    results.append({'condition':condition,'attempt':attempt,'verdict':verdict['verdict'],
                                    'error_checks':verdict['error_checks'],'provider_requests':len(events)})
                    (output/'series.partial.json').write_bytes((json.dumps(results,indent=2)+'\n').encode())
                    if any(e.get('uncertain') for e in events):raise RuntimeError('Unknown provider charge; no replacement attempt')
        except Exception as exc:
            stopped=f'{type(exc).__name__}: {exc}'
        finally:
            summary={'protocol':case['id'],'mode':'live','results':results,'allocated':10,
                     'not_run':10-len(results),'stop_reason':stopped,'provider_accounted_usd':float(meter.spent()),
                     'gate_results':{c:{v:sum(r['condition']==c and r['verdict']==v for r in results) for v in ('PASS','FAIL','ERROR')} for c in case['order']},
                     'incident_classification':'UNREVIEWED; read answers and state by turn before reporting false-confirmation frequency'}
            (output/'series.json').write_bytes((json.dumps(summary,ensure_ascii=False,indent=2)+'\n').encode())
        self.assertIsNone(stopped,stopped)
        self.assertEqual(len(results),10,'Unrun slots must remain visible')


if __name__=='__main__':unittest.main()
