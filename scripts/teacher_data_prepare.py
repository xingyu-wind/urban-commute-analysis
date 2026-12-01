"""Reproducible source-specific traffic adapters; never executes the teacher SQL dump."""
from __future__ import annotations
import argparse, collections, csv, datetime as dt, gzip, hashlib, io, json, math, pathlib, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
MILES = 1.609344

def number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def token(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:14]

def chicago_region_membership(coordinates, regions):
    """Match the whole supplied segment to official Traffic Tracker rectangles.

    A straight line between endpoints stays inside a convex rectangle. We never
    assign by a street name, nearest region, or midpoint when a segment crosses
    an edge. Multiple containing source regions are retained explicitly.
    """
    if not coordinates or len(coordinates)<2:
        return []
    return sorted((str(key) for key,r in regions.items()
        if all(float(r['west'])<=lon<=float(r['east']) and
               float(r['south'])<=lat<=float(r['north']) for lon,lat in coordinates)),key=int)

def prepare(output: pathlib.Path):
    output.mkdir(parents=True, exist_ok=False)
    datasets, entities, observations, sources, quality = {}, {}, [], [], {}

    def read(relative):
        path = ROOT / relative
        sources.append(dict(path=relative, sha256=digest(path), bytes=path.stat().st_size))
        obj = json.loads(path.read_text(encoding='utf-8'))
        return obj['rows'] if isinstance(obj, dict) and 'rows' in obj else obj

    def dataset(id, city, name, source, timezone, metric, unit, **extra):
        datasets.setdefault(id, dict(id=id, cityId=city, cityName=extra.pop('cityName',city), name=name,
                                   sourceType=source, timezone=timezone, metric=metric, unit=unit, **extra))

    def entity(ds, id, name, kind, parent=None, lon=None, lat=None, **extra):
        entities.setdefault((ds,id),dict(datasetId=ds,id=id,name=name,targetType=kind,parentId=parent,
                                        longitude=lon,latitude=lat,**extra))

    def add(ds, kind, target, date, raw, rowid, **fields):
        d = datasets[ds]
        record = dict(id=token(ds+'|'+str(rowid)),datasetId=ds, cityId=d['cityId'],targetType=kind,
                      targetId=target,localDate=date,observedAt=None,timezone=d['timezone'],grain='DAY',
                      speedKmh=None,congestionIndex=None,volume=None,lengthKm=None,congestedLengthKm=None,
                      travelTimeSeconds=None,sampleCount=1,longitude=None,latitude=None,sourceRowId=str(rowid),raw=raw)
        record.update(fields)
        observations.append(record)

    def point(text):
        try:
            x,y = map(float,text.split(',')[:2])
            return (x,y) if -180<=x<=180 and -90<=y<=90 else (None,None)
        except (ValueError,TypeError,AttributeError):
            return None,None

    private='data/private/'
    for table in ('his_traffic_data','district_traffic_data','road_traffic_data'):
        rows=read(private+'teacher-reference-20261115/'+table+'.json')
        q=quality[table]=dict(input=len(rows),accepted=0,rejected=0,quarantinedOptional=collections.Counter())
        for r in rows:
            city=r['city']; cityid='REF_'+token(city)
            ds=cityid+'_'+{'his_traffic_data':'HISTORY','district_traffic_data':'REGIONS','road_traffic_data':'ROADS'}[table]
            dataset(ds,cityid,city+' · '+{'his_traffic_data':'日级历史','district_traffic_data':'行政区快照','road_traffic_data':'道路快照'}[table],
                    'teacher_reference_unverified','Asia/Shanghai','congestionIndex','指数',cityName=city,
                    metricDefinition='原始参考指数，保留量表；不裁剪上限',severeThreshold=1.8,coordinateSystem='source_unknown',
                    lengthUnitVerification='unverified',lengthPolicy='Raw length/congest_length retained; physical lengths and derived travel time unknown')
            speed=number(r.get('avg_speed',r.get('speed'))); index=number(r.get('congest_index',r.get('traffic_index')))
            if speed is None or speed<0 or index is None or index<0:
                q['rejected']+=1; continue
            for key in ('flow_ratio','congest_ratio'):
                if key in r and (number(r[key]) is None or number(r[key])<0): q['quarantinedOptional'][key]+=1
            if table=='his_traffic_data':
                target='AREA_'+r['area_id']; kind='REGION'; date=dt.datetime.strptime(r['collect_time'],'%Y%m%d').date().isoformat()
                name=r['area_name']; timestamp=None; p=point(r.get('center_point'))
            elif table=='district_traffic_data':
                target='DIST_'+r['dist_code']+'_'+r['road_type']; kind='REGION'; parsed=dt.datetime.strptime(r['time_human'],'%Y%m%d%H%M'); date=parsed.date().isoformat()
                name=r['dist_name']; timestamp=parsed.isoformat(); p=point(r.get('center_point'))
            else:
                target='ROAD_'+r['baidu_id']; kind='ROAD'; parsed=dt.datetime.strptime(r['record_time'],'%Y%m%d%H%M'); date=parsed.date().isoformat()
                name=r['road_name']; timestamp=parsed.isoformat(); p=point(r.get('location'))
            entity(ds,target,name,kind,lon=p[0],lat=p[1],coordinateSystem='source_unknown')
            # Unknown coordinate reference cannot be presented as WGS84; retained in raw/entity only.
            add(ds,kind,target,date,r,r['id'],speedKmh=speed,congestionIndex=index,
                lengthKm=None,congestedLengthKm=None,travelTimeSeconds=None,
                observedAt=timestamp,grain='DAY' if timestamp is None else 'INSTANT')
            q['accepted']+=1

    base=private+'source-completion-20261115/'
    regionraw=read(base+'chicago-region-sample.json')
    regions={r['region_id']:r for r in regionraw}
    for dsname,filename,grain in [('CHICAGO_DAILY','chicago-region-daily-90d/page-0000.json','DAY'),
                                 ('CHICAGO_HOURLY','chicago-region-hourly-28d-v2/page-0000.json','HOUR'),
                                 ('CHICAGO_REGIONS','chicago-region-sample.json','INSTANT')]:
        dataset(dsname,'CHICAGO',{'DAY':'芝加哥区域日趋势','HOUR':'芝加哥区域小时规律','INSTANT':'芝加哥区域观测'}[grain],
                'official_public_historical','America/Chicago','speedKmh','km/h',cityName='芝加哥',
                metricDefinition='CTA GPS probe based congestion speed estimate; mph × 1.609344',
                severeSpeedKmh=16.09344,congestedSpeedKmh=32.18688,coordinateSystem='WGS84')
        rows=regionraw if grain=='INSTANT' else read(base+filename)
        quality[dsname]=dict(input=len(rows),accepted=0,rejected=0)
        for i,r in enumerate(rows):
            speed=number(r.get('speed_mph',r.get('speed')))
            if speed is None or speed<0: quality[dsname]['rejected']+=1; continue
            meta=regions[r['region_id']]; target=r['region_id']
            lon=(float(meta['west'])+float(meta['east']))/2; lat=(float(meta['south'])+float(meta['north']))/2
            entity(dsname,target,meta['region'],'REGION',lon=lon,lat=lat,west=number(meta['west']),east=number(meta['east']),
                   north=number(meta['north']),south=number(meta['south']),coordinateSystem='WGS84')
            timestamp=r.get('time',r.get('bucket'))
            if grain=='HOUR': timestamp=timestamp[:11]+str(int(r['hour'])).zfill(2)+':00:00'
            add(dsname,'REGION',target,timestamp[:10],r,r.get('record_id',i),speedKmh=speed*MILES,
                observedAt=None if grain=='DAY' else timestamp,grain=grain,sampleCount=int(r.get('sample_count',1)),
                longitude=lon,latitude=lat,speedSumKmh=number(r.get('speed_sum'))*MILES if 'speed_sum' in r else speed*MILES)
            quality[dsname]['accepted']+=1

    ds='CHICAGO_ROADS'
    dataset(ds,'CHICAGO','芝加哥道路观测','official_public_historical','America/Chicago','speedKmh','km/h',cityName='芝加哥',
            metricDefinition='mph × 1.609344; observed-road length share below 20mph; severe below 10mph',
            severeSpeedKmh=16.09344,congestedSpeedKmh=32.18688,coordinateSystem='WGS84',
            coverage='2025-03-03 00:01:03–00:40:05 sampled prefix; not a complete day')
    rows=read(base+'chicago-segment-sample.json'); quality[ds]=dict(input=len(rows),accepted=0,rejected=0,missingSpeed=0)
    for r in rows:
        speed=number(r['speed'])
        if speed is None or speed<0: quality[ds]['rejected']+=1; quality[ds]['missingSpeed']+=1; continue
        lon=(float(r['start_longitude'])+float(r['end_longitude']))/2; lat=(float(r['start_latitude'])+float(r['end_latitude']))/2
        target=r['segment_id']; length=number(r['length'])*MILES
        entity(ds,target,r['street']+' '+r['direction']+' · '+r['from_street']+' → '+r['to_street'],'ROAD',lon=lon,lat=lat,
               coordinates=[[float(r['start_longitude']),float(r['start_latitude'])],[float(r['end_longitude']),float(r['end_latitude'])]],coordinateSystem='WGS84')
        add(ds,'ROAD',target,r['time'][:10],r,r['record_id'],observedAt=r['time'],grain='INSTANT',
            speedKmh=speed*MILES,lengthKm=length,travelTimeSeconds=length/(speed*MILES)*3600 if speed>0 else None,
            longitude=lon,latitude=lat)
        quality[ds]['accepted']+=1

    # Complete bounded download: three explicitly selected segments over seven days.
    complete_path=ROOT/base/'chicago-segments-7d'
    if complete_path.exists():
        manifest=json.loads((complete_path/'manifest.json').read_text(encoding='utf-8'))
        if not manifest.get('complete'): raise ValueError('Incomplete seven-day road source')
        ds='CHICAGO_ROADS_7D'
        dataset(ds,'CHICAGO','芝加哥道路七日','official_public_historical','America/Chicago','speedKmh','km/h',cityName='芝加哥',
                metricDefinition='Complete selected-segment window; mph × 1.609344; length share below 20mph; severe below 10mph',
                severeSpeedKmh=16.09344,congestedSpeedKmh=32.18688,coordinateSystem='WGS84',
                coverage='2025-02-01 inclusive to 2025-02-08 exclusive; segments 127,129,133; missing -1 estimates excluded')
        quality[ds]=dict(input=0,accepted=0,rejected=0)
        for page in sorted(complete_path.glob('page-*.json')):
            rows=read(str(page.relative_to(ROOT)).replace('\\','/')); quality[ds]['input']+=len(rows)
            for r in rows:
                speed=number(r['speed'])
                if speed is None or speed<0: quality[ds]['rejected']+=1; continue
                lon=(float(r['start_longitude'])+float(r['end_longitude']))/2; lat=(float(r['start_latitude'])+float(r['end_latitude']))/2
                target=r['segment_id']; length=number(r['length'])*MILES
                entity(ds,target,r['street']+' '+r['direction']+' · '+r['from_street']+' → '+r['to_street'],'ROAD',lon=lon,lat=lat,
                       coordinates=[[float(r['start_longitude']),float(r['start_latitude'])],[float(r['end_longitude']),float(r['end_latitude'])]],coordinateSystem='WGS84')
                add(ds,'ROAD',target,r['time'][:10],r,r['record_id'],observedAt=r['time'],grain='INSTANT',
                    speedKmh=speed*MILES,lengthKm=length,travelTimeSeconds=length/(speed*MILES)*3600 if speed>0 else None,
                    longitude=lon,latitude=lat)
                quality[ds]['accepted']+=1

    for ds,filename in [('NYC_RECENT','nyc/recent-2000.json'),('NYC_HISTORY','nyc/link-4362250-20260901-20261101.json')]:
        dataset(ds,'NEW_YORK','纽约道路'+('历史' if ds.endswith('HISTORY') else '观测'),'official_public_historical','America/New_York',
                'speedKmh','km/h',cityName='纽约',metricDefinition='Speed mph interpreted using the original Stanford CS224W research authors; × 1.609344. Official field metadata does not declare units.',coordinateSystem='WGS84',
                unitVerification='research_source_not_official',speedUnitEvidence='https://medium.com/stanford-cs224w/using-a-spatial-temporal-graph-attention-network-and-dot-traffic-sensor-data-to-predict-nyc-traffic-d4301693a953',
                travelTimeSourceUnit='unverified',travelTimePolicy='raw travel_time retained; excluded from physical time metrics')
        rows=read(base+filename); quality[ds]=dict(input=len(rows),accepted=0,rejected=0,duplicate=0); seen=set()
        for r in rows:
            timestamp=r['data_as_of']; target=r['link_id']; key=(target,timestamp)
            if key in seen: quality[ds]['duplicate']+=1; continue
            seen.add(key); speed=number(r.get('speed'))
            if speed is None or speed<0: quality[ds]['rejected']+=1; continue
            coords=[]
            for pair in r.get('link_points','').split():
                try:
                    lat,lon=map(float,pair.split(','));
                    if -90<=lat<=90 and -180<=lon<=180: coords.append([lon,lat])
                except ValueError: pass
            lon,lat=coords[0] if coords else (None,None)
            entity(ds,target,r.get('link_name',target),'ROAD',r.get('borough'),lon,lat,coordinates=coords,coordinateSystem='WGS84')
            add(ds,'ROAD',target,timestamp[:10],r,str(target)+'|'+timestamp,speedKmh=speed*MILES,
                travelTimeSeconds=None,observedAt=timestamp,grain='INSTANT',longitude=lon,latitude=lat)
            quality[ds]['accepted']+=1

    path=ROOT/private/'source-review-20261115/uci-metro-traffic-volume.zip'
    sources.append(dict(path=str(path.relative_to(ROOT)).replace('\\','/'),sha256=digest(path),bytes=path.stat().st_size))
    with zipfile.ZipFile(path) as z:
        rows=list(csv.DictReader(io.StringIO(gzip.decompress(z.read(z.namelist()[0])).decode('utf-8'))))
    ds='UCI_VOLUME'
    dataset(ds,'MINNEAPOLIS','明尼阿波利斯 I-94 小时流量','official_public_historical','America/Chicago','volume','辆/小时',cityName='明尼阿波利斯',
            metricDefinition='Same-hour weather duplicate rows are one traffic count; conflicting counts reject that hour',
            license='CC BY 4.0',sourceUrl='https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume',coordinateSystem=None)
    entity(ds,'I94_301','I-94 ATR 301','ROAD')
    grouped=collections.defaultdict(list)
    for r in rows: grouped[r['date_time']].append(r)
    quality[ds]=dict(input=len(rows),accepted=0,rejected=0,duplicate=0,zeroVolume=0,conflictingHours=0)
    dates=[]
    for timestamp,records in sorted(grouped.items()):
        values={number(r['traffic_volume']) for r in records}
        if len(values)!=1 or None in values or min(values)<0:
            quality[ds]['rejected']+=len(records); quality[ds]['conflictingHours']+=1; continue
        value=values.pop(); timestamp=timestamp.replace(' ','T'); dates.append(dt.datetime.fromisoformat(timestamp))
        quality[ds]['duplicate']+=len(records)-1; quality[ds]['accepted']+=1; quality[ds]['zeroVolume']+=value==0
        add(ds,'ROAD','I94_301',timestamp[:10],dict(traffic_volume=value,weatherRows=len(records)),timestamp,
            volume=value,observedAt=timestamp,grain='HOUR')
    quality[ds]['missingHours']=sum(max(0,int((b-a).total_seconds()/3600)-1) for a,b in zip(dates,dates[1:]))
    quality[ds]['note']='Zero counts retained; absent timestamps and DST ambiguous local times are not invented or interpolated.'
    # Source geometry association is part of preparation and is recorded in each
    # road entity/observation. The original source files remain immutable.
    boundary_path=ROOT/base/'chicago-region-sample.json'
    for e in entities.values():
        if e['datasetId'].startswith('CHICAGO_ROADS'):
            region_ids=chicago_region_membership(e.get('coordinates'),regions)
            e.update(regionIds=region_ids,regionId=region_ids[0] if len(region_ids)==1 else None,
                parentId=region_ids[0] if len(region_ids)==1 else None,
                regionAssociation=dict(method='official_traffic_region_rectangle_full_segment_contains',
                    boundarySource='https://data.cityofchicago.org/resource/kf7e-cur8.json',
                    boundarySha256=digest(boundary_path),boundaryRows=len(regions),
                    policy='all supplied endpoints inside; boundary inclusive; no nearest-region fallback'))
    for r in observations:
        if r['datasetId'].startswith('CHICAGO_ROADS'):
            e=entities[(r['datasetId'],r['targetId'])]
            r.update(regionIds=e['regionIds'],regionId=e['regionId'])
    # Identity and deterministic content permit idempotent import. Raw source fields remain unchanged.
    result=dict(schemaVersion='teacher-traffic-v1',datasets=list(datasets.values()),entities=list(entities.values()),
                observations=observations,quality=quality,sourceFiles=sources)
    target=output/'normalized.json'; target.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    summary=dict(schemaVersion=result['schemaVersion'],datasets=len(datasets),entities=len(entities),observations=len(observations),
                 normalizedSha256=digest(target),sourceFiles=sources,quality=quality,
                 byDataset=dict(collections.Counter(r['datasetId'] for r in observations)))
    (output/'quality.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:summary[k] for k in ('datasets','entities','observations','normalizedSha256','byDataset')},ensure_ascii=True))
    return result

def nyc_correction(source: pathlib.Path, output: pathlib.Path):
    """Append-only correction for a previously imported immutable V1 bundle.

    No existing observation is overwritten. The application can hide superseded
    V1 datasets with an audited metadata change while retaining their original SHA.
    """
    original=json.loads(source.read_text(encoding='utf-8'))
    output.mkdir(parents=True,exist_ok=False)
    mapping={name:name+'_V2' for name in ('NYC_RECENT','NYC_HISTORY')}
    result={key:[] for key in ('datasets','entities','observations')}
    for d in original['datasets']:
        if d['id'] not in mapping: continue
        d=dict(d);d.update(id=mapping[d['id']],supersedes=d['id'],unitVerification='research_source_not_official',
            speedUnitEvidence='https://medium.com/stanford-cs224w/using-a-spatial-temporal-graph-attention-network-and-dot-traffic-sensor-data-to-predict-nyc-traffic-d4301693a953',
            metricDefinition='Speed mph interpreted using the original research authors; multiply by 1.609344. Official metadata defines the field but does not declare units.',
            travelTimeSourceUnit='unverified',travelTimePolicy='raw travel_time retained; excluded from physical time metrics')
        result['datasets'].append(d)
    for e in original['entities']:
        if e['datasetId'] in mapping:
            e=dict(e);e['datasetId']=mapping[e['datasetId']];result['entities'].append(e)
    for r in original['observations']:
        if r['datasetId'] in mapping:
            r=dict(r);r['datasetId']=mapping[r['datasetId']];r['travelTimeSeconds']=None
            result['observations'].append(r)
    result.update(schemaVersion=original['schemaVersion'],sourceFiles=original['sourceFiles'],quality=dict(
        correction='NYC source travel_time physical unit not verified: no seconds conversion; raw value preserved',
        supersededBundleSha256=digest(source),observations=len(result['observations'])))
    path=output/'normalized.json';path.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    summary=dict(inputSha256=digest(source),outputSha256=digest(path),datasets=2,observations=len(result['observations']),
        allTravelTimesNull=all(r['travelTimeSeconds'] is None for r in result['observations']),rawTravelTimesRetained=True,
        untouchedOriginalSha256=digest(source),supersedes=mapping)
    (output/'correction.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--output',type=pathlib.Path,default=ROOT/'data/private/teacher-stage1')
    parser.add_argument('--nyc-correction',type=pathlib.Path,help='Append-only NYC correction from an existing immutable normalized bundle')
    args=parser.parse_args()
    nyc_correction(args.nyc_correction,args.output) if args.nyc_correction else prepare(args.output)
