"""Read-only final handoff checks binding live service, reports and captured evidence."""
import argparse,datetime,hashlib,json,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'docs/stage-reports/evidence/Teacher-Reproduction-Stage-1-20261115'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def main():
    p=argparse.ArgumentParser();p.add_argument('--base',default='http://127.0.0.1:8080');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    proof=dict(passed=False,capturedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),checks=[])
    def check(name,**details):proof['checks'].append(dict(check=name,passed=True,**details))
    def get(path):
        with urllib.request.urlopen(a.base+path,timeout=120) as r:assert r.status==200;return json.load(r)
    try:
        assert get('/health')['status']=='UP'
        catalog=get('/api/v1/reproduction/catalog')['datasets']
        assert len(catalog)==53 and sum(x['observationCount'] for x in catalog)==81213
        warehouse=get('/api/v1/reproduction/warehouse?datasetId=REF_68c77e15513256_HISTORY')
        assert warehouse['release']['id']=='teacher-reference-chicago-hive-20261115' and len(warehouse['items']['daily'])==60
        forecast=get('/api/v1/reproduction/forecast?datasetId=REF_68c77e15513256_HISTORY')['release']
        assert forecast and len(forecast['predictions'])==7 and all(k in forecast['metrics'] for k in ('mse','rmse','mae','r2','sampleCount'))
        check('live-health-catalog-hive-and-model',datasets=53,observations=81213,hiveRows=60,modelVersion=forecast['modelVersion'])
        for name in ('unified-demo.json','recovery.json'):
            r=read(EVIDENCE/name);assert r['status']=='PASS' and r['exitCode']==0
        for name in ('api/integrated-run1/summary.json','api/accounts-run1/summary.json'):
            assert read(EVIDENCE/name)['status']=='PASS'
        assert read(EVIDENCE/'final-api-checks-delivery.json')['passed']
        check('real-ingestion-training-failure-retry-restart-and-final-api-evidence')
        backend=read(EVIDENCE/'api/backend-tests-run2/surefire-summary.json')
        assert backend['passed'] and backend['tests']==149 and backend['failures']==backend['errors']==backend['skipped']==0
        frontend=read(EVIDENCE/'browser/frontend-checks.json')
        assert frontend['build']['exitCode']==0 and frontend['tests']['passed']==136
        python=read(EVIDENCE/'python-tests.json');assert python['exit_code']==0 and '132 passed' in python['output']
        check('passed-test-results',java=149,frontend=136,python=132)
        for name in ('complete-browser.json','final-readonly-browser.json'):
            browser=read(EVIDENCE/'browser'/name);assert browser['passed'] and not browser['errors']
        latest=read(EVIDENCE/'browser/final-readonly-browser.json')
        for file,digest in latest['sourceHashes'].items():assert sha(ROOT/'frontend/src'/file)==digest
        check('actual-browser-proof-and-final-frontend-source-hashes',files=len(latest['sourceHashes']))
        assert sha(ROOT/'data/private/teacher-stage1/normalized.json')=='492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832'
        assert sha(ROOT/'data/private/teacher-stage1-nyc-v2/normalized.json')=='855975ab683098a71cfc32d8da163f60953ae4a579541fb6ca874563edb74bf2'
        cleanup=read(EVIDENCE/'data-warehouse/temporary-secret-cleanup.json');assert cleanup['passed'] and cleanup['removedSecrets']==12
        check('original-source-hashes-retained-and-temporary-ci-secrets-removed',removedSecrets=12)
        for file in ('docs/stage-reports/Teacher-Reproduction-Stage-1-Delivery-20261115.md','docs/guides/teacher-reproduction-stage1.md','contracts/reproduction-v1.md'):
            assert (ROOT/file).is_file()
        check('delivery-report-guide-and-source-contract-present')
        proof['passed']=True;proof['exitCode']=0
    except Exception as e:proof['failureType']=type(e).__name__;proof['exitCode']=1;raise
    finally:
        a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(proof))
if __name__=='__main__':main()
