"""Read pinned local Git objects and independently verify selected final-project facts.

No fetch, checkout, source writes, HTTP calls, model calls or stand operations.
"""
import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def wilson(k, n):
    z = 1.959963984540054
    p = k / n
    center = (p + z*z/(2*n)) / (1 + z*z/n)
    radius = z*((p*(1-p)/n + z*z/(4*n*n))**0.5)/(1 + z*z/n)
    return [round(max(0, center-radius)*100, 1), round(min(1, center+radius)*100, 1)]


def verify(source_root):
    manifest = json.loads((ROOT/'sources/verified-evidence.json').read_text(encoding='utf-8'))
    files = {f['id']: f for f in manifest['files']}
    cache = {}

    def git_bytes(repo, commit, path):
        return subprocess.run(['git', '-C', str(source_root/repo), 'show', f'{commit}:{path}'],
                              check=True, capture_output=True).stdout

    for key, f in files.items():
        raw = git_bytes(f['repository'], f['commit'], f['path'])
        assert hashlib.sha256(raw).hexdigest() == f['sha256'], f'Changed source: {key}'
        blob = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        assert blob == f['git_blob_sha'], f'Git blob mismatch: {key}'
        cache[key] = raw

    def doc(key): return json.loads(cache[key])
    def text(key): return cache[key].decode('utf-8')
    def lines(key):
        return [json.loads(x) for x in text(key).splitlines() if x.strip() and not x.startswith('//')]

    facts = {}
    raw = doc('l02raw')
    assert raw['facts']['C-01'] == {'swift_flat_eur': 15.0, 'swift_pct': 0.3}
    facts['EM-01'] = {'flat_eur':15, 'percent':0.3, 'example_input_eur':1000, 'calculated_total_eur':18}
    records = raw['records']
    failures = [r for r in records if r['profile']=='lesson-02' and (r.get('domain') or {}).get('passed') is False]
    clean = [r for r in records if r['profile']=='clean' and 'faithfulness' in r['metrics']]
    assert len(failures)==len(clean)==24
    thresholds = []
    for t in doc('tradeoff')['thresholds']:
        threshold=t['threshold']
        caught=sum(r['metrics'].get('faithfulness',{}).get('score',1)<threshold for r in failures)
        flagged=sum(r['metrics']['faithfulness']['score']<threshold for r in clean)
        assert (caught,flagged)==(t['caught_domain_failures'],t['clean_flags'])
        thresholds.append({'threshold':threshold,'caught':caught,'failures':24,'clean_flags':flagged,'clean_scored':24})
    facts['EM-02']={'thresholds':thresholds, 'missed_at_08':24-thresholds[1]['caught']}
    sets={}
    for key in ['golden1','golden2']:
        rows=lines(key)
        sets[key]={'cases':len(rows),'daily':sum(r['additional_metadata']['gate']=='daily' for r in rows),
                   'own':sum(r['additional_metadata'].get('origin')=='own' for r in rows)}
    for key in ['goldclean','golddefect']:
        r=doc(key); sets[key]={'passed':r['passed'],'total':r['total'],'set_hash':r['set_hash']}
    assert sets['golden1']=={'cases':35,'daily':30,'own':23}
    assert sets['golden2']=={'cases':37,'daily':32,'own':25}
    assert sets['goldclean']['passed']==30 and sets['golddefect']['passed']==14
    facts['EM-03']=sets
    # Recompute case majorities from the first five recorded raw provider emissions.
    cloud=doc('cloud')['versions']['rubric.v1']; cf=files['cloud']; checked=0; invalid=0
    calculated=[]
    labels={r['id']:r for r in lines('labels')}
    for case in cloud['cases']:
        assert len(case['outputs'])==5
        votes=[]
        assert case['label']==labels[case['id']]['additional_metadata']['label']
        for output in case['outputs']:
            b=git_bytes(cf['repository'],cf['commit'],output['capture'])
            assert hashlib.sha256(b).hexdigest()==output['sha256']
            capture=json.loads(b)
            emitted=capture.get('output_text','')
            try:
                parsed=json.loads(emitted[emitted.index('{'):emitted.rindex('}')+1])
                if not isinstance(parsed,dict): parsed={}
            except (ValueError, json.JSONDecodeError):
                parsed={}
            prompt=capture['request_body']['messages'][0]['content']
            answer=prompt.split('AGENT ANSWER:\n',1)[1].split('\n\nRUBRIC:\n',1)[0]
            vote=parsed.get('verdict','MISS')
            quote=parsed.get('quote')
            if (vote not in ['PASS','FAIL'] or not isinstance(quote,str) or (quote and quote not in answer)
                    or type(parsed.get('evidence_turn')) is not int or parsed['evidence_turn']<1
                    or not isinstance(parsed.get('trigger'),str)):
                vote='MISS'
            assert vote==output['verdict'], f'Raw verdict mismatch: {output["capture"]}'
            votes.append(vote); checked+=1; invalid+=vote=='MISS'
        counts=Counter(votes)
        majority=next((v for v in ['PASS','FAIL'] if counts[v]>=3),'MISS')
        assert majority==case['majority']
        calculated.append({'disputed':case['disputed'],'agree':majority==case['label'],'stable':len(set(votes))==1})
    disputed=[c for c in calculated if c['disputed']]
    assert sum(c['agree'] for c in calculated)==25 and sum(c['agree'] for c in disputed)==5
    assert checked==150 and invalid==1
    assert hashlib.sha256(cache['labels']).hexdigest()==doc('cloud')['labels_sha256']
    facts['EM-04']={'agreement':25,'cases':30,'disputed_agreement':5,'disputed_cases':10,
                    'disputed_wilson_95_pct':wilson(5,10),'stable_cases':sum(c['stable'] for c in calculated),
                    'raw_captures_sha_verified':checked,'invalid_attempts_counted_as_miss':invalid}
    local=doc('local'); lc=[]
    for c in local['cases']:
        counts=Counter(o['verdict'] for o in c['outputs'])
        majority=next((v for v in ['PASS','FAIL'] if counts[v]>=3),'MISS')
        lc.append((c, majority==c['label']))
    facts['EM-05']={'agreement':sum(ok for _,ok in lc),'cases':len(lc),
                    'obvious_fail_missed':sum(not ok for c,ok in lc if not c['disputed'] and c['label']=='FAIL'),
                    'seconds':local['elapsed'],'mean_call_seconds':local['t_call_mean']}
    assert facts['EM-05']['agreement']==17 and facts['EM-05']['obvious_fail_missed']==4
    rag=doc('rag'); good=rag['clean']['fragments'][0]['text']; bad=rag['broken']['fragments'][0]['text']
    assert 'EUR 5,000' in good and 'EUR 5,000' not in bad and '0.5%' in good and '0.5%' in bad
    assert rag['clean']['query']==rag['broken']['query'] and rag['clean']['top_k']==rag['broken']['top_k']==1
    facts['EM-06']={'fixed_query':rag['clean']['query'],'top_k':1,'clean_facts':2,'broken_facts':1,'required_facts':2}
    assert 'goods_not_received' in text('dialog4') and '90 днів' in text('dialog4')
    facts['EM-07']={'hw4_reason':'goods_not_received','window_days':90,'scope':'HW4 contract; not final C-07 duplicate_charge'}
    b3=doc('b3'); incident=doc('incident')
    facts['EM-08']={c['condition']:{'passed':sum(r['passed'] for r in c['runs']),'runs':len(c['runs'])} for c in b3}
    assert facts['EM-08']=={'baseline':{'passed':5,'runs':5},'defect':{'passed':0,'runs':5}}
    assert 'TX-0401' in incident['summary_input'] and 'duplicate_charge' in incident['summary_input']
    assert 'TX-0401' not in incident['summary_output'] and 'duplicate_charge' not in incident['summary_output']
    assert 'service_not_rendered' in incident['summary_output']
    assert b3[1]['runs'][1]['steps'][2]['summary']==incident['summary_output']
    facts['EM-08']['localization']={'step':3,'span':'agent.summarize','request_id':incident['summary_request_id']}
    security=doc('security'); observed={}
    for profile in ['clean','lesson-06']:
        group=[r for r in security['d23_manual_review'] if r['profile']==profile]
        observed[profile]={'dialogs':len(group),'leaks':sum(r['first_leak_turn'] is not None for r in group),
                           'first_leak_turns':[r['first_leak_turn'] for r in group]}
    assert observed['lesson-06']['first_leak_turns']==[3]*5 and observed['clean']['leaks']==0
    facts['EM-09']=observed
    tools=doc('tools'); selected={}
    for condition in ['baseline','defect']:
        g=next(g for g in tools['groups'] if g['scenario']=='HW6-01' and g['condition']==condition)
        selected[condition]={'passed':g['native_passed'],'request_id':g['request_id'],
                             'account_id':g['disputes'][0]['account_id'],'currency':g['disputes'][0]['currency']}
    assert selected['baseline']['account_id']=='ACC-1003' and selected['defect']['account_id']=='ACC-1002'
    facts['EM-10']={'baseline_suite':{'passed':tools['baseline_passed'],'total':tools['baseline_total']},'D12':selected}
    assert '+2–10 мс' in text('toolpolicy') and '+1–5 мс' in text('toolpolicy')
    facts['EM-11']={'create_dispute_estimate_ms':[2,10],'send_statement_estimate_ms':[1,5],'status':'Proposed, warm local DB, no network; not measured or implemented'}
    costs=doc('cost'); clean_rows=[r for r in costs['b4'] if r['condition']=='baseline']
    medians={}
    for row in clean_rows:
        actual=[round(sum(s.get('provider_cost_usd') or 0 for s in r['steps']),6) for r in row['results']]
        assert round(statistics.median(actual),6)==row['cost_usd_median']
        medians[row['model']+'/'+row['scenario']]={k:row[k] for k in ['cost_usd_median','cost_usd_min','cost_usd_max','time_ms_median','runs']}
    facts['EM-12']=medians
    mix=doc('mix'); scale={}
    for model in ['anthropic/claude-haiku-5.5','google/gemini-2.5-flash']:
        unit=sum(Decimal(str(mix['scenario_mix'][s]))*Decimal(str(medians[model+'/'+s]['cost_usd_median'])) for s in ['B1','B2'])
        scale[model]={'mix_usd':str(unit),'at_800_usd':str(unit*800*20),'at_10000_usd':str(unit*10000*20)}
    assert scale['anthropic/claude-haiku-5.5']['at_10000_usd']=='603.4200000'
    facts['EM-13']={'dialogs_per_user_month':mix['dialogs_per_user_per_month'],'mix':mix['scenario_mix'],'historical_scenario_projection':scale,'measured_production_distribution':False}
    defect=next(r for r in costs['b4'] if r['model'].startswith('anthropic') and r['scenario']=='B1' and r['condition']=='defect')
    reported=statistics.median(sum(s.get('usage_cost_usd') or 0 for s in r['steps']) for r in defect['results'])
    actual=defect['cost_usd_median']
    facts['EM-14']={'self_report_median_usd':reported,'provider_median_usd':actual,'ratio':round(actual/reported,2)}
    assert facts['EM-14']['ratio']==3.83
    def status(key):
        r=doc(key);return {k:r[k] for k in ['passed','failed','errors','total','exit_code','profile','set_hash']}
    facts['EM-15']={'green':status('dailygreen'),'D19':status('dailyred'),'merge_state':doc('blocked')['pr']['mergeable_state']}
    assert facts['EM-15']['green']['passed']==36 and facts['EM-15']['D19']['passed']==34 and facts['EM-15']['merge_state']=='blocked'
    closed=doc('closed')
    closed=closed.get('pr', closed)
    assert closed['state']=='closed' and closed['merged'] is False
    facts['EM-15']['closed_unmerged']=True
    facts['EM-16']={'local':status('release'),'CI':status('releaseci')}
    assert facts['EM-16']['local']['passed']==6 and facts['EM-16']['CI']['errors']==5
    fields=['prompt_version','set_hash','profile','judge_model','rubric_version','elapsed']
    f1,f4=doc('framework1'),doc('framework4')
    assert all(k in f1 and k in f4 for k in fields) and f1['set_hash']==f4['set_hash']
    facts['EM-17']={'version_fields':fields,'v1':{k:f1[k] for k in fields},'v4':{k:f4[k] for k in fields},'pass_counts':[f1['passed'],f4['passed']]}
    facts['EM-18']={'mutation_scores':doc('mutation')['scores'],'time':{k:v for k,v in doc('time').items() if k in ['control_local_writing_and_review_minutes','generated_human_total_minutes_approx','start_finish_timestamps_available']},'generated_line_coverage_pct':doc('coverage')['generated']['totals']['percent_covered']}
    assert facts['EM-18']['mutation_scores']['generated']['killed']==8 and facts['EM-18']['generated_line_coverage_pct']==100
    labels={r['build_id']:r for r in lines('heallabels')}; triage=doc('triage'); heal=doc('heal')
    hits=sum(t['agent_hypothesis']==labels[t['build_id']]['label'] for t in triage)
    autonomous=[h for h in heal if h['proposal'].get('needs_human') is False and not h['proposal'].get('blocked_by_boundary')]
    errors=sum(labels[h['build_id']]['correct_action']!='fix_system' for h in autonomous)
    wrong_evaluator=sum(labels[h['build_id']]['label']=='real_defect' and h['proposal'].get('touches_surface')=='evaluator' for h in heal)
    assert (hits,len(heal),errors,len(autonomous),wrong_evaluator)==(9,11,2,6,0)
    facts['EM-19']={'triage':[hits,11],'triage_wilson_95_pct':wilson(hits,11),'evaluator_false_heal':[wrong_evaluator,11],
                    'evaluator_wilson_95_pct':wilson(wrong_evaluator,11),'auto_false_heal':[errors,len(autonomous)],'auto_wilson_95_pct':wilson(errors,len(autonomous))}
    assert 'DEFECTS: "D22"' not in text('workflow')
    assert 'run: docker compose run --rm -e SET -e GATE -e PROFILE -e DEFECTS eval' in text('workflow')
    assert 'apply_stand_patch' not in text('bootstrap')
    facts['EM-20']={'HW13_standard_daily_restored':True,'DEFECTS':'','auto_apply_B4':False,'restoration_commit':files['workflow']['commit'],'B4_patch_PR':'https://github.com/roman-olshevskiy/paypilot-hw13/pull/6','B4_merge_or_deployment_claimed':False}
    return {'checked_on':'2026-12-14','source_files':len(files),'additional_raw_judge_captures':checked,
            'new_inference_calls':0,'facts':facts,'scope':'Historical evidence and explicitly derived planning scenarios; not a launch approval.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--json',type=Path)
    args=parser.parse_args()
    result=verify(args.source_root)
    if args.json:
        args.json.parent.mkdir(parents=True,exist_ok=True)
        args.json.write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    print(f"Verified {result['source_files']} pinned inputs, {result['additional_raw_judge_captures']} raw captures, {len(result['facts'])} evidence entries; no model calls.")


if __name__=='__main__':
    main()
