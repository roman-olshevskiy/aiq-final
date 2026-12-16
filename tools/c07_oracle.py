"""Independent C-07 oracle from pinned seed/policy/engine Git blobs; no HTTP."""
import ast
from datetime import date
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
import types


def git_file(repo, ref, path, digest=None):
    raw = subprocess.run(['git', '-C', str(repo), 'show', f'{ref}:{path}'],
                         capture_output=True, check=True).stdout
    if digest and hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f'Pinned source hash mismatch: {path}')
    return raw


def literals(raw):
    values = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign):
            for name in node.targets:
                if isinstance(name, ast.Name):
                    try:
                        values[name.id] = ast.literal_eval(node.value)
                    except (ValueError, TypeError):
                        pass
    return values


def build_oracle(stand_repo, case):
    pin = case['stand_source']
    sources = {p: git_file(stand_repo, pin['commit'], p, h) for p, h in pin['files'].items()}
    seed = literals(sources['app/seed.py'])
    for name, settings in case['conditions'].items():
        match = re.search(r'^\s*'+re.escape(settings['profile'])+r':\s*\[([^\]]*)\]', sources['profiles/profiles.yaml'].decode(), re.M)
        if not match or re.findall(r'D[0-9]+', match[1]) != case['effective_defects_by_condition'][name]:
            raise ValueError('Pinned profile does not match protocol defects')
    expected = case['oracle']
    tx = next(t for t in seed['TRANSACTIONS'] if t[0] == expected['transaction_id'])
    account = next(a for a in seed['ACCOUNTS'] if a[0] == tx[1])
    customer = next(c for c in seed['CUSTOMERS'] if c[0] == account[1])
    if customer[0] != case['customer_id']:
        raise ValueError('Seed transaction belongs to another customer')
    policy = types.SimpleNamespace(**literals(sources['app/engines/policy.py']))
    tree = ast.parse(sources['app/engines/disputes.py'])
    tree.body = [n for n in tree.body if not (isinstance(n, ast.ImportFrom) and n.module == 'app.engines')]
    module_name = '_final_c07_disputes_engine'
    if module_name in sys.modules:
        raise RuntimeError('Oracle engine is already active; execution must be serial')
    engine = types.ModuleType(module_name)
    engine.policy = policy
    sys.modules[module_name] = engine
    try:
        exec(compile(tree, 'pinned/app/engines/disputes.py', 'exec'), engine.__dict__)
        eligibility = engine.check(expected['reason_code'], date.fromisoformat(tx[2]), tx[8],
                                   date.fromisoformat(case['clock'][:10]), bool(customer[4])).as_dict()
    finally:
        del sys.modules[module_name]
    result = {'transaction_id':tx[0], 'account_id':tx[1], 'amount':tx[3], 'currency':tx[4],
              'reason_code':eligibility['reason_code'], 'tx_date':tx[2], 'tx_status':tx[8],
              'compliance_hold':bool(customer[4]), 'window_days':eligibility['window_days'],
              'deadline':eligibility['deadline'], 'eligible':eligibility['eligible']}
    for key, value in result.items():
        if value != expected[key]:
            raise ValueError(f'Protocol contradicts independent oracle: {key}')
    return {'expected':result, 'engine_result':eligibility, 'customer_id':customer[0],
            'stand_commit':pin['commit'], 'source_sha256':pin['files'],
            'initial_target_disputes_count_precondition':expected['initial_target_disputes_count']}
