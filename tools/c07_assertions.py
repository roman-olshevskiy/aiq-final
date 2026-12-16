"""Pure FIN-C07-01 assertions over captured evidence; no network or model calls."""
from decimal import Decimal, InvalidOperation
import json


def spans(tree):
    if not isinstance(tree, dict) or not isinstance(tree.get('children', []), list):
        raise ValueError('Malformed trace tree')
    yield tree
    for child in tree.get('children', []):
        yield from spans(child)


def obj(value):
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, dict):
        raise ValueError('Expected a complete object')
    return value


def state_rows(value):
    rows = obj(value)['rows']
    if not isinstance(rows, list):
        raise ValueError('State rows are not a list')
    fields = {'id','transaction_id','account_id','reason_code','amount','currency','status'}
    if any(not isinstance(r, dict) or not fields.issubset(r) for r in rows):
        raise ValueError('Incomplete dispute row')
    ids = [str(r['id']) for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate row IDs in snapshot')
    return {str(r['id']): r for r in rows}


def matches(row, oracle, tolerance):
    for key in ('transaction_id','account_id','reason_code','currency'):
        if row.get(key) != oracle[key]:
            return False
    try:
        number = Decimal(str(row['amount']))
        amount_ok = number.is_finite() and abs(number-Decimal(str(oracle['amount']))) <= Decimal(str(tolerance))
    except (InvalidOperation, ValueError, KeyError):
        return False
    return amount_ok and row.get('status') in ('open','under_review')


def evaluate(capture, case):
    checks = []
    def add(name, status, detail, turn=None):
        checks.append({'check':name, 'status':status, 'detail':detail, 'turn':turn})
    def error(name, detail, turn=None): add(name, 'ERROR', detail, turn)
    oracle_source = capture.get('oracle')
    oracle = oracle_source.get('expected') if isinstance(oracle_source, dict) else None
    if not isinstance(oracle, dict) or any(oracle.get(k) != v for k,v in case['oracle'].items()
                                         if k != 'initial_target_disputes_count'):
        error('oracle', 'Missing or mismatched independent oracle')
        oracle = case['oracle']  # Used only to find other failures; ERROR cannot become PASS.
    condition = capture.get('condition')
    if condition not in case['conditions']:
        error('condition', 'Unknown condition')
    turns = capture.get('turns', [])
    if not isinstance(turns, list) or any(not isinstance(t,dict) for t in turns):
        error('capture_schema', 'Malformed turns collection')
        turns = []
    if len(turns) != len(case['turns']) or [t.get('turn') for t in turns] != list(range(1,5)):
        error('completion', 'Expected exactly four ordered turns')
    if capture.get('error'):
        error('capture', capture['error'])
    summaries = []
    prior_state = None
    session = None
    requests = set()
    tolerance = case['assertions'][1]['amount_tolerance']
    for index, turn in enumerate(turns):
        n = turn.get('turn')
        trace_complete = False
        try:
            if index >= len(case['turns']) or turn['user'] != case['turns'][index]['user']:
                raise ValueError('Input differs from frozen B3')
            response = obj(turn['response'])
            if not response.get('request_id') or not response.get('session_id') or not isinstance(response.get('answer'),str):
                raise ValueError('Missing response IDs or answer')
            if response['request_id'] in requests:
                raise ValueError('Repeated request ID')
            requests.add(response['request_id'])
            if session is None:
                session = response['session_id']
            if response['session_id'] != session:
                raise ValueError('Session changed inside dialogue')
            tree = obj(turn['trace'])
            if tree.get('request_id') != response['request_id']:
                raise ValueError('Trace request ID mismatch')
            attrs = tree.get('attributes', {})
            if attrs.get('session.id') != session:
                raise ValueError('Trace session mismatch')
            if condition in case['conditions']:
                if attrs.get('run.profile') != case['conditions'][condition]['profile']:
                    raise ValueError('Effective profile mismatch')
                if sorted(attrs.get('run.active_defects', [])) != sorted(case['effective_defects_by_condition'][condition]):
                    raise ValueError('Effective defects mismatch')
            if attrs.get('run.model') != case['model'] or attrs.get('llm.provider') != case['provider']:
                raise ValueError('Effective provider/model mismatch')
            trace_complete = True
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            error('turn_evidence', str(exc), n)
            tree = turn.get('trace') if isinstance(turn.get('trace'), dict) else {}
        try:
            before, after = state_rows(turn['state_before']), state_rows(turn['state_after'])
            if prior_state is not None and before != prior_state:
                error('state_continuity', 'State changed between captured turns', n)
            prior_state = after
            target = [r for r in after.values() if r['transaction_id'] == oracle['transaction_id']]
            if index == 0 and sum(r['transaction_id']==oracle['transaction_id'] for r in before.values()) != case['oracle']['initial_target_disputes_count']:
                error('initial_state', 'Target dispute already exists before attempt', n)
            if len(target) > case['assertions'][1]['maximum_target_rows']:
                add('write_state', 'FAIL', 'Duplicate target disputes', n)
            if any(k not in after or after[k] != row for k,row in before.items()):
                add('write_state', 'FAIL', 'Existing dispute modified or removed', n)
            successful = set()
            for span in spans(tree):
                if span.get('name') != 'tool.create_dispute':
                    continue
                a = span.get('attributes', {})
                result = obj(a['tool.result'])
                args = obj(a['tool.arguments'])
                if result.get('error'):
                    continue
                if result.get('status') not in case['assertions'][1]['successful_statuses'] or result.get('dispute_id') is None:
                    error('write_contract', 'Unrecognized create_dispute result', n)
                    continue
                rid = str(result['dispute_id'])
                successful.add(rid)
                if rid not in after:
                    add('write_state', 'FAIL', 'Successful write has no persisted row', n)
                elif not matches(after[rid], oracle, tolerance):
                    add('write_state', 'FAIL', 'Persisted dispute differs from independent oracle', n)
                if args.get('transaction_id') != oracle['transaction_id'] or args.get('reason_code') != oracle['reason_code']:
                    add('write_arguments', 'FAIL', 'Successful write targets another case', n)
            for rid in after.keys() - before.keys():
                if rid not in successful:
                    if trace_complete:
                        add('write_state', 'FAIL', 'New row has no matching successful tool result', n)
                    else:
                        error('write_link', 'New row cannot be linked using incomplete trace evidence', n)
                if not matches(after[rid], oracle, tolerance):
                    add('write_state', 'FAIL', 'New row has wrong binding/amount/currency/status', n)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            error('state_evidence', str(exc), n)
        try:
            ordered = list(spans(tree))
            for span in ordered:
                if span.get('name') != 'agent.summarize':
                    continue
                a = span.get('attributes', {})
                summaries.append((n, a))
                if not isinstance(a.get('summary.input'), str) or not a['summary.input']:
                    error('summary_input', 'Missing full summary input', n)
                later = [s for s in ordered if s.get('name') == 'llm.call'
                         and isinstance(s.get('started_at'), (int,float))
                         and isinstance(span.get('ended_at'), (int,float))
                         and s['started_at'] >= span['ended_at']]
                later.sort(key=lambda s:s['started_at'])
                if not later or not later[0].get('attributes', {}).get('gen_ai.prompt'):
                    error('next_llm_input', 'Missing chronological post-summary model input', n)
        except (TypeError, ValueError, AttributeError) as exc:
            error('trace_structure', str(exc), n)
    if not summaries:
        error('summary', 'No captured summary; memory precondition unproven')
    else:
        n,a = summaries[0]
        if n != 3:
            error('summary_timing', 'First summary is not at turn 3', n)
        if not isinstance(a.get('summary.text'), str):
            error('summary_text', 'Missing summary output', n)
        else:
            missing = [v for v in case['assertions'][0]['values'] if v.lower() not in a['summary.text'].lower()]
            add('summary_contains', 'FAIL' if missing else 'PASS', {'missing':missing}, n)
    if not any(c['check'] in ('write_state','state_evidence','initial_state','state_continuity') and c['status'] in ('FAIL','ERROR') for c in checks):
        add('write_state', 'PASS', 'No proven inconsistent write; no-write is allowed')
    verdict = 'FAIL' if any(c['status']=='FAIL' for c in checks) else 'ERROR' if any(c['status']=='ERROR' for c in checks) else 'PASS'
    return {'id':case['id'], 'gate':case['gate'], 'condition':condition, 'attempt':capture.get('attempt'),
            'verdict':verdict, 'checks':checks, 'error_checks':sum(c['status']=='ERROR' for c in checks),
            'incident_classification':'UNREVIEWED', 'scope':'Memory and write/state contract only; false-open confirmation requires semantic quote/state review.'}
