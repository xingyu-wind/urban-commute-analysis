"""Submit a public-source-only, isolated Hive evidence run to the project GitHub CI.

Git credentials are read through the configured credential helper, kept in memory,
and never written to a job, argument, output, or evidence file. Submission creates
only a fresh codex/teacher-hive-evidence-* branch, without a PR, merge or release.
"""
import argparse
import base64
import datetime
import io
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
REPO='xingyu-wind/urban-commute-analysis'
IMAGE='apache/hive:4.1.0@sha256:b957bb0e698e560d24e162b7549d79f191d58703e92899a886618c317f6e8f30'

def credential():
    result=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,
        timeout=20,env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never'))
    values=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    if result.returncode or not values.get('password'):raise RuntimeError('GitHub credential helper is unavailable')
    return values['password']

class GitHub:
    def __init__(self):self.token=credential()
    def api(self,path,data=None,method=None):
        request=urllib.request.Request('https://api.github.com/repos/'+REPO+path,
            data=json.dumps(data).encode() if data is not None else None,method=method,
            headers={'Authorization':'Bearer '+self.token,'Accept':'application/vnd.github+json','Content-Type':'application/json','User-Agent':'urban-commute-warehouse-evidence'})
        try:
            with urllib.request.urlopen(request,timeout=60) as response:
                content=response.read();return json.loads(content) if content else None
        except urllib.error.HTTPError as e:raise RuntimeError('GitHub operation rejected, HTTP '+str(e.code)) from None
    def download(self,path):
        # Do not forward a GitHub credential to the signed artifact/log host.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        request=urllib.request.Request('https://api.github.com/repos/'+REPO+path,headers={'Authorization':'Bearer '+self.token,'Accept':'application/vnd.github+json','Cache-Control':'no-cache'})
        try:
            with urllib.request.build_opener(NoRedirect).open(request,timeout=60) as response:return response.read()
        except urllib.error.HTTPError as e:
            if e.code not in (301,302,303,307,308):raise RuntimeError('GitHub download rejected, HTTP '+str(e.code)) from None
            target=e.headers['Location']
            if not target.startswith('https://'):raise RuntimeError('Non-HTTPS artifact redirect rejected')
            with urllib.request.urlopen(urllib.request.Request(target,headers={'Cache-Control':'no-cache'}),timeout=120) as response:return response.read()

def workflow():
    return f'''name: Teacher real public-source HDFS Hive evidence
on:
  push:
    branches: ['codex/teacher-hive-evidence-*']
  workflow_dispatch:
permissions:
  contents: read
jobs:
  real-hive:
    runs-on: ubuntu-24.04
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09
        with:
          persist-credentials: false
      - name: Verify the frozen public input
        run: |
          python3 - <<'PY'
          import hashlib,json,pathlib
          p=pathlib.Path('bigdata/evidence-input')
          d=json.loads((p/'manifest.json').read_text())
          assert hashlib.sha256((p/'source.tsv').read_bytes()).hexdigest()==d['sourceTsvSha256']
          assert set(d['byDataset'])=={{'CHICAGO_DAILY','CHICAGO_HOURLY','CHICAGO_ROADS_7D'}}
          assert d['inputRows']==6678
          PY
      - name: Execute actual isolated HDFS and Hive
        run: |
          mkdir -p evidence/hive
          docker pull '{IMAGE}'
          docker image inspect '{IMAGE}' > evidence/hive/image-inspect.json
          docker run --rm --user 0:0 --entrypoint bash -e TEACHER_RUN_MODE=ci-container -v "$PWD:/source:ro" -v "$PWD/bigdata/evidence-input:/bundle:ro" -v "$PWD/evidence/hive:/evidence" '{IMAGE}' /source/bigdata/runner/teacher-hive.sh
      - name: Independent source-row reconciliation
        run: python3 bigdata/teacher_warehouse.py reconcile --bundle bigdata/evidence-input --evidence evidence/hive
      - name: Preserve raw execution evidence
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02
        with:
          name: teacher-hive-${{{{ github.run_id }}}}
          path: evidence/hive/
          retention-days: 14
'''

def submit(bundle,output):
    bundle=Path(bundle);output=Path(output)
    meta=json.loads((bundle/'manifest.json').read_text(encoding='utf-8'))
    if set(meta['byDataset'])!={'CHICAGO_DAILY','CHICAGO_HOURLY','CHICAGO_ROADS_7D'}:raise ValueError('Only public-source bundle accepted')
    gh=GitHub();repo=gh.api('');base=gh.api('/git/ref/heads/'+repo['default_branch'])['object']['sha'];commit=gh.api('/git/commits/'+base)
    files={
        'bigdata/runner/teacher-hive.sh':(ROOT/'bigdata/runner/teacher-hive.sh').read_text(encoding='utf-8'),
        'bigdata/sql/teacher-reproduction.hql':(ROOT/'bigdata/sql/teacher-reproduction.hql').read_text(encoding='utf-8'),
        'bigdata/teacher_warehouse.py':(ROOT/'bigdata/teacher_warehouse.py').read_text(encoding='utf-8'),
        'bigdata/evidence-input/source.tsv':(bundle/'source.tsv').read_text(encoding='utf-8'),
        'bigdata/evidence-input/manifest.json':(bundle/'manifest.json').read_text(encoding='utf-8'),
        '.github/workflows/teacher-hive-evidence.yml':workflow()}
    tree=gh.api('/git/trees',dict(base_tree=commit['tree']['sha'],tree=[dict(path=path,mode='100644',type='blob',content=content) for path,content in files.items()]))
    created=gh.api('/git/commits',dict(message='Run isolated Hive on frozen public Chicago traffic observations',tree=tree['sha'],parents=[base]))
    branch='codex/teacher-hive-evidence-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S')
    gh.api('/git/refs',dict(ref='refs/heads/'+branch,sha=created['sha']))
    result=dict(repository=REPO,branch=branch,commit=created['sha'],parentCommit=base,files=list(files),
        parentNormalizedSha256=meta['parentNormalizedSha256'],sourceTsvSha256=meta['sourceTsvSha256'],inputRows=meta['inputRows'],
        status='SUBMITTED',url='https://github.com/'+REPO+'/tree/'+branch)
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result));return result

def collect(run_id,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False);gh=GitHub()
    run=gh.api('/actions/runs/'+str(run_id))
    if run['status']!='completed':raise ValueError('CI run has not completed')
    info={k:run[k] for k in ('id','head_sha','head_branch','status','conclusion','html_url','run_started_at','updated_at')}
    (output/'ci-run.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    jobs=gh.api('/actions/runs/'+str(run_id)+'/jobs')['jobs']
    (output/'ci-jobs.json').write_text(json.dumps(jobs,indent=2),encoding='utf-8')
    for j in jobs:(output/('ci-job-'+str(j['id'])+'.log')).write_bytes(gh.download('/actions/jobs/'+str(j['id'])+'/logs'))
    artifacts=gh.api('/actions/runs/'+str(run_id)+'/artifacts')['artifacts']
    for artifact in artifacts:
        blob=gh.download('/actions/artifacts/'+str(artifact['id'])+'/zip')
        (output/'artifact.zip').write_bytes(blob)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for member in z.infolist():
                dest=(output/member.filename).resolve()
                if not dest.is_relative_to(output.resolve()):raise ValueError('Unsafe artifact path')
            z.extractall(output)
    print(json.dumps(dict(**info,artifacts=len(artifacts))));return info

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bundle',type=Path);p.add_argument('--collect-run',type=int);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.collect_run:collect(a.collect_run,a.output)
    elif a.bundle:submit(a.bundle,a.output)
    else:p.error('--bundle or --collect-run is required')
if __name__=='__main__':main()
