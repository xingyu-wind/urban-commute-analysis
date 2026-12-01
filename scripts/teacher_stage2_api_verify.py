"""Stage-2 read-only independent checks of corrected API and actual model releases.

No training, mutation or service restart is performed. Optional local database
checks use the owned Stage-2 profile credentials only in memory.
"""
import argparse
from collections import defaultdict
from datetime import date,timedelta,datetime,timezone
from decimal import Decimal
import hashlib,json,math,os
from pathlib import Path
import urllib.parse,urllib.request,urllib.error

ROOT=Path(__file__).resolve().parents[1]
NAMES=('naive','seasonal7','random_forest','xgboost')

def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def close(actual,wanted):assert math.isclose(float(actual),float(wanted),abs_tol=1e-8,rel_tol=1e-10)
def longest(rows):
    segments=[]
    for row in sorted(rows,key=lambda r:r['date']):
        if not segments or date.fromisoformat(row['date'])!=date.fromisoformat(segments[-1][-1]['date'])+timedelta(days=1):segments.append([])
        segments[-1].append(row)
    return max(segments,key=lambda s:(len(s),s[-1]['date']))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',default='http://127.0.0.1:8080');p.add_argument('--bundle',type=Path,default=ROOT/'data/private/teacher-stage2/active/normalized.json');p.add_argument('--output',type=Path,required=True);p.add_argument('--local-dev',action='store_true');a=p.parse_args()
    if a.output.exists():raise ValueError('Evidence output must be a new directory')
    a.output.mkdir(parents=True)
    evidence=dict(passed=False,checks=[],http=[],capturedAt=datetime.now(timezone.utc).isoformat(),command=['teacher_stage2_api_verify.py','--base',a.base,'--bundle',str(a.bundle)],codeSha256=sha(Path(__file__)),sourceBundleSha256=sha(a.bundle))
    def save():(a.output/'summary.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    def check(name,**values):evidence['checks'].append(dict(check=name,passed=True,**values));save();print(name,flush=True)
    def get(path,status=200):
        try:
            with urllib.request.urlopen(a.base+path,timeout=180) as response:actual=response.status;payload=json.load(response)
        except urllib.error.HTTPError as error:actual=error.code;payload=json.load(error)
        evidence['http'].append(dict(method='GET',path=path,status=actual));assert actual==status;return payload
    def query(path,**params):return get(path+'?'+urllib.parse.urlencode(params))
    try:
        source=read(a.bundle);meta={d['id']:d for d in source['datasets']};bydataset=defaultdict(list)
        for row in source['observations']:bydataset[row['datasetId']].append(row)
        assert get('/health')['status']=='UP'
        catalog=get('/api/v1/reproduction/catalog')['datasets'];live={d['id']:d for d in catalog}
        assert set(live)==set(meta) and len(live)==53 and sum(d['observationCount'] for d in catalog)==81213
        for id,rows in bydataset.items():assert live[id]['observationCount']==len(rows)
        for old in source['correctionManifest']['supersedes']:
            assert old not in live
        check('new-version-catalog-with-correct-counts-and-superseded-sources-hidden',datasets=53,observations=81213,correctedSources=len(source['correctionManifest']['supersedes']))
        physical_keys=('lengthKm','congestedLengthKm','travelTimeSeconds')
        reference_roads=[d for d in source['datasets'] if d['id'].startswith('REF_') and d.get('taskFamily')=='ROADS'];raw_count=0
        for d in reference_roads:
            response=query('/api/v1/reproduction/analysis',datasetId=d['id'])
            assert response['summary']['delayRatio'] is None and response['summary']['congestedMileageRatio'] is None
            assert all(r.get('lengthKm') is None and r.get('travelMinutes') is None for r in response['roads'])
            records=query('/api/v1/reproduction/records',datasetId=d['id'],kind='ROAD',page=1)
            raw={r['sourceRowId']:r['raw'] for r in bydataset[d['id']]}
            assert records['total']==10 and len(records['items'])==10
            for r in records['items']:
                assert all(r.get(k) is None for k in physical_keys)
                assert r['raw']==raw[r['sourceRowId']];raw_count+=1
        assert raw_count==150
        check('reference-150-roads-have-unknown-physical-length-and-no-minute-derivation-with-raw-retained',datasets=len(reference_roads),rows=raw_count)
        ref='REF_68c77e15513256_HISTORY_V2';reference=query('/api/v1/reproduction/analysis',datasetId=ref)
        for r in query('/api/v1/reproduction/records',datasetId=ref,kind='HISTORY',page=1)['items']:assert all(r.get(k) is None for k in physical_keys)
        grouped=defaultdict(list)
        for d in source['datasets']:
            if d['sourceType']=='teacher_reference_unverified' and d.get('taskFamily')=='HISTORY':
                for r in bydataset[d['id']]:grouped[(d['id'],r['targetId'])].append(r)
        wanted=sorted([(sum(r['speedKmh']*r['sampleCount'] for r in rows)/sum(r['sampleCount'] for r in rows),ds,id,sum(r['sampleCount'] for r in rows)) for (ds,id),rows in grouped.items()])[:20]
        assert len(reference['slowestRegionsGlobal'])==20
        for actual,(speed,ds,id,count) in zip(reference['slowestRegionsGlobal'],wanted):
            assert actual['datasetId']==ds and actual['id']==id and actual['count']==count;close(actual['speed'],speed)
        check('global-top20-is-historical-family-only-after-version-suffix',candidateEntities=len(grouped),ranked=20)
        chicago=query('/api/v1/reproduction/analysis',datasetId='CHICAGO_DAILY_V2',**{'from':'2025-02-01','to':'2025-02-07'})
        raw_regions=read(ROOT/'data/private/source-completion-20261115/chicago-region-sample.json');bounds={r['region_id']:r for r in raw_regions}
        roads=bydataset['CHICAGO_ROADS_7D_V2'];expected={}
        for r in roads:
            raw=r['raw'];points=[(Decimal(raw['start_longitude']),Decimal(raw['start_latitude'])),(Decimal(raw['end_longitude']),Decimal(raw['end_latitude']))]
            expected[r['targetId']]=sorted([id for id,b in bounds.items() if all(Decimal(b['west'])<=x<=Decimal(b['east']) and Decimal(b['south'])<=y<=Decimal(b['north']) for x,y in points)],key=int)
        assert expected['127']==['8'] and expected['129']==['4'] and expected['133']==[]
        for r in chicago['roads']:
            assert r['regionIds']==expected[r['id']] and r.get('regionId')==(expected[r['id']][0] if len(expected[r['id']])==1 else None)
            assert r['lengthKm']>0 and r['travelMinutes']>0 and r['coordinateSystem']=='WGS84'
        slices=defaultdict(dict)
        for r in roads:slices[r['observedAt']][r['targetId']]=r
        for actual in chicago['mileage']:
            entries=slices[actual['time']].values();length=sum(r['lengthKm'] for r in entries);slow=sum(r['lengthKm'] for r in entries if r['speedKmh']<32.18688)
            close(actual['totalKm'],length);close(actual['congestedKm'],slow);close(actual['ratio'],slow/length)
        assert len(chicago['hourly'])==24 and len(chicago['hourlyWeekdays'])==48
        check('chicago-official-bounds-and-valid-km-minute-mileage-continue-working',roadRegions=expected,mileageSlices=len(chicago['mileage']),hourBuckets=24,weekdayHourBuckets=48)
        warehouse=query('/api/v1/reproduction/warehouse',datasetId=ref)
        assert warehouse['release'] and warehouse['release']['input_sha256']==sha(a.bundle) and len(warehouse['items']['daily'])==60
        for h in warehouse['items']['daily']:
            r=next(r for r in reference['daily'] if r['date']==h['date']);close(h['congestionIndex'],r['value']);assert h['sampleCount']==r['count']
        check('new-corrected-source-hive-publication-matches-live-daily-values',releaseId=warehouse['release']['id'],dailyRows=60)
        verified=[]
        for id,target in [(ref,None),('CHICAGO_DAILY_V2',None),('CHICAGO_DAILY_V2','1'),('UCI_VOLUME',None)]:
            args={'datasetId':id}
            if target:args['targetId']=target
            response=query('/api/v1/reproduction/forecast',**args);release=response['release'];assert release and len(release['predictions'])==7
            tasks=[t for t in response['tasks'] if t['status']=='SUCCEEDED' and t.get('result',{}).get('modelVersion')==release['modelVersion']]
            assert len(tasks)==1;task=tasks[0];series=task['input']['series'];values=[r['value'] for r in series];start=date.fromisoformat(series[0]['date']);n=len(series)
            rows=[r for r in bydataset[id] if target is None or r['targetId']==target];days=defaultdict(list)
            for r in rows:days[r['localDate']].append(r)
            independent=[]
            for day,entries in sorted(days.items()):
                if id=='UCI_VOLUME':
                    if len(entries)!=24 or len({r['observedAt'][11:13] for r in entries})!=24:continue
                    value=sum(r['volume'] for r in entries);count=24
                else:
                    field='speedKmh' if id.startswith('CHICAGO') else 'congestionIndex';count=sum(r['sampleCount'] for r in entries);value=sum(r[field]*r['sampleCount'] for r in entries)/count
                independent.append(dict(date=day,value=value,sampleCount=count))
            independent=longest(independent);assert len(independent)==n
            for actual,want in zip(series,independent):assert actual['date']==want['date'] and actual['sampleCount']==want['sampleCount'];close(actual['value'],want['value'])
            evaluation=release['evaluation'];sets=0
            for split,origins in [('validation',(n-28,n-21)),('test',(n-14,n-7))]:
                assert set(evaluation[split])==set(NAMES)
                for model,stats in evaluation[split].items():
                    actual=[];predicted=[]
                    for origin,window in zip(origins,stats['windows']):
                        assert window['origin']==series[origin]['date'] and window['fittedThrough']==series[origin-1]['date']
                        assert all(math.isclose(x,y,abs_tol=1e-8) for x,y in zip(window['actual'],values[origin:origin+7]));actual+=window['actual'];predicted+=window['predictions']
                    assert len(actual)==14 and stats['sampleCount']==14
                    errors=[p-a for a,p in zip(actual,predicted)];sse=sum(e*e for e in errors);mean=sum(actual)/14;den=sum((v-mean)**2 for v in actual)
                    for key,want in dict(mse=sse/14,rmse=math.sqrt(sse/14),mae=sum(abs(e) for e in errors)/14,r2=None if den==0 else 1-sse/den).items():
                        if want is None:assert stats[key] is None
                        else:close(stats[key],want)
                    sets+=1
            key=lambda name:(evaluation['validation'][name]['mae'],evaluation['validation'][name]['rmse'],NAMES.index(name));base=min(NAMES[:2],key=key);winner=min(NAMES,key=key)
            wanted=base if winner in NAMES[2:] and evaluation['validation'][winner]['mae']>=evaluation['validation'][base]['mae']*.99 else winner
            assert evaluation['selected']==release['modelName']==wanted
            for key,val in release['metrics'].items():
                if evaluation['test'][wanted][key] is None:assert val is None
                else:close(val,evaluation['test'][wanted][key])
            assert release['sourceHashes']==[sha(a.bundle)] and release['datasetId']==id and release.get('targetId')==target
            for i,pred in enumerate(release['predictions']):assert pred['date']==(date.fromisoformat(release['dataAsOf'])+timedelta(days=i+1)).isoformat() and pred['value']>=0
            verified.append(dict(datasetId=id,targetId=target,taskId=task['id'],modelVersion=release['modelVersion'],modelName=wanted,metrics=release['metrics'],candidateSets=sets,forecastPoints=7,days=n,matchingPublishedTaskCount=1))
        check('four-new-web-model-releases-independent-labels-metrics-selection-and-seven-days',tasks=verified)
        get('/api/v1/reproduction/analysis?datasetId=REF_68c77e15513256_HISTORY',409)
        if a.local_dev:
            from teacher_import import local_environment,connection
            running=read(ROOT/'data/private/dev-launcher/running.json');assert running.get('databaseProfile')=='teacher-stage2'
            with connection(local_environment()) as db:
                with db.cursor() as cursor:
                    cursor.execute('SELECT metadata FROM reproduction_dataset WHERE id=%s',('REF_68c77e15513256_HISTORY',));old=json.loads(cursor.fetchone()[0]);assert old['active'] is False and old['supersededBy']==ref
                    cursor.execute('SELECT COUNT(*) FROM reproduction_observation WHERE dataset_id=%s',('REF_68c77e15513256_HISTORY',));assert cursor.fetchone()[0]==600
                    cursor.execute("SELECT COUNT(*) FROM reproduction_task WHERE dataset_id=%s AND status='SUCCEEDED'",('REF_68c77e15513256_HISTORY',));old_models=cursor.fetchone()[0];assert old_models>=1
            check('superseded-source-old-observations-and-old-model-retained-for-audit',oldReferenceRows=600,oldSuccessfulModels=old_models)
        evidence['passed']=True;evidence['exitCode']=0;save()
    except Exception as e:evidence['exitCode']=1;evidence['failureType']=type(e).__name__;save();raise
if __name__=='__main__':main()
