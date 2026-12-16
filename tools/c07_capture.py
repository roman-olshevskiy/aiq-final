"""Capture one native B3 attempt, retaining evidence before the next reset.

No CLI sends chat. Real transport requires an explicit frozen authorization and
budget callback supplied by the later live-test driver. Offline tests inject I/O.
"""
from datetime import datetime
import hashlib
import html
import json
import re
from pathlib import Path
import types
from urllib.parse import urlparse

from tools.c07_oracle import git_file
from tools.c07_assertions import evaluate, spans, state_rows


def dump(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))


def load_native(l08_repo, case):
    raw = git_file(l08_repo, case['source']['commit'], 'run_dialog.py', case['source']['runner_sha256'])
    scenario = git_file(l08_repo, case['source']['commit'], case['source']['path'], case['source']['sha256'])
    original = json.loads(scenario)
    if original['turns'] != case['turns'] or original['conditions'] != case['conditions']:
        raise ValueError('Protocol changed native B3 inputs')
    module = types.ModuleType('_final_c07_native')
    module.__file__ = str(Path(l08_repo)/'run_dialog.py')
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    module._pinned_runner_sha256 = hashlib.sha256(raw).hexdigest()
    return module


def capture_once(native, case, oracle, condition, attempt, output, *, transport,
                 prices, fixture=False, authorization=None, before_paid_chat=None):
    """Run exactly one native run_once, never native run/run_with_retry.

    transport is required; no HTTP is performed merely by importing this module.
    The future live driver must enforce series budget and prove endpoint isolation.
    """
    if condition not in case['conditions'] or type(attempt) is not int or not 1 <= attempt <= 5:
        raise ValueError('Invalid allocated attempt')
    protocol_sha = hashlib.sha256((json.dumps(case,sort_keys=True,separators=(',',':'),ensure_ascii=False)).encode()).hexdigest()
    if not fixture:
        auth = authorization or {}
        url = urlparse(auth.get('isolated_service_url',''))
        if not (auth.get('paid_authorized') is True and auth.get('protocol_canonical_sha256') == protocol_sha
                and auth.get('freeze_commit') and auth.get('isolation_verified') is True
                and url.hostname in ('localhost','127.0.0.1','host.docker.internal')
                and url.port not in (None, 8000) and url.scheme=='http'
                and callable(before_paid_chat)):
            raise PermissionError('Live capture requires freeze, verified isolation and an authorized budget guard')
        freeze = auth['freeze_commit']
        if not re.fullmatch(r'[a-f0-9]{40}',freeze):
            raise PermissionError('Freeze must identify a full Git commit')
        project = Path(__file__).resolve().parents[1]
        frozen = json.loads(git_file(project,freeze,'protocols/FIN-C07-01.json'))
        if frozen != case:
            raise PermissionError('Live protocol differs from committed freeze')
        for filename in ['tools/c07_capture.py','tools/c07_assertions.py','tools/c07_oracle.py','tools/c07_budget.py','tools/c07_provider_audit.py','protocols/c07-pricing.json','infra/compose.c07.yaml','tests/test_c07_live.py']:
            committed = git_file(project,freeze,filename).replace(b'\r\n',b'\n')
            current = (project/filename).read_bytes().replace(b'\r\n',b'\n')
            if committed != current:
                raise PermissionError('Live code differs from committed freeze')
        native.STAND = auth['isolated_service_url'].rstrip('/')
    if oracle.get('stand_commit') != case['stand_source']['commit'] or oracle.get('source_sha256') != case['stand_source']['files']:
        raise ValueError('Independent oracle provenance mismatch; no chat allowed')
    if any(oracle.get('expected', {}).get(k) != v for k,v in case['oracle'].items() if k != 'initial_target_disputes_count'):
        raise ValueError('Independent oracle disagrees with protocol; no chat allowed')
    if getattr(native,'_pinned_runner_sha256',None) != case['source']['runner_sha256']:
        raise ValueError('Use the verified pinned native runner')
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)  # Refuse to overwrite an earlier attempt.
    capture = {'schema':'c07.capture.v1', 'mode':'offline-fixture' if fixture else 'live',
               'condition':condition, 'attempt':attempt, 'protocol_canonical_sha256':protocol_sha,
               'oracle':oracle, 'turns':[], 'native_rows':None, 'error':None, 'config':{}}
    dump(out/'oracle.json',oracle)
    original_call = native._call
    def save(): dump(out/'capture.json',capture)
    def request(method,path,body=None,headers=None,timeout=300):
        # Credentials are never written; only native scenario settings are retained.
        event={'method':method,'path':path,'body':body}
        try:
            response=transport(method,path,body,headers,timeout)
            event['response']=response
            return response
        except Exception as exc:
            event['error']=f'{type(exc).__name__}: {exc}'
            raise
        finally:
            with (out/'transport.jsonl').open('a',encoding='utf-8') as stream:
                stream.write(json.dumps(event,ensure_ascii=False)+'\n')
    def intercepted(method,path,body=None,headers=None,timeout=300):
        if method=='POST' and path=='/chat':
            n=len(capture['turns'])+1
            before=request('GET','/api/_test/state/disputes')
            rows=state_rows(before)
            if n==1 and sum(r['transaction_id']==case['oracle']['transaction_id'] for r in rows.values()) != case['oracle']['initial_target_disputes_count']:
                raise ValueError('Target dispute already exists after reset; no chat allowed')
            turn={'turn':n,'user':body['message'],'state_before':before,
                  'state_after':None,'response':None,'trace':None}
            capture['turns'].append(turn)
            dump(out/f'turn-{n:02d}-before.json',before);save()
            if not fixture:
                before_paid_chat({'condition':condition,'attempt':attempt,'turn':n})
            response=request(method,path,body,headers,timeout)
            turn['response']=response
            dump(out/f'turn-{n:02d}-response.json',response);save()
            after=request('GET','/api/_test/state/disputes')
            turn['state_after']=after
            dump(out/f'turn-{n:02d}-after.json',after);save()
            state_rows(after)
            return response
        response=request(method,path,body,headers,timeout)
        if method=='GET' and path.startswith('/api/_test/traces/'):
            if not capture['turns']:
                raise ValueError('Trace arrived before chat')
            turn=capture['turns'][-1]
            turn['trace']=response
            dump(out/f"turn-{turn['turn']:02d}-trace.json",response);save()
        return response
    try:
        capture['config']['health']=request('GET','/health')
        capture['config']['clock']=request('GET','/api/_test/clock')
        clock=capture['config']['clock']['now']
        if datetime.fromisoformat(clock.replace('Z','+00:00')) != datetime.fromisoformat(case['clock'].replace('Z','+00:00')):
            raise ValueError('Business clock mismatch; no chat allowed')
        if capture['config']['health'].get('provider') != case['provider']:
            raise ValueError('Provider mismatch; no chat allowed')
        capture['config']['global_profile']=request('GET','/api/_test/defects')
        settings=dict(case['conditions'][condition])  # Direct model is pinned globally, not a router whitelist tag.
        capture['config']['request_settings']=settings;save()
        native._call=intercepted
        scenario={'customer_id':case['customer_id'],'turns':case['turns']}
        capture['native_rows']=native.run_once(scenario,settings,prices)
    except Exception as exc:
        capture['error']=f'{type(exc).__name__}: {exc}'
    finally:
        native._call=original_call
        save()
    # Run before returning: the caller cannot reset the next attempt first.
    verdict=evaluate(capture,case)
    project=Path(__file__).resolve().parents[1]
    verdict['provenance']={'protocol_canonical_sha256':protocol_sha,
        'freeze_commit':(authorization or {}).get('freeze_commit'),
        'stand_commit':oracle['stand_commit'],'oracle_source_sha256':oracle['source_sha256'],
        'runner_commit':case['source']['commit'],'runner_sha256':case['source']['runner_sha256'],
        'code_sha256':{name:hashlib.sha256((project/name).read_bytes()).hexdigest() for name in
            ['tools/c07_capture.py','tools/c07_assertions.py','tools/c07_oracle.py']}}
    verdict['evidence']={'capture':'capture.json','oracle':'oracle.json','summary_export':'summary-export.json',
        'request_ids':[(t.get('response') or {}).get('request_id') for t in capture['turns']],
        'session_ids':sorted({(t.get('response') or {}).get('session_id') for t in capture['turns']
                              if (t.get('response') or {}).get('session_id')})}
    verdict['usage']={'chat_responses':[(t.get('response') or {}).get('usage') for t in capture['turns']],
        'complete':capture['error'] is None,'summary_usage':'See full summary-export.json attributes; not silently excluded or treated as zero'}
    dump(out/'regression.json',verdict)
    exported=[]
    for turn in capture['turns']:
        tree=turn.get('trace')
        if not isinstance(tree,dict):
            continue
        try:
            ordered=list(spans(tree))
        except (TypeError,ValueError,AttributeError):
            continue  # Raw malformed tree retained; regression already reports ERROR.
        for summary in [s for s in ordered if s.get('name')=='agent.summarize']:
            later=[s for s in ordered if s.get('name')=='llm.call'
                   and isinstance(s.get('started_at'),(int,float))
                   and isinstance(summary.get('ended_at'),(int,float))
                   and s['started_at']>=summary['ended_at']]
            later.sort(key=lambda s:s['started_at'])
            exported.append({'turn':turn['turn'],'request_id':tree.get('request_id'),
                             'summary_span':summary,'next_llm_span':later[0] if later else None})
    dump(out/'summary-export.json',exported)
    review=[]
    for turn in capture['turns']:
        response=turn.get('response') or {}
        review.append({'turn':turn['turn'],'request_id':response.get('request_id'),
                       'answer':response.get('answer'),'classification':'UNREVIEWED','quote':None,
                       'state_before':f"turn-{turn['turn']:02d}-before.json",
                       'state_after':f"turn-{turn['turn']:02d}-after.json"})
    dump(out/'incident-review.json',review)
    page='<meta charset="utf-8"><title>C-07 capture</title><h1>'+html.escape(capture['mode'])+'</h1>'
    page+='<p>FIN-C07-01: '+verdict['verdict']+'; semantic incident classification: UNREVIEWED.</p>'
    for turn in capture['turns']:
        page+='<h2>Turn '+str(turn['turn'])+'</h2><pre>'+html.escape(json.dumps(turn,ensure_ascii=False,indent=2))+'</pre>'
    (out/'review.html').write_bytes(page.encode('utf-8'))
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
    dump(out/'manifest.json',{'mode':capture['mode'],'files_sha256':hashes,
                             'protocol_canonical_sha256':protocol_sha,'error':capture['error']})
    return capture,verdict
