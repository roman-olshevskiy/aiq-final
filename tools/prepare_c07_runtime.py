"""Prepare an ignored isolated runtime from Git objects; never start a service/model."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

ROOT=Path(__file__).resolve().parents[1]


def read_env(path):
    values={}
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            key,value=line.split('=',1)
            values[key.strip()]=value.strip().strip('"').strip("'")
    return values


def prepare(stand_repo, env_source):
    case=json.loads((ROOT/'protocols/FIN-C07-01.json').read_text(encoding='utf-8'))
    runtime=ROOT/'.runtime'
    if runtime.exists():
        raise FileExistsError('Refusing to overwrite an existing runtime; inspect it before reuse')
    secrets=read_env(env_source)
    key=secrets.get('ANTHROPIC_API_KEY')
    if not key:
        raise ValueError('Missing Anthropic key; value must never be sent in chat')
    credentials={'ANTHROPIC_API_KEY':key,
        'LANGFUSE_PUBLIC_KEY':secrets.get('LANGFUSE_PUBLIC_KEY','pk-lf-paypilot-local'),
        'LANGFUSE_SECRET_KEY':secrets.get('LANGFUSE_SECRET_KEY','sk-lf-paypilot-local')}
    ref=case['stand_source']['commit']
    raw=subprocess.run(['git','-c','core.autocrlf=false','-c','core.eol=lf','-C',str(stand_repo),'archive',ref],check=True,capture_output=True).stdout
    source=runtime/'stand';source.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for member in archive.getmembers():
            target=(source/member.name).resolve()
            if not target.is_relative_to(source.resolve()) or member.issym() or member.islnk():
                raise ValueError('Unsafe archive member')
        archive.extractall(source,filter='data')
    hashes={p.relative_to(source).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in source.rglob('*') if p.is_file()}
    for path,digest in case['stand_source']['files'].items():
        if hashes[path]!=digest:
            raise ValueError('Exported source differs from pinned protocol')
    checkpoint=[]
    for name in ['paypilot-stand-shared-stand-1','paypilot-stand-shared-langfuse-web-1']:
        container=json.loads(subprocess.run(['docker','inspect',name],capture_output=True,check=True).stdout)[0]
        checkpoint.append({'name':name,'id':container['Id'],'started_at':container['State']['StartedAt'],
            'mounts':[{'name':m.get('Name'),'destination':m['Destination']} for m in container['Mounts']]})
    (runtime/'main-checkpoint.json').write_bytes((json.dumps(checkpoint,indent=2)+'\n').encode())
    private=runtime/'stand.env'
    private.write_bytes(('\n'.join(k+'='+v for k,v in credentials.items())+'\n').encode())
    proof={'stand_commit':ref,'archive_sha256':hashlib.sha256(raw).hexdigest(),
           'source_files_sha256':hashes,'keys_present':{k:bool(v) for k,v in credentials.items()},
           'project':'aiq-final-c07','service_url':'http://localhost:8020','model_authentication_checked':False}
    (runtime/'source-manifest.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('Prepared ignored .runtime/stand and private stand.env; no services or API calls started.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stand-repo',type=Path,required=True)
    parser.add_argument('--env-source',type=Path,required=True)
    args=parser.parse_args();prepare(args.stand_repo,args.env_source)
