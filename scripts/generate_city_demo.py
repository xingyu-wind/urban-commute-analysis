"""Original deterministic synthetic_test CSVs. No saved forecasts or borrowed data."""
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import math
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'frontend/public/demo'
FIELDS = ['city_id','city_name','dataset_id','dataset_version','source_type','speed_unit','congestion_unit','timezone','sampling',
          'target_type','observed_at','collected_at','avg_speed_kmh','congestion_index']


def generate():
    DEST.mkdir(parents=True,exist_ok=True)
    evidence={}
    for variant in ('alpha','beta'):
        rng=random.Random(20261020 if variant=='alpha' else 20261106)
        rows=[]
        for i in range(1092):
            day=datetime(2023,10,23,tzinfo=timezone.utc)+timedelta(days=i)
            center=(4.4+(.85 if day.weekday()<5 else -1)+.7*math.sin(2*math.pi*i/365.2425)+.18*math.sin(2*math.pi*i/28)
                    if variant=='alpha' else 2.7+(-.4 if day.weekday()<5 else 1.4)+.5*math.cos(2*math.pi*i/365.2425)+.001*i)
            for hour in (0,6,12,18):
                observed=day+timedelta(hours=hour,minutes=rng.randrange(1,45))
                value=round(center+rng.gauss(0,.2)+(.25 if hour in (6,18) else -.25),2)
                rows.append(dict(zip(FIELDS,[f'demo-{variant}',f'原创合成{variant.upper()}城',f'demo-{variant}-v1','1','synthetic_test','km/h','0-10','UTC','four-6h-slots',
                    'CITY',observed.isoformat().replace('+00:00','Z'),(observed+timedelta(minutes=1)).isoformat().replace('+00:00','Z'),f'{65-4*value:.2f}',f'{value:.2f}'])))
        write(DEST/f'{variant}-synthetic.csv',rows)
        evidence[variant]=dict(rows=len(rows),days=1092,first=rows[0]['observed_at'],last=rows[-1]['observed_at'],
            meanSpeed=str(sum(Decimal(r['avg_speed_kmh']) for r in rows)/len(rows)),
            meanCongestion=str(sum(Decimal(r['congestion_index']) for r in rows)/len(rows)),
            lastDayMean=str(sum(Decimal(r['congestion_index']) for r in rows[-4:])/4))
        if variant=='alpha':
            write(DEST/'template.csv',rows[:4])
            bad=[dict(r) for r in rows[:12]]
            for r in bad: r.update(city_id='demo-problem',city_name='原创合成问题城',dataset_id='demo-problem-v1')
            bad.append(dict(bad[0]))
            bad[1]['avg_speed_kmh']='';bad[2]['observed_at']='invalid-time';bad[3]['congestion_index']='11'
            write(DEST/'problem-synthetic.csv',bad)
    evidence['problem']=dict(rows=13,accepted=9,duplicates=1,rejected=3,missing=1,importStatus='REJECTED_ENTIRE_FILE')
    (DEST/'expected.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(evidence,ensure_ascii=False))


def write(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    if path.stat().st_size>2*1024*1024: raise ValueError('demo exceeds upload bound')


if __name__=='__main__': generate()
