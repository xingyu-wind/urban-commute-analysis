"""Unified local source demo, ingestion, training and recovery verification.

Python: ml/.venv/Scripts/python.exe scripts/teacher_stage1.py demo --output <new-dir>
Requires the configured project-owned portable runtime and downloaded input cache.
Never exposes database credentials or sends messages or releases to external users.
"""
from __future__ import annotations
import argparse,datetime,hashlib,http.cookiejar,importlib.util,json,os,subprocess,sys,time
from pathlib import Path
import urllib.request,urllib.parse,urllib.error
from teacher_import import ROOT

BASE='http://127.0.0.1:8080'
STATE=ROOT/'data/private/dev-launcher'

class Client:
    def __init__(self):self.client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(self,method,path,body=None):
        headers={};data=None
        if method not in ('GET','HEAD'):
            csrf=self.call('GET','/api/v1/auth/csrf');headers[csrf['headerName']]=csrf['token'];headers['Content-Type']='application/json';data=json.dumps(body or {}).encode()
        with self.client.open(urllib.request.Request(BASE+path,data=data,headers=headers,method=method),timeout=180) as response:return json.load(response)
    def login(self,package):
        spec=importlib.util.spec_from_file_location('stage1_runtime',package/'launcher/portable.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
        credentials=p.credentials()['ADMIN'];csrf=self.call('GET','/api/v1/auth/csrf')
        request=urllib.request.Request(BASE+'/api/v1/auth/login',data=urllib.parse.urlencode(credentials).encode(),headers={'Content-Type':'application/x-www-form-urlencoded',csrf['headerName']:csrf['token']},method='POST')
        with self.client.open(request,timeout=20) as response:assert response.status==200

def ready():
    try:
        with urllib.request.urlopen(BASE+'/health',timeout=2) as r:return json.load(r).get('status')=='UP'
    except OSError:return False

def stop():
    if not ready():return
    if not (STATE/'running.json').exists():raise RuntimeError('Only the project-managed development instance can be restarted')
    (STATE/'stop.request').write_text('stop',encoding='utf-8');deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        if not (STATE/'running.json').exists() and not ready():return
        time.sleep(.25)
    raise RuntimeError('Project services have not stopped; inspect local logs')

def start(package,output,model=None):
    if ready():return
    env=os.environ.copy()
    if model:env['COMMUTE_REPRODUCTION_MODEL']=str(model)
    else:env.pop('COMMUTE_REPRODUCTION_MODEL',None)
    output.mkdir(parents=True,exist_ok=True)
    with (output/'launcher.log').open('wb') as log:
        process=subprocess.Popen([str(package/'runtime/python/python.exe'),str(ROOT/'scripts/dev-runtime.py'),'--package',str(package),'--no-open'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    deadline=time.monotonic()+240
    while time.monotonic()<deadline:
        if process.poll() is not None:raise RuntimeError('Project launcher failed; inspect private launcher.log')
        if ready():return
        time.sleep(.5)
    raise RuntimeError('Project launcher readiness timed out')

def wait_task(client,id):
    states=[];deadline=time.monotonic()+600
    while time.monotonic()<deadline:
        task=client.call('GET','/api/v1/operations/reproduction/tasks/'+id)
        if not states or states[-1]!=task['status']:states.append(task['status'])
        if task['status'] not in ('WAITING','RUNNING'):return task,states
        time.sleep(.5)
    raise RuntimeError('Training timed out')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['demo','sync','recovery','status']);p.add_argument('--output',type=Path,required=True);p.add_argument('--package',type=Path,default=ROOT/'dist/ui-workbench-install-03');args=p.parse_args()
    args.package=args.package.resolve();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    evidence=dict(command=['teacher_stage1.py',args.action,'--output',str(args.output)],startedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='RUNNING',checks=[])
    def save(): (out/'summary.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    def check(name,**fields):evidence['checks'].append(dict(check=name,passed=True,**fields));save();print(name,flush=True)
    save()
    try:
        if args.action=='status':check('service-status',ready=ready())
        elif args.action=='recovery':
            start(args.package,out/'initial');client=Client();client.login(args.package)
            catalog=client.call('GET','/api/v1/reproduction/catalog')['datasets'];refs=[d for d in catalog if d['id'].startswith('REF_') and d['id'].endswith('_HISTORY')]
            saved={}
            for id in [refs[0]['id'],'CHICAGO_DAILY','UCI_VOLUME']:
                release=client.call('GET','/api/v1/reproduction/forecast?'+urllib.parse.urlencode(dict(datasetId=id)))['release']
                if release:saved[id]=release['modelVersion']
            candidate=next(d['id'] for d in refs if not client.call('GET','/api/v1/reproduction/forecast?'+urllib.parse.urlencode(dict(datasetId=d['id'])))['release'])
            stop();start(args.package,out/'broken-model',ROOT/'data/private/intentionally-missing-recovery-model.py')
            client=Client();client.login(args.package);failed=client.call('POST','/api/v1/operations/reproduction/forecast',dict(datasetId=candidate));failed,states=wait_task(client,failed['id'])
            assert failed['status']=='FAILED';check('real-worker-failure',taskId=failed['id'],datasetId=candidate,states=states,errorCode=failed['error_code'])
            stop();start(args.package,out/'restored-model');client=Client();client.login(args.package)
            for id,version in saved.items():assert client.call('GET','/api/v1/reproduction/forecast?'+urllib.parse.urlencode(dict(datasetId=id)))['release']['modelVersion']==version
            check('published-results-survive-process-and-mysql-restart',models=saved)
            client.call('POST','/api/v1/operations/reproduction/tasks/'+failed['id']+'/retry',{})
            success,states=wait_task(client,failed['id']);assert success['status']=='SUCCEEDED';check('retry-executes-real-fitting-and-publishes',taskId=success['id'],states=states,attempts=success['attempts'],modelVersion=success['result']['modelVersion'])
            # Audited withdrawal invalidates the applicable model, restoration restores its original lineage.
            id=candidate;records=client.call('GET','/api/v1/reproduction/records?'+urllib.parse.urlencode(dict(datasetId=id,kind='ALL',page=1)))
            record=records['items'][0]['id'];client.call('POST','/api/v1/operations/reproduction/records/'+record+'/revision',dict(reason='Stage 1 reversible lineage verification',withdrawn=True))
            assert client.call('GET','/api/v1/reproduction/forecast?'+urllib.parse.urlencode(dict(datasetId=id)))['release'] is None
            client.call('POST','/api/v1/operations/reproduction/records/'+record+'/revision',dict(reason='Restore after Stage 1 lineage verification',withdrawn=False))
            assert client.call('GET','/api/v1/reproduction/forecast?'+urllib.parse.urlencode(dict(datasetId=id)))['release']['modelVersion']==success['result']['modelVersion']
            check('audited-withdrawal-and-restoration-invalidates-stale-model')
            stop();start(args.package,out/'final-restart');client=Client();client.login(args.package)
            replay=client.call('POST','/api/v1/operations/reproduction/forecast',dict(datasetId=candidate));assert replay['id']==success['id'];check('canonical-input-hash-and-idempotence-survive-new-jvm',taskId=replay['id'])
        else:
            start(args.package,out/'runtime');client=Client();client.login(args.package)
            task=client.call('POST','/api/v1/operations/reproduction/import',{})
            deadline=time.monotonic()+600
            while time.monotonic()<deadline:
                tasks=client.call('GET','/api/v1/operations/reproduction/imports')['tasks'];task=next(t for t in tasks if t['id']==task['id'])
                if task['status'] not in ('WAITING','RUNNING'):break
                time.sleep(1)
            assert task['status']=='SUCCEEDED';check('cached-original-input-clean-quality-mysql-reconcile',taskId=task['id'],observations=task['result']['observations'],inputSha256=task['result']['inputSha256'])
            if args.action=='demo':
                catalog=client.call('GET','/api/v1/reproduction/catalog')['datasets'];ref=next(d['id'] for d in catalog if d['id'].startswith('REF_') and d['id'].endswith('_HISTORY'))
                for id in [ref,'CHICAGO_DAILY','UCI_VOLUME']:
                    task=client.call('POST','/api/v1/operations/reproduction/forecast',dict(datasetId=id));task,states=wait_task(client,task['id']);assert task['status']=='SUCCEEDED';check('training-published',datasetId=id,taskId=task['id'],modelVersion=task['result']['modelVersion'],states=states)
        evidence['status']='PASS';evidence['exitCode']=0;save()
    except Exception as e:
        evidence['status']='FAIL';evidence['exitCode']=1;evidence['failureType']=type(e).__name__;save();raise

if __name__=='__main__':main()
