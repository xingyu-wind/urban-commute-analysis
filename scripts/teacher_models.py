"""Reproduce teacher/Chicago/UCI short-history fits from cached original inputs."""
from __future__ import annotations
import argparse
from collections import defaultdict
import csv
from datetime import date, timedelta
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ml'))
from teacher_forecast import train_series, write


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def longest_segment(rows):
    segments=[]
    for row in sorted(rows,key=lambda x:x['date']):
        if not segments or date.fromisoformat(row['date']) != date.fromisoformat(segments[-1][-1]['date'])+timedelta(days=1):
            segments.append([])
        segments[-1].append(row)
    return max(segments,key=lambda x:(len(x),x[-1]['date']))


def prepare(output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    tasks=[]
    p=ROOT/'data/private/teacher-reference-20261115/his_traffic_data.json'
    groups=defaultdict(lambda:defaultdict(list))
    raw=json.loads(p.read_text(encoding='utf-8'))['rows']
    for row in raw:
        groups[row['city']][row['collect_time']].append(float(row['congest_index']))
    for i,(city,days) in enumerate(groups.items()):
        series=[dict(date=f'{d[:4]}-{d[4:6]}-{d[6:8]}',value=sum(v)/len(v),sampleCount=len(v)) for d,v in sorted(days.items())]
        tasks.append(dict(series=series,identity=dict(cityId=f'teacher-{i+1:02}',cityName=city,datasetId='teacher-reference-20261115',
                          taskType='city_daily_reference_index',unit='index',timezone='Asia/Shanghai',
                          sourceType='teacher_reference_unverified',sourceHashes=[sha(p)],
                          aggregation='arithmetic mean of area observations per business day; not vehicle weighted')))
    p=ROOT/'data/private/source-completion-20261115/chicago-region-daily-90d/page-0000.json'
    groups=defaultdict(list)
    for row in json.loads(p.read_text(encoding='utf-8')):
        groups[row['region_id']].append(dict(date=row['bucket'][:10],value=float(row['speed_sum'])/int(row['sample_count']),sampleCount=int(row['sample_count'])))
    for region,rows in sorted(groups.items(),key=lambda x:int(x[0])):
        tasks.append(dict(series=longest_segment(rows),identity=dict(cityId='chicago',regionId=region,datasetId='chicago-region-daily-90d',
                          taskType='region_daily_speed',unit='mph',timezone='America/Chicago',sourceType='official_open_data',
                          sourceHashes=[sha(p)],aggregation='official speed_sum / sample_count; longest consecutive daily segment; no imputation')))
    p=ROOT/'data/private/source-review-20261115/uci-metro-traffic-volume.zip'
    with zipfile.ZipFile(p) as z:
        raw=list(csv.DictReader(io.StringIO(gzip.decompress(z.read('Metro_Interstate_Traffic_Volume.csv.gz')).decode())))
    unique={}
    conflicts=[]
    for row in raw:
        key,value=row['date_time'],int(row['traffic_volume'])
        if key in unique and unique[key] != value:
            conflicts.append(key)
        unique[key]=value
    if conflicts:
        raise ValueError('conflicting labels at identical hour: '+str(len(conflicts)))
    days=defaultdict(list)
    hours=defaultdict(list)
    weekday=defaultdict(list)
    for stamp,value in sorted(unique.items()):
        days[stamp[:10]].append(value)
        hours[int(stamp[11:13])].append(value)
        weekday['weekend' if date.fromisoformat(stamp[:10]).weekday()>=5 else 'weekday'].append(value)
    complete=[dict(date=d,value=sum(v),sampleCount=24) for d,v in sorted(days.items()) if len(v)==24]
    selected=longest_segment(complete)
    identity=dict(cityId='minneapolis-i94',datasetId='uci-metro-traffic-volume',taskType='station_daily_volume',unit='vehicles/day',
                  timezone='America/Chicago',sourceType='official_open_data',sourceHashes=[sha(p)],
                  sourceUrl='https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume',license='CC BY 4.0',
                  authors='John Hogue',licenseUrl='https://creativecommons.org/licenses/by/4.0/',doi='10.24432/C5X60B',
                  aggregation='deduplicate equal hourly traffic labels across weather rows; sum 24 unique source-local hours only; longest complete daily segment')
    tasks.append(dict(series=selected,identity=identity))
    report=dict(sourceHashes=[sha(p)],rawRows=len(raw),uniqueHours=len(unique),duplicateWeatherRows=len(raw)-len(unique),
                conflictingHours=len(conflicts),zeroVolumeHours=sum(v==0 for v in unique.values()),completeDays=len(complete),
                incompleteDays=len(days)-len(complete),selectedDays=len(selected),selectedFrom=selected[0]['date'],selectedTo=selected[-1]['date'],
                missingLabelPolicy='no interpolation or replacement, zero observations retained',
                timezonePolicy='source local civil timestamps; no invented UTC offset; 24 unique labels required for daily sum',
                hourlyProfile=[dict(hour=h,value=sum(v)/len(v),sampleCount=len(v)) for h,v in sorted(hours.items())],
                weekdayWeekend=[dict(period=d,value=sum(v)/len(v),sampleCount=len(v)) for d,v in weekday.items()],
                provenance=identity)
    write(output/'uci-quality.json',report)
    write(output/'uci-clean-hourly.json',[dict(localTime=t,trafficVolume=v) for t,v in sorted(unique.items())])
    for task in tasks:
        name=task['identity']['cityId']+'-'+task['identity'].get('regionId','daily')
        write(output/(name+'.json'),task)
    write(output/'manifest.json',dict(tasks=[dict(file=t['identity']['cityId']+'-'+t['identity'].get('regionId','daily')+'.json',
        identity=t['identity'],days=len(t['series'])) for t in tasks],uciQuality='uci-quality.json'))
    return tasks


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--train',action='store_true')
    parser.add_argument('--all',action='store_true',help='fit all 15 teacher cities and all 29 Chicago regions; default first of each plus UCI')
    args=parser.parse_args()
    output=Path(args.output)
    tasks=prepare(output/'inputs')
    summaries=[]
    seen=set()
    for task in tasks:
        kind=task['identity']['taskType']
        if not args.train or (not args.all and kind in seen):
            continue
        seen.add(kind)
        name=task['identity']['cityId']+'-'+task['identity'].get('regionId','daily')
        result=train_series(task['series'],task['identity'],output/'runs'/name)
        summaries.append({key:result[key] for key in ('cityId','datasetId','taskType','modelName','modelVersion','metrics','dataAsOf','dataCutoff')})
        print(name,result['modelName'],json.dumps(result['metrics']),flush=True)
    write(output/'summary.json',summaries)


if __name__=='__main__':
    main()
