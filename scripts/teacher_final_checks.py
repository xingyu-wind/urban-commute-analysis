"""Final independent checks for global ranking, derived pages and real Hive API."""
import argparse,collections,hashlib,json,math,urllib.request,urllib.parse,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--base',default='http://127.0.0.1:8080');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    proof={'passed':False,'checks':[],'command':['teacher_final_checks.py','--base',a.base]}
    def request(path,status=200):
        try:
            with urllib.request.urlopen(a.base+path,timeout=120) as r:assert r.status==status;return json.load(r)
        except urllib.error.HTTPError as e:assert e.code==status;return json.load(e)
    def check(name,**data):proof['checks'].append(dict(check=name,passed=True,**data))
    try:
        source=json.loads((ROOT/'data/private/teacher-stage1/normalized.json').read_text(encoding='utf-8'))
        reference='REF_68c77e15513256_HISTORY'
        catalog=request('/api/v1/reproduction/catalog')['datasets'];assert len(catalog)==53
        assert sum(d['observationCount'] for d in catalog)==81213
        check('active-catalog-keeps-53-datasets-81213-rows',hiddenFixtures=True)
        api=request('/api/v1/reproduction/analysis?datasetId='+reference)
        grouped=collections.defaultdict(list)
        for row in source['observations']:
            if row['datasetId'].startswith('REF_') and row['datasetId'].endswith('_HISTORY'):
                grouped[(row['datasetId'],row['targetId'])].append(row['speedKmh'])
        expected=sorted([(sum(v)/len(v),ds,target,len(v)) for (ds,target),v in grouped.items()])[:20]
        assert len(api['slowestRegionsGlobal'])==20
        for row,(speed,ds,target,n) in zip(api['slowestRegionsGlobal'],expected):
            assert row['datasetId']==ds and row['id']==target and row['count']==n
            assert math.isclose(row['speed'],speed,abs_tol=1e-9)
        check('global-top20-from-all-reference-areas-independent-raw-speed-means',candidateEntities=len(grouped),ranked=20)
        for kind,total in [('TOP',20),('TREND',60),('HISTORY',600),('REGION',600)]:
            first=request('/api/v1/reproduction/records?'+urllib.parse.urlencode(dict(datasetId=reference,kind=kind,page=1)))
            assert first['total']==total and len(first['items'])==min(50,total)
            if kind in ('TOP','TREND'):assert all(r['revisable'] is False for r in first['items'])
        second=request('/api/v1/reproduction/records?'+urllib.parse.urlencode(dict(datasetId=reference,kind='TREND',page=2)))
        assert len(second['items'])==10
        check('five-class-equivalent-derived-and-original-pages',top=20,trend=60,history=600)
        entity=next(e for e in source['entities'] if e['datasetId']==reference)
        named=request('/api/v1/reproduction/records?'+urllib.parse.urlencode(dict(datasetId=reference,kind='ALL',q=entity['name'])))
        matching={e['id'] for e in source['entities'] if e['datasetId']==reference and entity['name'] in e['name']}
        expected_count=sum(r['targetId'] in matching for r in source['observations'] if r['datasetId']==reference)
        assert named['total']==expected_count and expected_count>0;check('record-entity-name-search',matchedRows=named['total'])
        release=request('/api/v1/reproduction/warehouse?datasetId='+reference)
        assert release['release']['id']=='teacher-reference-chicago-hive-20261115' and len(release['items']['daily'])==60
        for row in release['items']['daily']:
            original=next(r for r in api['daily'] if r['date']==row['date'])
            assert math.isclose(original['value'],row['congestionIndex'],abs_tol=1e-9) and original['count']==row['sampleCount']
        check('actual-published-hive-reference-60-days-match-independent-live-analysis',release=release['release']['id'])
        for id in ['NYC_RECENT','NYC_HISTORY']:
            error=request('/api/v1/reproduction/analysis?datasetId='+id,409);assert error['code']=='DATASET_SUPERSEDED'
        request('/api/v1/reproduction/analysis?datasetId='+reference+'&from=bad-date',400)
        check('archived-unit-contracts-and-invalid-calendar-rejected')
        proof['passed']=True;proof['exitCode']=0
    except Exception as e:proof['exitCode']=1;proof['failureType']=type(e).__name__;raise
    finally:
        a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(proof,ensure_ascii=True))
if __name__=='__main__':main()
