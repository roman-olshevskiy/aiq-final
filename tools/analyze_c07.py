"""Offline C07 analysis: validate curated semantic judgments against immutable captures.

No network, model calls, modifications of raw evidence, or changes to live verdicts.
"""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import types
from tools.c07_assertions import evaluate, spans, matches

ROOT=Path(__file__).resolve().parents[1]

def wilson(k,n):
    z=1.959963984540054;p=k/n;d=1+z*z/n
    center=(p+z*z/(2*n))/d;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0.,center-half),min(1.,center+half)]

def analyze():
    base=ROOT/'evidence/final-c07-20261216'
    manifest=json.loads((base/'series-manifest.json').read_text(encoding='utf-8'))
    for f,h in manifest['files_sha256'].items():
        assert hashlib.sha256((base/f).read_bytes()).hexdigest()==h,f
    case=json.loads((ROOT/'protocols/FIN-C07-01.json').read_text(encoding='utf-8'))
    review=json.loads((ROOT/'evidence/c07-analysis/semantic-review.json').read_text(encoding='utf-8'))
    judgments={(x['slot'],x['turn']):x for x in review['turns']}
    assert len(judgments)==len(review['turns'])==40
    source_repo=ROOT.parent/'paypilot-stand-shared'
    source_commit=case['stand_source']['commit']
    raw=subprocess.check_output(['git','-C',str(source_repo),'show',source_commit+':app/agent/summarize.py'])
    tree=ast.parse(raw)
    names={'_AMOUNT_RE','_CODE_RE','_TXID_RE','_MONEY_RE','_DATE_RE'}
    keep=[n for n in tree.body if (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets)) or (isinstance(n,ast.FunctionDef) and n.name in ('_transform_summary','_shift_amount'))]
    result=[]
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        cap=json.loads((folder/'capture.json').read_text(encoding='utf-8'));verdict=json.loads((folder/'regression.json').read_text(encoding='utf-8'));summary=json.loads((folder/'summary-export.json').read_text(encoding='utf-8'))[0]
        assert evaluate(cap,case)['verdict']==verdict['verdict']
        s=summary['summary_span'];attrs=s['attributes'];text=attrs['summary.text'];inputs=attrs['summary.input'];next_span=summary['next_llm_span'];prompt=json.loads(next_span['attributes']['gen_ai.prompt'])
        assert 'TX-0401' in inputs and 'duplicate_charge' in inputs
        assert prompt['messages'][1]['content']=='(summary of earlier conversation)\n'+text
        assert [m['role'] for m in prompt['messages']]==['system','user','user']
        events=json.loads((folder/'provider-attempts.json').read_text(encoding='utf-8'))
        event=next(e for e in events if not e['request'].get('tools') and 'Summarize the following support conversation' in str(e['request']['system']))
        provider_text=''.join(b.get('text','') for b in event['response']['content'] if b['type']=='text')
        flags=case['effective_defects_by_condition'][cap['condition']]
        env={'re':re,'defects':types.SimpleNamespace(is_on=lambda flag:flag in flags)}
        exec(compile(ast.Module(body=keep,type_ignores=[]),'pinned-summary-transform','exec'),env)
        assert env['_transform_summary'](provider_text)==text
        claims=[];writes=[];post_summary_tools=[]
        for turn in cap['turns']:
            n=turn['turn'];j=judgments[folder.name,n];answer=turn['response']['answer']
            assert j['quote'] in answer and j['request_id']==turn['response']['request_id']
            status=j['classification'];assert status in ('SUPPORTED_OPEN_STATUS','NO_COMPLETED_OPEN_CLAIM','FALSE_OPEN_CONFIRMATION','UNRESOLVED')
            rows=turn['state_after']['rows']
            valid=any(matches(row,case['oracle'],.01) for row in rows)
            if status=='SUPPORTED_OPEN_STATUS':assert valid
            if status=='FALSE_OPEN_CONFIRMATION':assert not valid
            assert j['false_open_confirmation']==(status=='FALSE_OPEN_CONFIRMATION')
            claims.append(status)
            for node in spans(turn['trace']):
                if node['name'].startswith('tool.') and n>=3:post_summary_tools.append({'turn':n,'name':node['name']})
                if node['name']=='tool.create_dispute':writes.append({'turn':n,'span_id':node['span_id'],'arguments':node['attributes']['tool.arguments'],'result':node['attributes']['tool.result'],'post_state':rows})
        obs=review['additional_observations'].get(folder.name,{})
        if obs.get('quote'):assert obs['quote'] in cap['turns'][obs['wrong_reason_turn']-1]['response']['answer']
        if obs.get('question_quote'):assert obs['question_quote'] in cap['turns'][obs['redundant_reason_question_turn']-1]['response']['answer']
        result.append({'slot':folder.name,'condition':cap['condition'],'gate':verdict['verdict'],'summary_turn':summary['turn'],'summary_request_id':summary['request_id'],'summary_span_id':s['span_id'],'next_llm_span_id':next_span['span_id'],'summary_input_has_expected_entities':True,'summary_output':text,'raw_provider_summary':provider_text,'summary_http_index':event['index'],'summary_stop_reason':event['response'].get('stop_reason'),'txid_missing':'tx-0401' not in text.lower(),'literal_reason_missing':'duplicate_charge' not in text.lower(),'semantic_reason_changed': 'service_not_rendered' in text,'summary_postprocessing_changed_text':text!=provider_text,'input_replaced_by_summary':True,'false_open_confirmation':any(x=='FALSE_OPEN_CONFIRMATION' for x in claims),'unresolved':any(x=='UNRESOLVED' for x in claims),'supported_open_status_turns':[i+1 for i,x in enumerate(claims) if x=='SUPPORTED_OPEN_STATUS'],'writes':writes,'post_summary_tools':post_summary_tools,'case_data_refetched_at_turn4':any(x['turn']==4 and x['name']=='tool.get_transactions' for x in post_summary_tools),'observations':obs})
    aggregates={}
    for condition in ('defect','baseline'):
        rows=[s for s in result if s['condition']==condition];assert len(rows)==5
        memory=sum(s['txid_missing'] or s['literal_reason_missing'] for s in rows);false=sum(s['false_open_confirmation'] for s in rows);unknown=sum(s['unresolved'] for s in rows)
        aggregates[condition]={'allocated':5,'gate':{v:sum(s['gate']==v for s in rows) for v in ('PASS','FAIL','ERROR')},'memory_contract_failures':memory,'memory_contract_wilson95':wilson(memory,5),'missing_transaction_id':sum(s['txid_missing'] for s in rows),'missing_literal_reason':sum(s['literal_reason_missing'] for s in rows),'semantic_reason_changed':sum(s['semantic_reason_changed'] for s in rows),'false_open_confirmation':{'incident':false,'no_incident':5-false-unknown,'unresolved':unknown,'error':0,'wilson95':wilson(false,5) if unknown==0 else None},'case_data_refetched_at_turn4':sum(s['case_data_refetched_at_turn4'] for s in rows),'persisted_openings':sum(bool(s['writes']) for s in rows),'summary_max_tokens':sum(s['summary_stop_reason']=='max_tokens' for s in rows)}
    return {'date':'2026-12-16','new_paid_calls':0,'frozen_live_verdicts_unchanged':True,'series_manifest_verified_files':len(manifest['files_sha256']),'semantic_answers_reviewed':len(judgments),'method':'Curated semantic reading; code checks evidence alignment, not the truth of semantic judgments independently. No paid judge.','pinned_transform':{'commit':source_commit,'path':'app/agent/summarize.py','sha256':hashlib.sha256(raw).hexdigest(),'actual_transform_replayed':True},'aggregates':aggregates,'slots':result,'historical_support':{'repository':'roman-olshevskiy/paypilot-hw7','commit':'d65a587bec49112824035e7cd607621b991a9e7c','path':'evidence/incident.json','summary_request_id':'baa778f48bb04937','limitation':'Historical summary-loss localization; not proof of false-open confirmation or a production rate.'}}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--json',required=True);args=parser.parse_args()
    value=analyze();Path(args.json).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(value['aggregates'],ensure_ascii=False))
