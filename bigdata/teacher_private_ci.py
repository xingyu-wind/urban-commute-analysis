"""Ephemeral encrypted-secret transport for private normalized traffic numerics.

No source TSV is written to Git or public artifacts. Unique temporary repository
secrets are deleted after completion. Only aggregated exports and SHA/count proofs
leave the runner. Never print or persist secret values or authentication tokens.
"""
import argparse
import base64
import datetime
import gzip
import json
import os
from pathlib import Path
import sys
import time

from teacher_ci import GitHub,ROOT,IMAGE,REPO

def private_workflow(names,rows):
    variables='\n'.join('          CHUNK_'+str(i)+': ${{ secrets.'+name+' }}' for i,name in enumerate(names))
    return f'''name: Teacher private-input real HDFS Hive evidence
on:
  push:
    branches: ['codex/teacher-hive-private-*']
permissions:
  contents: read
jobs:
  real-private-hive:
    runs-on: ubuntu-24.04
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09
        with:
          persist-credentials: false
      - name: Receive private numeric traffic input without logging rows
        env:
{variables}
        run: |
          python3 - <<'PY'
          import base64,gzip,hashlib,json,os,pathlib
          p=pathlib.Path('bigdata/evidence-input')
          content=gzip.decompress(base64.b64decode(''.join(os.environ['CHUNK_'+str(i)] for i in range({len(names)}))))
          d=json.loads((p/'manifest.json').read_text())
          assert hashlib.sha256(content).hexdigest()==d['sourceTsvSha256']
          assert content.count(b'\\n')=={rows}
          (p/'source.tsv').write_bytes(content)
          print('Private numeric input SHA and row count verified; source rows withheld')
          PY
      - name: Execute actual isolated HDFS and Hive
        run: |
          mkdir -p evidence/hive
          docker pull '{IMAGE}'
          docker image inspect '{IMAGE}' > evidence/hive/image-inspect.json
          docker run --rm --user 0:0 --entrypoint bash -e TEACHER_RUN_MODE=ci-container -v "$PWD:/source:ro" -v "$PWD/bigdata/evidence-input:/bundle:ro" -v "$PWD/evidence/hive:/evidence" '{IMAGE}' /source/bigdata/runner/teacher-hive.sh
      - name: Independent source-row reconciliation
        run: python3 bigdata/teacher_warehouse.py reconcile --bundle bigdata/evidence-input --evidence evidence/hive
      - name: Persist only roundtrip SHA and remove private row files
        if: always()
        run: |
          python3 - <<'PY'
          import hashlib,json,pathlib
          p=pathlib.Path('evidence/hive/download.tsv')
          if p.exists():
              proof={{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':p.read_bytes().count(b'\\n'),'scope':'actual HDFS get; source rows excluded from artifact'}}
              pathlib.Path('evidence/hive/hdfs-roundtrip.json').write_text(json.dumps(proof,indent=2))
              p.unlink()
          pathlib.Path('bigdata/evidence-input/source.tsv').unlink(missing_ok=True)
          PY
      - name: Preserve aggregate execution evidence
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02
        with:
          name: teacher-private-hive-${{{{ github.run_id }}}}
          path: |
            evidence/hive/runtime.log
            evidence/hive/image-inspect.json
            evidence/hive/reconciliation.json
            evidence/hive/hdfs-roundtrip.json
            evidence/hive/daily.tsv
            evidence/hive/weekday.tsv
            evidence/hive/hour.tsv
            evidence/hive/road_length.tsv
          retention-days: 14
'''

def submit(bundle,output):
    sys.path.insert(0,str(ROOT/'data/private/teacher-tools/python-libs'))
    from nacl.public import PublicKey,SealedBox
    bundle=Path(bundle);output=Path(output);gh=GitHub();meta=json.loads((bundle/'manifest.json').read_text(encoding='utf-8'))
    if not meta.get('privateTransport') or meta['inputRows']!=16031:raise ValueError('Expected explicit frozen teacher+Chicago private bundle')
    encoded=base64.b64encode(gzip.compress((bundle/'source.tsv').read_bytes(),mtime=0)).decode()
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S');chunks=[encoded[i:i+36000] for i in range(0,len(encoded),36000)]
    names=['TEACHER_HIVE_'+stamp+'_'+str(i) for i in range(len(chunks))]
    key=gh.api('/actions/secrets/public-key');box=SealedBox(PublicKey(base64.b64decode(key['key'])))
    saved=[]
    try:
        for name,value in zip(names,chunks):
            encrypted=base64.b64encode(box.encrypt(value.encode())).decode()
            gh.api('/actions/secrets/'+name,dict(encrypted_value=encrypted,key_id=key['key_id']),method='PUT');saved.append(name)
        repo=gh.api('');base=gh.api('/git/ref/heads/'+repo['default_branch'])['object']['sha'];commit=gh.api('/git/commits/'+base)
        files={
            'bigdata/runner/teacher-hive.sh':(ROOT/'bigdata/runner/teacher-hive.sh').read_text(encoding='utf-8'),
            'bigdata/sql/teacher-reproduction.hql':(ROOT/'bigdata/sql/teacher-reproduction.hql').read_text(encoding='utf-8'),
            'bigdata/teacher_warehouse.py':(ROOT/'bigdata/teacher_warehouse.py').read_text(encoding='utf-8'),
            'bigdata/evidence-input/manifest.json':(bundle/'manifest.json').read_text(encoding='utf-8'),
            '.github/workflows/teacher-hive-private.yml':private_workflow(names,meta['inputRows'])}
        tree=gh.api('/git/trees',dict(base_tree=commit['tree']['sha'],tree=[dict(path=path,mode='100644',type='blob',content=content) for path,content in files.items()]))
        created=gh.api('/git/commits',dict(message='Run isolated Hive on secret-transported normalized traffic numerics',tree=tree['sha'],parents=[base]))
        branch='codex/teacher-hive-private-'+stamp
        gh.api('/git/refs',dict(ref='refs/heads/'+branch,sha=created['sha']))
    except Exception:
        for name in saved:
            try:gh.api('/actions/secrets/'+name,method='DELETE')
            except Exception:pass
        raise
    result=dict(repository=REPO,branch=branch,commit=created['sha'],files=list(files),temporarySecretNames=names,sourceRowsInGit=False,
        parentNormalizedSha256=meta['parentNormalizedSha256'],sourceTsvSha256=meta['sourceTsvSha256'],inputRows=meta['inputRows'],
        status='SUBMITTED',url='https://github.com/'+REPO+'/tree/'+branch)
    output.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='temporarySecretNames'}));return result

def cleanup(submission,output):
    meta=json.loads(Path(submission).read_text(encoding='utf-8'));gh=GitHub();deleted=[]
    for name in meta['temporarySecretNames']:
        gh.api('/actions/secrets/'+name,method='DELETE');deleted.append(name)
    remaining={r['name'] for r in gh.api('/actions/secrets?per_page=100')['secrets']}
    if set(deleted)&remaining:raise ValueError('Temporary secret cleanup incomplete')
    result=dict(passed=True,commit=meta['commit'],removedSecrets=len(deleted),sourceRowsInGit=False,secretValuesRecorded=False)
    Path(output).write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result));return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bundle',type=Path);p.add_argument('--cleanup',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.cleanup:cleanup(a.cleanup,a.output)
    elif a.bundle:submit(a.bundle,a.output)
    else:p.error('--bundle or --cleanup required')
if __name__=='__main__':main()
