"""Offline cost/scale calculation from saved provider usage and pinned Git sources."""
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import time
import argparse
from tools.c07_budget import usage_cost
from tools.c07_assertions import evaluate

ROOT=Path(__file__).resolve().parents[1]

def calculate():
    base=ROOT/'evidence/final-c07-20261216';pricing=json.loads((ROOT/'protocols/c07-pricing.json').read_text(encoding='utf-8'))
    manifest=json.loads((base/'series-manifest.json').read_text(encoding='utf-8'))
    for name,digest in manifest['files_sha256'].items():assert hashlib.sha256((base/name).read_bytes()).hexdigest()==digest,name
    case=json.loads((ROOT/'protocols/FIN-C07-01.json').read_text(encoding='utf-8'))
    totals=Counter();parts={'agent':Counter(),'summary':Counter()};costs={'agent':Decimal(0),'summary':Decimal(0)};rows=[];times=[];events_all=[]
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        capture=json.loads((folder/'capture.json').read_text(encoding='utf-8'));events=json.loads((folder/'provider-attempts.json').read_text(encoding='utf-8'));events_all+=events
        amount=Decimal(0)
        for e in events:
            assert not e['uncertain'] and e['http_status']==200 and e['response']['model']==pricing['model']
            u=e['response']['usage'];b=u.get('cache_creation') or {};one={'fresh_input':u['input_tokens'],'output':u['output_tokens'],'cache_read':u.get('cache_read_input_tokens',0),'cache_write_5m':b.get('ephemeral_5m_input_tokens',0),'cache_write_1h':b.get('ephemeral_1h_input_tokens',0)}
            assert one['cache_write_5m']+one['cache_write_1h']==u.get('cache_creation_input_tokens',0)
            kind='summary' if not e['request'].get('tools') and 'Summarize the following support conversation' in str(e['request']['system']) else 'agent'
            price=Decimal(str(usage_cost(u,pricing)));assert abs(price-Decimal(str(e['cost_usd'])))<Decimal('0.000000000001')
            amount+=price;costs[kind]+=price;totals.update(one);parts[kind].update(one);totals['http']+=1;parts[kind]['http']+=1
            assert sum(one[k] for k in ('fresh_input','cache_read','cache_write_5m','cache_write_1h'))<=pricing['prompt_threshold_tokens']
        # Timer excludes JSON reading and network: only evaluate over an already parsed capture.
        start=time.perf_counter_ns();v=evaluate(capture,case);elapsed=(time.perf_counter_ns()-start)/1e6;times.append(elapsed)
        assert v['verdict']==json.loads((folder/'regression.json').read_text(encoding='utf-8'))['verdict']
        rows.append({'slot':folder.name,'condition':capture['condition'],'cost_usd':float(amount),'chat_report_cost_usd':float(sum(Decimal(str(t['response']['usage']['cost_usd'])) for t in capture['turns'])),'chat_duration_ms':sum(t['duration_ms'] for t in capture['native_rows'])})
    assert len(events_all)==105 and sum(x['http'] for x in parts.values())==105
    total=sum(costs.values());reported=Decimal(str(json.loads((base/'series.json').read_text(encoding='utf-8'))['provider_accounted_usd']));assert abs(total-reported)<Decimal('0.000000000001')
    facts=json.loads((ROOT/'sources/verified-facts.json').read_text(encoding='utf-8'))['facts'];sources=[]
    def pinned(repo,sha,path):
        raw=subprocess.check_output(['git','-C',str(ROOT.parent/repo),'show',sha+':'+path]);sources.append({'repository':repo,'commit':sha,'path':path,'sha256':hashlib.sha256(raw).hexdigest(),'permalink':f'https://github.com/roman-olshevskiy/{repo}/blob/{sha}/{path}'})
        return json.loads(raw)
    sha='c985145cf5f8d1350e1946ac5741f870941af857'
    daily=pinned('paypilot-hw12',sha,'reports/run-20261128T221947Z.json')
    release=pinned('paypilot-hw12',sha,'reports/release/run-20261128T222311Z.json')
    judge=pinned('paypilot-hw9','faf335f253cc519453a082182acc4ad62abdd9b6','evals/reports/calibration-l09_labels-schema-20261107T160535826977Z.json')
    scale=[]
    for model in ('anthropic/claude-haiku-5.5','google/gemini-2.5-flash'):
        b1=Decimal(str(facts['EM-12'][model+'/B1']['cost_usd_median']));b2=Decimal(str(facts['EM-12'][model+'/B2']['cost_usd_median']));mix=Decimal('.3')*b1+Decimal('.7')*b2
        for count in (800,10000):scale.append({'model':model,'users':count,'dialogs_per_month_per_user':20,'mix_B1':.3,'mix_B2':.7,'usd_per_dialog':float(mix),'monthly_agent_usd':float(Decimal(count)*20*mix)})
    stats={}
    for condition in ('defect','baseline'):
        vals=[x['cost_usd'] for x in rows if x['condition']==condition]
        stats[condition]={'dialogs':len(vals),'total_usd':float(sum(Decimal(str(v)) for v in vals)),'mean_usd':statistics.mean(vals),'median_usd':statistics.median(vals),'min_usd':min(vals),'max_usd':max(vals)}
    quality={'historical':True,'daily_cases':daily['total'],'daily_agent_usd':daily['machine']['cost_usd'],'daily_elapsed_s':daily['elapsed'],'release_cases':release['total'],'release_agent_usd':release['machine']['cost_usd'],'release_elapsed_s':release['elapsed'],'release_results':{k:release[k] for k in ('passed','failed','errors')},'planned_weekly_daily_plus_release_agent_usd':float(Decimal(str(daily['machine']['cost_usd']))+Decimal(str(release['machine']['cost_usd']))),'four_weekly_bundles_agent_usd':float(4*(Decimal(str(daily['machine']['cost_usd']))+Decimal(str(release['machine']['cost_usd'])))),'seven_daily_plus_one_release_agent_usd':float(7*Decimal(str(daily['machine']['cost_usd']))+Decimal(str(release['machine']['cost_usd']))),'judge_api_usd':0,'judge_calibration_calls':150,'judge_calibration_elapsed_s':judge['elapsed'],'judge_seconds_per_call':judge['t_call_mean'],'human_and_infrastructure_usd':None,'reason':'Local judge has no API invoice; hardware, power, CI and human review not priced. Historical release was red; this is not the price of a successful release.'}
    return {'checked_on':'2026-12-16','model':pricing['model'],'pricing_source':pricing['source'],'pricing_checked_on':'2026-12-16','new_paid_calls':0,'provider_usage_cost_usd':float(total),'provider_requests':105,'tokens':dict(totals),'parts':{k:{'tokens':dict(parts[k]),'cost_usd':float(v)} for k,v in costs.items()},'chat_report_cost_usd':float(sum(Decimal(str(x['chat_report_cost_usd'])) for x in rows)),'chat_report_limitation':'Per-chat rounded estimate excludes summary calls; direct provider_cost_usd is null, not zero. No invoice value is returned by Messages.','langfuse_cost_status':'Saved observations export does not include cost fields; no independent Langfuse dollar total asserted.','condition_costs':stats,'slots':rows,'billing':json.loads((ROOT/'evidence/c07-cost/billing-reconciliation.json').read_text(encoding='utf-8')) if (ROOT/'evidence/c07-cost/billing-reconciliation.json').exists() else {'status':'pending_account_confirmation','balance_values_public':False},'historical_scale':scale,'historical_scale_scope':'October OpenRouter medians; 30% B1 + 70% B2, 20 dialogs/user/month; scenario assumptions, not measured production mix or current tariff. Excludes QC/infrastructure/human costs.','current_B3_only_sensitivity':{'users':10000,'dialogs_user_month':20,'baseline_mean_cost_usd':stats['baseline']['mean_usd'],'agent_only_monthly_usd':float(Decimal(10000)*20*Decimal(str(stats['baseline']['mean_usd']))),'scope':'All dialogs assumed four-turn B3 clean; not repricing B1/B2, not measured production, no cross-session cache guarantee.'},'quality_control':quality,'proposed_blocking_checks_ms':facts['EM-11'],'observed_FIN_evaluation_ms':{'samples':10,'python':platform.python_version(),'mean':statistics.mean(times),'median':statistics.median(times),'min':min(times),'max':max(times),'scope':'One evaluation per already parsed capture on this host, after dialogue; excludes JSON/DB/network/trace I/O and human review. Not pre-write production latency.'},'unpriced':['human_review','CI_and_host_hardware','electricity','trace_storage_and_monitoring','incident_losses','cost_of_delaying_expansion','real_production_mix','implementation_of_write_barriers'],'pinned_cost_sources':sources,'no_migration_decision_from_unmatched_runs':True}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--json',required=True);args=parser.parse_args();value=calculate();Path(args.json).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:value[k] for k in ('provider_usage_cost_usd','parts','chat_report_cost_usd','condition_costs','quality_control','observed_FIN_evaluation_ms','billing')},ensure_ascii=False))
