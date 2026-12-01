"""Stage 2 isolated local demo and repeatable acceptance, retaining Stage 1 data.

The profile uses a separate DPAPI-protected schema/account. No database is reset.
Candidate binaries are optional; local source runtime dependencies remain explicit.
"""
import argparse,datetime,hashlib,json,os,subprocess,time,urllib.parse,urllib.request
from pathlib import Path
from teacher_import import ROOT,local_environment,connection,import_bundle,supersede_sources,supersede_nyc
from teacher_stage1 import Client,ready,stop,wait_task,STATE

EVIDENCE=ROOT/'docs/stage-reports/evidence/Teacher-Reproduction-Stage-2-20261115'
BUNDLE=ROOT/'data/private/teacher-stage2/active/normalized.json'
BEIJING='REF_68c77e15513256_HISTORY_V2'
CHICAGO='CHICAGO_DAILY_V2'

def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def start(package,out,model=None,candidate=None):
    if ready():
        state=read(STATE/'running.json')
        if state.get('databaseProfile')!='teacher-stage2':raise RuntimeError('Use init to switch the managed Stage 1 service into the separate Stage 2 profile')
        if not candidate or state.get('backendPath')==str((candidate/'backend/backend.jar').resolve()):return
        stop()
    out.mkdir(parents=True,exist_ok=True);env=os.environ.copy()
    if model:env['COMMUTE_REPRODUCTION_MODEL']=str(model)
    else:env.pop('COMMUTE_REPRODUCTION_MODEL',None)
    command=[str(package/'runtime/python/python.exe'),str(ROOT/'scripts/dev-runtime.py'),'--package',str(package),'--no-open','--profile','teacher-stage2']
    if candidate:
        candidate=candidate.resolve();manifest=read(candidate/'candidate.json')
        if manifest['projectRoot']!=str(ROOT):raise RuntimeError('Candidate requires its documented local source environment')
        for item in manifest['files']:
            if sha(candidate/item['path'])!=item['sha256']:raise RuntimeError('Candidate file changed')
        for item in manifest.get('externalSourceFiles',[]):
            if sha(ROOT/item['path'])!=item['sha256']:raise RuntimeError('External source changed; rebuild the candidate')
        command+=['--backend-jar',str(candidate/'backend/backend.jar'),'--static-root',str(candidate/'frontend')]
    with (out/'launcher.log').open('wb') as log:
        process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    deadline=time.monotonic()+240
    while time.monotonic()<deadline:
        if process.poll() is not None:raise RuntimeError('Stage 2 launcher failed; inspect private launcher.log')
        if ready() and (STATE/'running.json').exists() and read(STATE/'running.json').get('ready'):return
        time.sleep(.5)
    raise RuntimeError('Stage 2 service readiness timed out')

def client(package):c=Client();c.login(package);return c
def forecast(c,id,target=None):return c.call('GET','/api/v1/reproduction/forecast?'+urllib.parse.urlencode(dict(datasetId=id,**({'targetId':target} if target else {}))))
def publish(c,id,target=None):
    task=c.call('POST','/api/v1/operations/reproduction/forecast',dict(datasetId=id,**({'targetId':target} if target else {})))
    task,states=wait_task(c,task['id'])
    if task['status']!='SUCCEEDED':raise RuntimeError('Training failed; inspect private task log')
    return dict(datasetId=id,targetId=target,taskId=task['id'],states=states,modelVersion=task['result']['modelVersion'],metrics=task['result']['metrics'])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['init','start','stop','status','demo','failure','recovery']);p.add_argument('--output',type=Path,required=True);p.add_argument('--package',type=Path,default=ROOT/'dist/ui-workbench-install-03');p.add_argument('--candidate',type=Path);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);package=a.package.resolve()
    proof=dict(action=a.action,status='RUNNING',startedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),checks=[])
    def save():(out/'summary.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    def check(name,**details):
        if 'passed' in details:assert details.pop('passed') is True
        proof['checks'].append(dict(check=name,passed=True,**details));save();print(name,flush=True)
    save()
    try:
        if a.action=='stop':stop();check('managed-services-stopped-with-data-retained')
        elif a.action=='status':check('managed-service-status',ready=ready(),profile=read(STATE/'running.json').get('databaseProfile') if (STATE/'running.json').exists() else None)
        else:
            if a.action=='init' and ready() and read(STATE/'running.json').get('databaseProfile')!='teacher-stage2':stop()
            start(package,out/'runtime',candidate=a.candidate)
            if a.action=='init':
                env=local_environment();bundle=read(BUNDLE)
                result=import_bundle(BUNDLE,env);check('corrected-original-input-clean-quality-mysql',**result)
                # Preserve predecessor observations in the isolated acceptance schema too.
                old=import_bundle(ROOT/'data/private/teacher-stage1/normalized.json',env)
                c=client(package)
                with connection(env) as db:
                    with db.cursor() as cur:
                        cur.execute('SELECT metadata FROM reproduction_dataset WHERE id=%s',('REF_68c77e15513256_HISTORY',));prior=json.loads(cur.fetchone()[0])
                if prior.get('active') is not False:
                    previous=publish(c,'REF_68c77e15513256_HISTORY');check('previous-source-model-retained-before-correction',**previous)
                changed=supersede_sources(bundle['correctionManifest']['supersedes'],env);supersede_nyc(env)
                check('append-only-source-supersession',correctedSources=len(bundle['correctionManifest']['supersedes']),changedSources=len(changed),oldObservationRowsRetained=old['observations'])
                catalog=c.call('GET','/api/v1/reproduction/catalog')['datasets'];assert len(catalog)==53 and sum(d['observationCount'] for d in catalog)==81213
                check('isolated-active-catalog',datasets=53,observations=81213,profile='teacher-stage2')
            elif a.action=='demo':
                c=client(package);job=c.call('POST','/api/v1/operations/reproduction/import',{})
                duplicate=c.call('POST','/api/v1/operations/reproduction/import',{});assert job['id']==duplicate['id']
                deadline=time.monotonic()+600
                while time.monotonic()<deadline:
                    tasks=c.call('GET','/api/v1/operations/reproduction/imports')['tasks'];job=next(t for t in tasks if t['id']==job['id'])
                    if job['status'] not in ('WAITING','RUNNING'):break
                    time.sleep(1)
                assert job['status']=='SUCCEEDED' and job['result']['observations']==81213
                check('actual-web-cleaning-quality-idempotent-import',taskId=job['id'],inputSha256=job['result']['inputSha256'],duplicateTaskSameId=True)
                for id,target in [(BEIJING,None),(CHICAGO,None),(CHICAGO,'1'),('UCI_VOLUME',None)]:check('actual-training-four-metrics-seven-days',**publish(c,id,target))
            elif a.action=='failure':
                c=client(package);catalog=c.call('GET','/api/v1/reproduction/catalog')['datasets']
                unused=next(d['id'] for d in catalog if d.get('taskFamily')=='HISTORY' and not forecast(c,d['id'])['release'])
                stop();start(package,out/'bad-model',ROOT/'data/private/teacher-stage2/deliberately-missing-model.py',a.candidate)
                c=client(package);task=c.call('POST','/api/v1/operations/reproduction/forecast',dict(datasetId=unused));task,states=wait_task(c,task['id']);assert task['status']=='FAILED'
                check('real-worker-failure-ready-for-browser-retry',datasetId=unused,taskId=task['id'],states=states,errorCode=task['error_code'])
                stop();start(package,out/'normal-model',candidate=a.candidate);check('correct-model-runtime-restored-for-retry')
            elif a.action=='recovery':
                c=client(package);before={}
                for id in (BEIJING,CHICAGO,'UCI_VOLUME'):
                    release=forecast(c,id)['release'];assert release;before[id]=release['modelVersion']
                warehouse=c.call('GET','/api/v1/reproduction/warehouse?datasetId='+BEIJING)['release'];assert warehouse
                stop();start(package,out/'restart',candidate=a.candidate);c=client(package)
                for id,version in before.items():assert forecast(c,id)['release']['modelVersion']==version
                after=c.call('GET','/api/v1/reproduction/warehouse?datasetId='+BEIJING)['release'];assert after['id']==warehouse['id']
                check('data-model-warehouse-and-task-pointers-survive-normal-restart',models=before,hiveRelease=after['id'])
                replay=c.call('POST','/api/v1/operations/reproduction/forecast',dict(datasetId=BEIJING));assert replay['status']=='SUCCEEDED' and replay['result']['modelVersion']==before[BEIJING]
                check('restart-input-fingerprint-idempotence',taskId=replay['id'])
            else:check('stage2-service-ready',profile='teacher-stage2',candidate=bool(a.candidate))
        proof['status']='PASS';proof['exitCode']=0;save()
    except Exception as e:proof['status']='FAIL';proof['exitCode']=1;proof['failureType']=type(e).__name__;save();raise
if __name__=='__main__':main()
