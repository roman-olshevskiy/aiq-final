"""Cost accounting for direct Anthropic; every HTTP attempt is retained."""
from decimal import Decimal
import json
from pathlib import Path
import threading


def usage_cost(usage, pricing):
    required=('input_tokens','output_tokens')
    if not isinstance(usage,dict) or any(type(usage.get(k)) is not int or usage[k]<0 for k in required):
        raise ValueError('Missing/invalid provider usage')
    fresh=usage['input_tokens']; output=usage['output_tokens']
    read=usage.get('cache_read_input_tokens',0); written=usage.get('cache_creation_input_tokens',0)
    if any(type(v) is not int or v<0 for v in (read,written)):
        raise ValueError('Invalid cache usage')
    rate=pricing['long_per_million_usd' if fresh+read+written>pricing['prompt_threshold_tokens'] else 'standard_per_million_usd']
    buckets=usage.get('cache_creation') or {}
    hour=buckets.get('ephemeral_1h_input_tokens',0); minute=buckets.get('ephemeral_5m_input_tokens',written-hour)
    if any(type(v) is not int or v<0 for v in (hour,minute)) or hour+minute!=written:
        raise ValueError('Cache bucket mismatch')
    return float((Decimal(fresh)*Decimal(str(rate['input']))+Decimal(output)*Decimal(str(rate['output']))+
        Decimal(read)*Decimal(str(rate['cache_read']))+Decimal(minute)*Decimal(str(rate['cache_write_5m']))+
        Decimal(hour)*Decimal(str(rate['cache_write_1h'])))/Decimal(1000000))


class AuditMeter:
    def __init__(self,folder,pricing,secrets=()):
        self.folder=Path(folder);self.pricing=pricing;self.secrets=[s for s in secrets if s];self.lock=threading.Lock()
    def records(self):
        path=self.folder/'provider.jsonl'
        return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()] if path.exists() else []
    def spent(self):
        return sum(Decimal(str(r['accounted_usd'])) for r in self.records())
    def post(self,post,url,**kwargs):
        if url!='https://api.anthropic.com/v1/messages':
            return post(url,**kwargs)
        with self.lock:
            authority=self.folder/'authorization.json'
            if not authority.exists():raise PermissionError('Final provider is disarmed; authorization required')
            auth=json.loads(authority.read_text(encoding='utf-8'))
            if auth.get('paid_authorized') is not True:raise PermissionError('Final paid run is not authorized')
            maximum=Decimal(str(auth.get('maximum_usd',0)))
            if not maximum.is_finite() or maximum<=0:raise ValueError('Invalid authorized budget')
            old=self.records()
            if any(r.get('uncertain') for r in old):raise PermissionError('Unknown prior provider charge; stop and reconcile')
            payload=kwargs.get('json')
            if not isinstance(payload,dict) or payload.get('model')!=self.pricing['model']:
                raise ValueError('Unapproved model payload')
            if type(payload.get('max_tokens')) is not int or not 0<payload['max_tokens']<=self.pricing['max_output_tokens']:
                raise ValueError('Unapproved output budget')
            if len(json.dumps(payload,ensure_ascii=False).encode())>self.pricing['max_request_json_bytes']:
                raise ValueError('Prompt exceeds reviewed request byte bound')
            reserve=Decimal(str(self.pricing['per_http_reservation_usd']))
            if self.spent()+reserve>maximum:
                raise PermissionError('Final budget does not cover next provider reservation')
            self.folder.mkdir(parents=True,exist_ok=True)
            pending=self.folder/'provider-pending.json'
            if pending.exists():raise PermissionError('Unresolved interrupted provider request; do not retry')
            event={'index':len(old)+1,'url':url,'request':payload,'reserved_usd':float(reserve)}
            self._write(pending,event)
            response=None
            try:
                response=post(url,**kwargs)
                event['http_status']=response.status_code
                try:event['response']=response.json()
                except ValueError:event['response_text']=response.text
                if response.status_code>=400:
                    raise RuntimeError(f'Provider HTTP {response.status_code}; no retry')
                actual_model=event.get('response',{}).get('model')
                if not isinstance(actual_model,str) or not actual_model.startswith(self.pricing['model']):
                    raise ValueError('Unexpected provider response model; charge is unverified')
                event['request_id']=response.headers.get('request-id')
                event['cost_usd']=usage_cost(event.get('response',{}).get('usage'),self.pricing)
                event['accounted_usd']=event['cost_usd'];event['uncertain']=False
                return response
            except Exception as exc:
                event['error']=f'{type(exc).__name__}: {exc}'
                event['accounted_usd']=float(reserve);event['uncertain']=True
                raise
            finally:
                raw=self._safe(event)
                with (self.folder/'provider.jsonl').open('a',encoding='utf-8') as stream:
                    stream.write(json.dumps(raw,ensure_ascii=False)+'\n')
                pending.unlink(missing_ok=True)
    def _safe(self,data):
        raw=json.dumps(data,ensure_ascii=False)
        for secret in self.secrets:raw=raw.replace(secret,'[REDACTED]')
        return json.loads(raw)
    def _write(self,path,data):
        path.write_bytes((json.dumps(self._safe(data),ensure_ascii=False,indent=2)+'\n').encode())
