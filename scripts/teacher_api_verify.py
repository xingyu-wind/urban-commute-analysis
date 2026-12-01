"""Independent real-Java/MySQL source-aware analysis and training acceptance.

Never stores cookies, CSRF values, credentials or original observation payloads.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import hashlib
import http.cookiejar
import importlib.util
import json
import math
import os
from pathlib import Path
import time
import urllib.parse
import urllib.request
import sys

from teacher_import import ROOT, connection, local_environment


def equal(actual,expected):
    assert math.isclose(float(actual),float(expected),rel_tol=1e-9,abs_tol=1e-8), 'independent value mismatch'


def scalar_metrics(actual,predicted):
    error=[p-a for a,p in zip(actual,predicted)]
    mse=sum(e*e for e in error)/len(error)
    mean=sum(actual)/len(actual)
    ss=sum((a-mean)**2 for a in actual)
    return dict(mse=mse,rmse=math.sqrt(mse),mae=sum(abs(e) for e in error)/len(error),
                r2=None if ss==0 else 1-sum(e*e for e in error)/ss,sampleCount=len(error))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://127.0.0.1:8080')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--local-dev',action='store_true')
    parser.add_argument('--bundle',type=Path,default=ROOT/'data/private/teacher-stage1/normalized.json')
    parser.add_argument('--extra-bundle',type=Path,action='append',default=[])
    parser.add_argument('--analysis-only',action='store_true')
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    evidence=dict(status='RUNNING',checks=[],http=[],tasks=[],command=[sys.executable,*sys.argv],
                  codeSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    def save():
        (args.output/'summary.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    def check(name,**details):
        evidence['checks'].append(dict(check=name,passed=True,**details));save();print(name,flush=True)
    client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(method,path,body=None,form=False):
        headers={}
        if method=='POST':
            token=request('GET','/api/v1/auth/csrf')
            headers[token['headerName']]=token['token']
            headers['Content-Type']='application/x-www-form-urlencoded' if form else 'application/json'
            body=urllib.parse.urlencode(body).encode() if form else json.dumps(body or {}).encode()
        start=time.monotonic()
        with client.open(urllib.request.Request(args.base+path,data=body,headers=headers,method=method),timeout=240) as response:
            status=response.status;value=json.load(response)
        assert status==200
        if '/auth/' not in path:
            evidence['http'].append(dict(method=method,path=path,status=status,seconds=round(time.monotonic()-start,3)));save()
        return value
    def getanalysis(identity):
        return request('GET','/api/v1/reproduction/analysis?'+urllib.parse.urlencode(dict(datasetId=identity)))
    try:
        bundle=json.loads(args.bundle.read_text(encoding='utf-8'))
        evidence['bundleSha256']=hashlib.sha256(args.bundle.read_bytes()).hexdigest()
        bydataset=defaultdict(list)
        for row in bundle['observations']:bydataset[row['datasetId']].append(row)
        evidence['extraBundleSha256']={}
        for path in args.extra_bundle:
            extra=json.loads(path.read_text(encoding='utf-8'))
            evidence['extraBundleSha256'][str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
            for row in extra['observations']:bydataset[row['datasetId']].append(row)
        catalog=request('GET','/api/v1/reproduction/catalog')['datasets']
        catalogmap={d['id']:d for d in catalog}
        assert set(catalogmap).issubset(bydataset),'catalog contains a source absent from checked immutable bundles'
        missing=set(bydataset)-set(catalogmap)
        assert missing.issubset({'NYC_RECENT','NYC_HISTORY'}),'unexpected dataset omitted from visible catalog'
        env=local_environment() if args.local_dev else os.environ
        with connection(env) as db:
            with db.cursor() as c:
                c.execute('SELECT dataset_id,COUNT(*) FROM reproduction_observation WHERE withdrawn=FALSE GROUP BY dataset_id')
                counts=dict(c.fetchall())
        for identity in catalogmap:
            rows=bydataset[identity]
            assert counts[identity]==catalogmap[identity]['observationCount']==len(rows)
        check('catalog-mysql-bundle-counts',datasets=len(catalog),observations=sum(counts[k] for k in catalogmap),
              byDataset={k:counts[k] for k in catalogmap},supersededDatasets=sorted(missing))
        reference=next(d['id'] for d in bundle['datasets'] if d['id'].endswith('_HISTORY') and d['id'].startswith('REF_'))
        original=json.loads((ROOT/'data/private/teacher-reference-20261115/his_traffic_data.json').read_text(encoding='utf-8'))['rows']
        refrows=[r for r in original if r['city']==catalogmap[reference]['cityName']]
        independent=defaultdict(list)
        for r in refrows:
            stamp=r['collect_time'];independent[f'{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}'].append(float(r['congest_index']))
        api=getanalysis(reference)
        assert len(api['daily'])==len(independent)==60
        for day in api['daily']:
            values=independent[day['date']];equal(day['value'],sum(values)/len(values));assert day['count']==len(values)
        check('reference-60-business-day-independent-raw-means',datasetId=reference,days=60)
        ref_observations=bydataset[reference]
        for key,label,group_key in (
                ('weekdays','kind',lambda r:'周末' if date.fromisoformat(r['localDate']).weekday()>=5 else '工作日'),
                ('weekly','period',lambda r:f"{date.fromisoformat(r['localDate']).isocalendar().year}-W{date.fromisoformat(r['localDate']).isocalendar().week:02d}"),
                ('monthly','period',lambda r:r['localDate'][:7])):
            expected_groups=defaultdict(list)
            for row in ref_observations:expected_groups[group_key(row)].append(row['congestionIndex'])
            for point in api[key]:
                values=expected_groups[point[label]]
                equal(point['value'],sum(values)/len(values));assert point['count']==len(values)
        expected_severe={r['targetType']+':'+r['targetId'] for r in ref_observations if r['congestionIndex']>1.8}
        assert api['summary']['severeCount']==len(expected_severe)
        region_speed=defaultdict(list)
        for row in ref_observations:region_speed[row['targetId']].append(row['speedKmh'])
        ordered=sorted((sum(v)/len(v),target) for target,v in region_speed.items())[:20]
        assert len(api['slowestRegions'])==len(ordered)
        for point,(value,identity) in zip(api['slowestRegions'],ordered):
            assert point['id']==identity;equal(point['speed'],value)
        check('reference-weekend-ISO-week-month-severe-distinct-and-top20-independent',
              severeDistinctEntities=len(expected_severe),slowestRegionCount=len(ordered))
        assert not any(r.get('longitude') is not None for r in api['map']), 'unknown reference CRS must not be plotted as WGS84'
        road_datasets=[d['id'] for d in bundle['datasets'] if d['id'].startswith('REF_') and d['id'].endswith('_ROADS')]
        maximum=max(float(r['congestionIndex']) for identity in road_datasets for r in bydataset[identity])
        assert maximum>10
        visible_maximum=max(float(row['value']) for identity in road_datasets for row in getanalysis(identity)['roads'])
        equal(maximum,visible_maximum)
        check('reference-native-index-above-ten-retained-and-unknown-CRS-excluded',maximumIndex=maximum)
        for identity in ('CHICAGO_DAILY','CHICAGO_HOURLY','UCI_VOLUME'):
            rows=bydataset[identity]
            metric='volume' if identity=='UCI_VOLUME' else 'speedKmh'
            api=getanalysis(identity)
            daily=defaultdict(lambda:[0.,0])
            hourly=defaultdict(lambda:[0.,0])
            for row in rows:
                weight=row['sampleCount'];daily[row['localDate']][0]+=row[metric]*weight;daily[row['localDate']][1]+=weight
                if row.get('observedAt'):
                    key=row['observedAt'][11:13];hourly[key][0]+=row[metric]*weight;hourly[key][1]+=weight
            if identity=='CHICAGO_DAILY':
                # Integrated same-source workspace: primary day labels plus the
                # separately downloaded, overlapping February hourly observations.
                for row in bydataset['CHICAGO_HOURLY']:
                    weight=row['sampleCount'];key=row['observedAt'][11:13]
                    hourly[key][0]+=row[metric]*weight;hourly[key][1]+=weight
            for day in api['daily']:
                total,n=daily[day['date']];equal(day['value'],total/n);assert day['count']==n
            for hour in api['hourly']:
                total,n=hourly[hour['hour']];equal(hour['value'],total/n);assert hour['count']==n
            if identity=='CHICAGO_HOURLY':assert len(api['hourly'])==24
            if identity=='UCI_VOLUME':
                assert len(rows)==40575 and len({r['observedAt'] for r in rows})==40575
                assert sum(r['volume']==0 for r in rows)==2
            check(identity+'-daily-hourly-independent-weighted-recompute',rows=len(rows),days=len(api['daily']),hours=len(api['hourly']))
        for identity in ('CHICAGO_ROADS','CHICAGO_ROADS_7D','NYC_RECENT_V2' if 'NYC_RECENT_V2' in catalogmap else 'NYC_RECENT'):
            api=getanalysis(identity);slices=defaultdict(dict)
            for r in bydataset[identity]:
                if r['targetType']=='ROAD':slices[r.get('observedAt') or r['localDate']][r['targetId']]=r
            for point in api['mileage']:
                valid=[r for r in slices[point['time']].values() if (r.get('lengthKm') or 0)>0 and r.get('speedKmh') is not None]
                length=sum(r['lengthKm'] for r in valid)
                congested=sum(r['lengthKm'] for r in valid if r['speedKmh']<32.18688)
                equal(point['totalKm'],length);equal(point['congestedKm'],congested);equal(point['ratio'],congested/length)
            plotted=0
            for item in api['map']:
                if item.get('longitude') is not None:
                    assert item['coordinateSystem']=='WGS84'
                    assert -180<=item['longitude']<=180 and -90<=item['latitude']<=90;plotted+=1
            assert plotted>0
            check(identity+'-mileage-and-WGS84',slices=len(api['mileage']),plottedEntities=plotted,thresholdKmh=32.18688)
        if 'NYC_RECENT_V2' in catalogmap:
            api=getanalysis('NYC_RECENT_V2')
            assert all(r.get('travelMinutes') is None for r in api['roads'])
            check('NYC-unverified-travel-time-unit-not-converted-to-minutes')
        if not args.analysis_only:
            if args.local_dev:
                running=json.loads((ROOT/'data/private/dev-launcher/running.json').read_text(encoding='utf-8-sig'))
                spec=importlib.util.spec_from_file_location('acceptance_portable',Path(running['package'])/'launcher/portable.py')
                portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
                credentials=portable.credentials()['ADMIN']
            else:
                credentials=dict(username=os.environ['COMMUTE_VERIFY_USER'],password=os.environ['COMMUTE_VERIFY_PASSWORD'])
            request('POST','/api/v1/auth/login',credentials,True)
            del credentials
            for identity,target_id in ((reference,None),('CHICAGO_DAILY',None),('CHICAGO_DAILY','1'),('UCI_VOLUME',None)):
                path='/api/v1/operations/reproduction/forecast'
                body=dict(datasetId=identity)
                if target_id is not None:body['targetId']=target_id
                task=request('POST',path,body)
                duplicate=request('POST',path,body)
                assert task['id']==duplicate['id']
                deadline=time.monotonic()+600
                states=[]
                while task['status'] in ('WAITING','RUNNING') and time.monotonic()<deadline:
                    if not states or task['status']!=states[-1]:states.append(task['status'])
                    time.sleep(1)
                    task=request('GET','/api/v1/operations/reproduction/tasks/'+task['id'])
                assert task['status']=='SUCCEEDED','task did not succeed: '+str(task.get('error_code'))
                result=task['result'];evaluation=result['evaluation'];candidate_count=0
                for split in ('validation','test'):
                    assert set(evaluation[split])=={'naive','seasonal7','random_forest','xgboost'}
                    for name,stats in evaluation[split].items():
                        actual=[v for w in stats['windows'] for v in w['actual']]
                        predicted=[v for w in stats['windows'] for v in w['predictions']]
                        for key,value in scalar_metrics(actual,predicted).items():
                            if value is None:assert stats[key] is None
                            else:equal(stats[key],value)
                        candidate_count+=1
                for key in ('mse','rmse','mae','r2','sampleCount'):
                    assert result['metrics'][key]==evaluation['test'][result['modelName']][key]
                assert len(result['predictions'])==7
                for i,p in enumerate(result['predictions']):
                    assert date.fromisoformat(p['date'])==date.fromisoformat(result['dataAsOf'])+timedelta(days=i+1)
                release=request('GET','/api/v1/reproduction/forecast?'+urllib.parse.urlencode(body))['release']
                assert release['modelVersion']==result['modelVersion']
                if target_id is not None:
                    assert result['targetId']==target_id
                    assert task['target_id']==target_id
                    task_input=task['input']
                    expected={r['localDate']:r for r in bydataset[identity] if r['targetId']==target_id}
                    for row in task_input['series']:
                        equal(row['value'],expected[row['date']]['speedKmh'])
                with connection(env) as db:
                    with db.cursor() as c:
                        c.execute('SELECT status,result FROM reproduction_task WHERE id=%s',(task['id'],))
                        persisted_status,persisted_result=c.fetchone()
                        assert persisted_status=='SUCCEEDED' and json.loads(persisted_result)['modelVersion']==result['modelVersion']
                evidence['tasks'].append(dict(datasetId=identity,targetId=target_id,taskId=task['id'],states=states+['SUCCEEDED'],duplicateTaskSameId=True,
                    modelName=result['modelName'],modelVersion=result['modelVersion'],metrics=result['metrics'],candidateMetricSets=candidate_count,
                    dataAsOf=result['dataAsOf'],dataCutoff=result['dataCutoff'],publishedAt=result['publishedAt'],forecastPoints=7,persisted=True))
                check(identity+('-target-'+target_id if target_id else '')+'-real-http-training-persistence-four-metrics-seven-days',candidateMetricSets=candidate_count)
        evidence['status']='PASS';evidence['exitCode']=0;save()
    except Exception as error:
        evidence['status']='FAIL';evidence['exitCode']=1;evidence['failure']=dict(type=type(error).__name__,message=str(error) if isinstance(error,AssertionError) else 'See local service logs; secrets omitted')
        save();raise


if __name__=='__main__':main()
