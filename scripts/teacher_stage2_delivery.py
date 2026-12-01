"""Read-only final Stage 2 handoff checks and optional candidate ZIP archive."""
import argparse,datetime,hashlib,importlib.util,json,zipfile
from pathlib import Path
import urllib.request
from teacher_import import ROOT,connection

E=ROOT/'docs/stage-reports/evidence/Teacher-Reproduction-Stage-2-20261115'
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--candidate',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--archive',type=Path);a=p.parse_args()
    proof=dict(passed=False,capturedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),checks=[])
    def check(name,**details):proof['checks'].append(dict(check=name,passed=True,**details))
    def get(path):
        with urllib.request.urlopen('http://127.0.0.1:5173'+path,timeout=120) as r:assert r.status==200;return json.load(r)
    try:
        candidate=a.candidate.resolve();m=read(candidate/'candidate.json');running=read(ROOT/'data/private/dev-launcher/running.json')
        assert running['ready'] and running['databaseProfile']=='teacher-stage2' and running['backendPath']==str(candidate/'backend/backend.jar') and running['frontendPath']==str(candidate/'frontend')
        for item in m['files']:assert sha(candidate/item['path'])==item['sha256']
        for item in m['externalSourceFiles']:assert sha(ROOT/item['path'])==item['sha256']
        assert running['backendSha256']==sha(candidate/'backend/backend.jar')
        check('actual-candidate-process-profile-and-file-identities',candidate=str(candidate),files=len(m['files']),externalSourceFiles=len(m['externalSourceFiles']),backendSha256=running['backendSha256'])
        assert get('/health')['status']=='UP';catalog=get('/api/v1/reproduction/catalog')['datasets'];assert len(catalog)==53 and sum(d['observationCount'] for d in catalog)==81213
        ref='REF_68c77e15513256_HISTORY_V2';hive=get('/api/v1/reproduction/warehouse?datasetId='+ref)
        assert hive['release']['id']=='teacher-stage2-reference-chicago-20261116' and len(hive['items']['daily'])==60
        model=get('/api/v1/reproduction/forecast?datasetId='+ref)['release'];assert len(model['predictions'])==7
        check('live-candidate-data-hive-and-model-after-restart',datasets=53,observations=81213,hiveRows=60,modelVersion=model['modelVersion'])
        for file in ('api/independent-readonly-run1/summary.json','candidate-offline-run1/summary.json','browser/readonly-browser.json','browser/complete-browser.json','browser/candidate-readonly-browser.json','browser/browser-retry.json'):
            assert read(E/file)['passed']
        for file in ('runtime/init.json','runtime/demo.json','runtime/failure.json','runtime/recovery.json'):
            item=read(E/file);assert item['status']=='PASS' and item['exitCode']==0
        assert read(E/'runtime/interruption.json')['passed']
        assert read(E/'candidate-account-api-run1/summary.json')['status']=='PASS'
        check('independent-API-browser-offline-and-actual-failure-retry-restart-evidence')
        front=read(E/'browser/frontend-checks.json');assert front['tests']['passed']==142 and front['build']['exitCode']==0
        for file,digest in front['sourceHashes'].items():assert sha(ROOT/'frontend/src'/file)==digest
        java=read(E/'backend-tests-run1/surefire-summary.json');assert java['passed'] and java['tests']==149 and java['failures']==java['errors']==java['skipped']==0
        python=read(E/'python-tests.json');assert python['exit_code']==0 and '136 passed' in python['output']
        check('current-tested-sources-and-regression-results',java=149,frontend=142,python=136,frontendFiles=len(front['sourceHashes']))
        original=ROOT/'data/private/teacher-stage1/normalized.json';corrected=ROOT/'data/private/teacher-stage2/active/normalized.json'
        assert sha(original)=='492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832'
        assert sha(corrected)=='ebb5f1361d0d525445908fd4e36dc21aa936cc9c41fd8ed9117f80ee9be79303'
        state=ROOT/'data/private/dev-launcher';package=Path(running['package']);spec=importlib.util.spec_from_file_location('stage2_handoff_portable',package/'launcher/portable.py');portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
        db=json.loads(portable.protect((state/'city-db.dpapi').read_bytes(),True));conf=portable.read(portable.STATE/'instance.json')
        old_env=dict(DB_URL=f'jdbc:mysql://127.0.0.1:{conf["dbPort"]}/{db["schema"]}?connectionTimeZone=UTC',DB_USER=db['user'],DB_PASSWORD=db['password'])
        with connection(old_env) as old:
            with old.cursor() as c:
                c.execute("SELECT COUNT(*) FROM reproduction_dataset WHERE COALESCE(JSON_EXTRACT(metadata,'$.active'),TRUE)<>FALSE");assert c.fetchone()[0]==53
                c.execute("SELECT COUNT(*) FROM reproduction_observation o JOIN reproduction_dataset d ON d.id=o.dataset_id WHERE o.withdrawn=FALSE AND COALESCE(JSON_EXTRACT(d.metadata,'$.active'),TRUE)<>FALSE");assert c.fetchone()[0]==81213
                c.execute("SELECT COUNT(*) FROM reproduction_task WHERE status='SUCCEEDED'");old_models=c.fetchone()[0];assert old_models>=4
        cleanup=read(E/'data-warehouse/temporary-secret-cleanup.json');assert cleanup['passed'] and cleanup['removedSecrets']==12
        check('original-input-and-stage1-database-models-retained-and-ci-secrets-cleaned',originalActiveDatasets=53,originalActiveRows=81213,originalSuccessfulModels=old_models,temporarySecretsRemoved=12)
        for file in ('docs/releases/Teacher-Reproduction-Final-Report-20261115.md','docs/stage-reports/Teacher-Reproduction-Stage-2-Acceptance-20261115.md','docs/guides/Teacher-Reproduction-Competition-Demo-20261115.md','docs/competition/Project-Introduction-20261115.md','docs/competition/Presentation-Script-20261115.md'):assert (ROOT/file).is_file()
        check('five-required-delivery-and-competition-documents-present')
        if a.archive:
            archive=a.archive.resolve();assert archive.is_relative_to(ROOT/'dist') and not archive.exists()
            with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for file in sorted(candidate.rglob('*')):
                    if file.is_file():z.write(file,str(file.relative_to(candidate)))
            with zipfile.ZipFile(archive) as z:
                assert z.testzip() is None
                for item in m['files']:assert hashlib.sha256(z.read(item['path'])).hexdigest()==item['sha256']
            proof['candidateArchive']=dict(path=str(archive.relative_to(ROOT)).replace('\\','/'),bytes=archive.stat().st_size,sha256=sha(archive),allFileHashesVerified=True,cleanMachinePortabilityVerified=False)
        proof.update(passed=True,exitCode=0)
    except Exception as e:proof.update(exitCode=1,failureType=type(e).__name__);raise
    finally:
        a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(proof))
if __name__=='__main__':main()
