"""Follow a Stage 2 private-numeric Hive submission to completion and clean secrets."""
import argparse,datetime,json,time
from pathlib import Path
from urllib.parse import quote
from teacher_ci import GitHub,collect
from teacher_private_ci import cleanup

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--submission',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    submission=json.loads(a.submission.read_text(encoding='utf-8'));a.output.mkdir(parents=True,exist_ok=False)
    gh=GitHub();deadline=time.monotonic()+1800;last=None
    try:
        while time.monotonic()<deadline:
            runs=gh.api('/actions/runs?branch='+quote(submission['branch'],safe='')+'&per_page=10')['workflow_runs']
            runs=[r for r in runs if r['head_sha']==submission['commit']]
            if runs:
                run=runs[0];status={k:run.get(k) for k in ('id','status','conclusion','html_url','head_sha','head_branch')}
                (a.output/'poll.json').write_text(json.dumps(status,indent=2),encoding='utf-8')
                marker=(run['status'],run['conclusion'])
                if marker!=last:print(json.dumps(status),flush=True);last=marker
                if run['status']=='completed':
                    collect(run['id'],a.output/'hive')
                    if run['conclusion']!='success':raise RuntimeError('Actual Stage 2 CI did not succeed; evidence retained')
                    return 0
            time.sleep(10)
        raise RuntimeError('Actual Stage 2 CI timed out; inspect remote run and preserved poll state')
    finally:
        cleanup(a.submission,a.output/'temporary-secret-cleanup.json')

if __name__=='__main__':raise SystemExit(main())
