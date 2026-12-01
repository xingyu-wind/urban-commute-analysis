"""Stage-2 independent chronology/metric checks and corrected-source actual fits.

No model pickle is loaded. Source caches and trained weights stay in data/private;
small acceptance summaries can be copied into the stage-2 evidence directory.
"""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
from datetime import date,datetime,timedelta,timezone
import gzip,hashlib,io,json,math
from pathlib import Path
import statistics,sys,zipfile

ROOT=Path(__file__).resolve().parents[1]
NAMES=('naive','seasonal7','random_forest','xgboost')

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def close(a,b):return math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-8)

def verify_runs(root):
    checks=[];label_checks=0
    for path in sorted((Path(root)/'runs').glob('*/run.json')):
        run=read(path);folder=path.parent;training=read(folder/'training-input.json');evaluation=read(folder/'evaluation.json')
        series=training['series'];n=len(series);start=date.fromisoformat(series[0]['date']);values=[r['value'] for r in series]
        assert n>=49
        for i,row in enumerate(series):assert row['date']==(start+timedelta(days=i)).isoformat()
        boundaries=evaluation['boundaries']
        for k,index in [('trainEnd',n-29),('validationStart',n-28),('validationEnd',n-15),('testStart',n-14),('testEnd',n-1)]:
            assert boundaries[k]==series[index]['date']
        assert boundaries['trainEnd']<boundaries['validationStart']<=boundaries['validationEnd']<boundaries['testStart']
        for split,origins in [('validation',(n-28,n-21)),('test',(n-14,n-7))]:
            assert set(evaluation[split])==set(NAMES)
            for model,stats in evaluation[split].items():
                actual=[];predicted=[];assert len(stats['windows'])==2
                for origin,window in zip(origins,stats['windows']):
                    assert window['origin']==series[origin]['date']
                    assert window['fittedThrough']==series[origin-1]['date']
                    assert window['trainingSampleCount']==origin-7
                    assert len(window['actual'])==len(window['predictions'])==7
                    assert all(close(a,b) for a,b in zip(window['actual'],values[origin:origin+7]))
                    label_checks+=7;actual+=window['actual'];predicted+=window['predictions']
                errors=[p-a for a,p in zip(actual,predicted)];sse=sum(e*e for e in errors);mean=sum(actual)/len(actual)
                total=sum((a-mean)**2 for a in actual)
                expected={'mse':sse/14,'rmse':math.sqrt(sse/14),'mae':sum(abs(e) for e in errors)/14,
                          'r2':None if total==0 else 1-sse/total,'sampleCount':14}
                for key,value in expected.items():assert stats[key] is None if value is None else close(stats[key],value)
        key=lambda name:(evaluation['validation'][name]['mae'],evaluation['validation'][name]['rmse'],NAMES.index(name))
        base=min(NAMES[:2],key=key);winner=min(NAMES,key=key)
        selected=base if winner in NAMES[2:] and evaluation['validation'][winner]['mae']>=evaluation['validation'][base]['mae']*.99 else winner
        assert run['modelName']==evaluation['selected']==selected
        for key,value in run['metrics'].items():assert evaluation['test'][selected][key] is None if value is None else close(evaluation['test'][selected][key],value)
        assert run['dataAsOf']==series[-1]['date'] and run['dataCutoff']==(start+timedelta(days=n)).isoformat()
        assert len(run['predictions'])==7
        for i,pred in enumerate(run['predictions']):
            assert pred['date']==(start+timedelta(days=n+i)).isoformat() and math.isfinite(pred['value']) and pred['value']>=0
        for name,digest in run['artifacts'].items():assert sha(folder/name)==digest
        checks.append(dict(task=folder.name,cityId=run['cityId'],datasetId=run['datasetId'],targetId=run.get('targetId',run.get('regionId')),
                           modelName=selected,modelVersion=run['modelVersion'],metrics=run['metrics'],dataAsOf=run['dataAsOf'],dataCutoff=run['dataCutoff']))
    assert checks
    return dict(passed=True,runs=len(checks),candidateMetricSets=len(checks)*8,heldOutLabelComparisons=label_checks,forecastPoints=len(checks)*7,
                method='independent scalar metrics and selection, input-window labels, date boundaries and artifact SHA; no pickle deserialization',
                selectedModels=dict(Counter(r['modelName'] for r in checks)),details=checks)

def longest(rows):
    segments=[]
    for row in sorted(rows,key=lambda r:r['date']):
        if not segments or date.fromisoformat(row['date'])!=date.fromisoformat(segments[-1][-1]['date'])+timedelta(days=1):segments.append([])
        segments[-1].append(row)
    return max(segments,key=lambda x:(len(x),x[-1]['date']))

def uci_quality(bundle):
    path=ROOT/'data/private/source-review-20261115/uci-metro-traffic-volume.zip'
    with zipfile.ZipFile(path) as z:raw=list(csv.DictReader(io.StringIO(gzip.decompress(z.read('Metro_Interstate_Traffic_Volume.csv.gz')).decode())))
    labels=defaultdict(set)
    for row in raw:labels[row['date_time']].add(int(row['traffic_volume']))
    assert not any(len(values)!=1 for values in labels.values())
    unique={stamp:next(iter(values)) for stamp,values in labels.items()}
    cached={r['observedAt'].replace('T',' '):r['volume'] for r in bundle['observations'] if r['datasetId']=='UCI_VOLUME'}
    assert cached==unique
    days=defaultdict(dict)
    for stamp,value in sorted(unique.items()):days[stamp[:10]][stamp[11:13]]=value
    complete=[dict(date=d,value=sum(hours.values()),sampleCount=24) for d,hours in sorted(days.items()) if set(hours)=={str(h).zfill(2) for h in range(24)}]
    selected=longest(complete);times=sorted(datetime.fromisoformat(t) for t in unique)
    quality=dict(passed=True,rawRows=len(raw),uniqueHours=len(unique),duplicateWeatherRows=len(raw)-len(unique),conflictingHours=0,
                 zeroVolumeHours=sum(v==0 for v in unique.values()),missingHours=sum(max(0,int((b-a).total_seconds()/3600)-1) for a,b in zip(times,times[1:])),
                 completeDays=len(complete),incompleteDays=len(days)-len(complete),selectedDays=len(selected),selectedFrom=selected[0]['date'],selectedTo=selected[-1]['date'],
                 rawZipSha256=sha(path),selectedSeriesSha256=hashlib.sha256(json.dumps(selected,sort_keys=True).encode()).hexdigest(),
                 policy='source local civil hour labels; equal weather duplicates counted once, zero retained; no interpolation; sum 24 distinct hours and use longest consecutive segment')
    assert (quality['rawRows'],quality['uniqueHours'],quality['duplicateWeatherRows'],quality['zeroVolumeHours'],quality['selectedDays'])==(48204,40575,7629,2,79)
    return selected,quality

def prepare_tasks(bundle_path,output):
    data=read(bundle_path);datasets={d['id']:d for d in data['datasets']};groups=defaultdict(list)
    for row in data['observations']:groups[row['datasetId']].append(row)
    source_hash=sha(bundle_path);tasks=[]
    def identity(d,**extra):
        return dict(cityId=d['cityId'],cityName=d['cityName'],datasetId=d['id'],sourceType=d['sourceType'],timezone=d['timezone'],unit=d['unit'],
                    sourceHashes=[source_hash],originalSourceHashes=[r['sha256'] for r in data['sourceFiles']],sourceBundleSha256=source_hash,**extra)
    for d in data['datasets']:
        logical=d.get('logicalDatasetId',d['id'])
        if logical.startswith('REF_') and logical.endswith('_HISTORY'):
            daily=defaultdict(list)
            for row in groups[d['id']]:daily[row['localDate']].append(row)
            series=[dict(date=day,value=sum(r['congestionIndex']*r['sampleCount'] for r in rows)/sum(r['sampleCount'] for r in rows),sampleCount=sum(r['sampleCount'] for r in rows)) for day,rows in sorted(daily.items())]
            tasks.append(dict(name=d['id'],series=longest(series),identity=identity(d,taskType='city_daily_reference_index',logicalDatasetId=logical,aggregation='sampleCount-weighted daily area mean; reference sampleCount=1')))
        elif logical=='CHICAGO_DAILY':
            regions=defaultdict(list)
            for row in groups[d['id']]:regions[row['targetId']].append(row)
            for region,rows in sorted(regions.items(),key=lambda pair:int(pair[0])):
                series=[dict(date=r['localDate'],value=r['speedKmh'],sampleCount=r['sampleCount']) for r in rows]
                tasks.append(dict(name=d['id']+'-region-'+region,series=longest(series),identity=identity(d,taskType='region_daily_speed',logicalDatasetId=logical,targetId=region,aggregation='official per-region daily estimate in km/h; longest consecutive daily labels')))
    series,quality=uci_quality(data);d=datasets['UCI_VOLUME'];ident=identity(d,taskType='station_daily_volume',authors='John Hogue',doi='10.24432/C5X60B',license='CC BY 4.0',aggregation='deduplicate equal source-local hour labels; sum complete 24-hour days; longest consecutive segment')
    ident['unit']='辆/日';tasks.append(dict(name='UCI_VOLUME-daily',series=series,identity=ident));write(output/'uci-quality.json',quality)
    assert len(tasks)==45
    for task in tasks:write(output/'inputs'/(task['name']+'.json'),{k:task[k] for k in ('series','identity')})
    return tasks

def train_all(bundle,output):
    sys.path.insert(0,str(ROOT/'ml'));import teacher_forecast as module
    tasks=prepare_tasks(bundle,output);trace={'actualMlFits':0,'fitByAlgorithm':Counter(),'predictionCalls':0,'recursiveMlFeatureRows':0,'baselineStepsVerified':0}
    original_fit,original_predict=module.fit,module.predict
    def traced_fit(name,values,start):
        result=original_fit(name,values,start)
        if name in NAMES[2:]:trace['actualMlFits']+=1;trace['fitByAlgorithm'][name]+=1
        return result
    def traced_predict(name,model,history,first_day):
        trace['predictionCalls']+=1;seen=[];stored=None;had_instance_predict=False
        if model is not None:
            had_instance_predict='predict' in model.__dict__
            stored=model.predict
            def observe(array,*args,**kwargs):
                prediction=stored(array,*args,**kwargs);seen.append((array.tolist()[0],float(prediction[0])));return prediction
            model.predict=observe
        try:forecast=original_predict(name,model,history,first_day)
        finally:
            if model is not None:
                if had_instance_predict:model.predict=stored
                else:del model.predict
        past=list(history)
        for i,value in enumerate(forecast):
            if model is None:
                assert close(value,max(0,past[-1] if name=='naive' else past[-7]));trace['baselineStepsVerified']+=1
            else:
                features,predicted=seen[i];day=first_day+timedelta(days=i);expected=list(past[-7:])+[statistics.mean(past[-7:]),statistics.pstdev(past[-7:]),day.weekday(),int(day.weekday()>=5),day.month,math.sin(2*math.pi*day.timetuple().tm_yday/365.2425),math.cos(2*math.pi*day.timetuple().tm_yday/365.2425)]
                assert len(features)==len(expected) and all(close(a,b) for a,b in zip(features,expected));assert close(value,max(0,predicted));trace['recursiveMlFeatureRows']+=1
            past.append(value)
        return forecast
    module.fit,module.predict=traced_fit,traced_predict
    try:
        for task in tasks:
            result=module.train_series(task['series'],task['identity'],output/'runs'/task['name'])
            print(task['name'],result['modelName'],flush=True)
    finally:module.fit,module.predict=original_fit,original_predict
    result=verify_runs(output);result['trace']=trace;result['sourceBundleSha256']=sha(bundle);result['trainedInStage2']=True
    result['codeSha256']={'teacher_forecast.py':sha(ROOT/'ml/teacher_forecast.py'),'teacher_stage2_models_verify.py':sha(Path(__file__))}
    write(output/'verification.json',result);write(output/'fit-trace.json',trace);return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--existing',type=Path);p.add_argument('--bundle',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('Output must be a new directory')
    a.output.mkdir(parents=True)
    if a.bundle:r=train_all(a.bundle,a.output)
    elif a.existing:r=verify_runs(a.existing);r['baselineOnly']=True;r['codeSha256']=sha(Path(__file__));write(a.output/'verification.json',r)
    else:p.error('--bundle or --existing is required')
    print(json.dumps({k:v for k,v in r.items() if k!='details'},ensure_ascii=True))
if __name__=='__main__':main()
