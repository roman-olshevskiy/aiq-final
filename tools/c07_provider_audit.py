"""Isolated final launcher: audit Anthropic HTTP; disable provider auto-retries."""
import json
import os
from pathlib import Path
import httpx
import uvicorn
from tools.c07_budget import AuditMeter
from app.agent.providers.anthropic_provider import AnthropicProvider


def main():
    root=Path('/final')
    pricing=json.loads((root/'protocols/c07-pricing.json').read_text())
    meter=AuditMeter(root/'control',pricing,[os.environ.get('ANTHROPIC_API_KEY'),os.environ.get('LANGFUSE_SECRET_KEY')])
    original=httpx.post
    def audited_post(url,**kwargs):return meter.post(original,url,**kwargs)
    httpx.post=audited_post
    AnthropicProvider.attempts=1
    uvicorn.run('app.main:app',host='0.0.0.0',port=8000,log_level='info')


if __name__=='__main__':main()
