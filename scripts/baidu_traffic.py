"""Baidu Traffic API collector and offline response adapter. AK is environment-only."""
from __future__ import annotations
import argparse, concurrent.futures, datetime as dt, hashlib, json, math, os, pathlib, threading, time
import urllib.parse, urllib.request

DOCS = ['https://lbs.baidu.com/docs/webapi?title=traffic/traffic',
        'https://lbsyun.baidu.com/faq/api?title=webapi/traffic-roadseek',
        'https://lbs.baidu.com/docs/webapi?title=traffic/traffic-polygonseek']

def utc_time(value):
    parsed=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    if parsed.utcoffset() is None:raise ValueError('Capture time requires a timezone')
    return parsed.astimezone(dt.timezone.utc).isoformat()

def adapt(response, request_id, captured_at, mode='offline'):
    if response.get('status') != 0:
        raise ValueError('Baidu response status='+str(response.get('status')))
    captured_at=utc_time(captured_at)
    rows=[]
    for road in response.get('road_traffic',[]):
        for i,section in enumerate(road.get('congestion_sections',[])):
            speed=section.get('speed'); distance=section.get('congestion_distance')
            if speed is not None and (isinstance(speed,bool) or not isinstance(speed,(int,float)) or not math.isfinite(speed) or speed<0): continue
            valid_distance=not isinstance(distance,bool) and isinstance(distance,(float,int)) and math.isfinite(distance) and distance>=0
            rows.append(dict(sourceType='baidu_authorized_live' if mode=='live' else 'baidu_official_response_offline',requestId=request_id,observedAt=captured_at,
                             timezone='UTC',roadName=road.get('road_name'),sectionIndex=i,
                             speedKmh=speed,congestedLengthKm=distance/1000 if valid_distance else None,
                             status=section.get('status'),raw=section))
    return rows

class Collector:
    def __init__(self, output, config):
        self.output=pathlib.Path(output); self.output.mkdir(parents=True,exist_ok=True)
        self.config=config; self.lock=threading.Lock(); self.last=0; self.import_config=None
    def event(self, record):
        with self.lock:
            with (self.output/'events.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(record,ensure_ascii=False)+'\n')
    def fetch(self, request):
        ak=os.environ.get(self.config.get('akEnv','BAIDU_MAP_AK'))
        if not ak: raise ValueError('Configure server environment BAIDU_MAP_AK or use --offline')
        kind=request.get('kind','road')
        if kind not in ('road','bound','around','polygon'): raise ValueError('Unsupported endpoint')
        params=dict(request.get('params',{})); params.update(ak=ak,output='json',coord_type_output='bd09ll')
        url='https://api.map.baidu.com/traffic/v1/'+kind+'?'+urllib.parse.urlencode(params)
        for attempt in range(int(self.config.get('retries',2))+1):
            with self.lock:
                time.sleep(max(0,1/max(.01,float(self.config.get('requestsPerSecond',1)))-(time.monotonic()-self.last)))
                self.last=time.monotonic()
            try:
                with urllib.request.urlopen(url,timeout=float(self.config.get('timeoutSeconds',15))) as response: payload=response.read()
                obj=json.loads(payload); captured=dt.datetime.now(dt.timezone.utc).isoformat()
                # API errors remain archived as raw responses, but are never accepted as observations.
                return self.ingest(payload,request['id'],captured,'live',attempt+1)
            except Exception as error:
                self.event(dict(requestId=request['id'],attempt=attempt+1,state='FAILED',errorType=type(error).__name__))
                if attempt>=int(self.config.get('retries',2)): raise RuntimeError('Baidu request failed: '+request['id']) from None
                time.sleep(min(8,2**attempt))
    def ingest(self, payload, request_id, captured_at, mode='offline', attempts=1):
        captured_at=utc_time(captured_at)
        sha=hashlib.sha256(payload).hexdigest(); archive=self.output/(sha+'.json')
        if not archive.exists(): archive.write_bytes(payload)
        obj=json.loads(payload); rows=adapt(obj,request_id,captured_at,mode)
        target=self.output/(sha+'.accepted.json')
        reused=target.exists()
        sections=sum(len(road.get('congestion_sections',[])) for road in obj.get('road_traffic',[]))
        quality=dict(roadCount=len(obj.get('road_traffic',[])),sectionCount=sections,acceptedRows=len(rows),rejectedRows=sections-len(rows))
        if not reused: target.write_text(json.dumps(dict(mode=mode,sourceSha256=sha,rows=rows,quality=quality),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        event=dict(requestId=request_id,attempts=attempts,state='SUCCEEDED',mode=mode,rawSha256=sha,accepted=len(rows),reused=reused,quality=quality)
        if self.import_config is not None:
            # Replayed payloads use their immutable first accepted capture identity.
            accepted=json.loads(target.read_text(encoding='utf-8'))
            event['databaseImport']=self.import_response(archive,accepted,**self.import_config)
        self.event(event); return event

    def import_response(self, archive, accepted, local_dev=False, fixture=False, city_id='BAIDU',city_name='百度路况'):
        from teacher_import import import_bundle,local_environment,connection
        sha=accepted['sourceSha256'];mode=accepted['mode'];source='synthetic_test' if fixture else ('baidu_authorized_live' if mode=='live' else 'baidu_official_response_offline')
        dataset='BAIDU_'+sha[:32]+('_FIXTURE' if fixture else '_'+mode.upper())
        bundle_path=self.output/(sha+('.fixture' if fixture else '.'+mode)+'.bundle.json')
        entities=[];observations=[]
        for i,row in enumerate(accepted['rows']):
            at=utc_time(row['observedAt']);name=row.get('roadName') or '未命名道路';target=hashlib.sha256((name+'|'+str(row['sectionIndex'])).encode()).hexdigest()[:32]
            entities.append(dict(datasetId=dataset,id=target,name=name,targetType='ROAD',parentId=None,longitude=None,latitude=None,coordinateSystem='BD09LL_NOT_PROVIDED'))
            observations.append(dict(id=hashlib.sha256((dataset+'|'+str(i)).encode()).hexdigest(),datasetId=dataset,cityId=city_id,targetType='ROAD',targetId=target,
                localDate=at[:10],observedAt=at,timezone='UTC',grain='INSTANT',speedKmh=row['speedKmh'],congestionIndex=None,volume=None,lengthKm=None,
                congestedLengthKm=row['congestedLengthKm'],travelTimeSeconds=None,sampleCount=1,longitude=None,latitude=None,sourceRowId=str(i),raw=row['raw']))
        if not observations:raise ValueError('No accepted speed sections to import')
        metadata=dict(id=dataset,cityId=city_id,cityName=city_name,name=('百度响应测试夹具' if fixture else '百度道路响应')+' · '+sha[:8],
            sourceType=source,timezone='UTC',metric='speedKmh',unit='km/h',responseMode=mode,fixture=fixture,active=not fixture,
            sourceSha256=sha,sourceUrl=DOCS[0],metricDefinition='Reported section speed km/h; congestion distance metres divided by 1000; original status retained',
            coordinateSystem=None,severeSpeedKmh=15,congestedSpeedKmh=30,
            thresholdDefinition='Fixed speed research proxy, not a conversion of Baidu categorical status')
        bundle=dict(schemaVersion='teacher-traffic-v1',datasets=[metadata],entities=list({e['id']:e for e in entities}.values()),observations=observations,
            quality=dict(accepted=len(observations),responseMode=mode,fixture=fixture),sourceFiles=[dict(path=str(archive.resolve()),sha256=sha,bytes=archive.stat().st_size)])
        encoded=json.dumps(bundle,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        if bundle_path.exists():
            stored=json.loads(bundle_path.read_text(encoding='utf-8'))
            # V1 fixture bundle predates the catalog visibility flag; keep its SHA.
            if fixture and 'active' not in stored['datasets'][0]:bundle['datasets'][0].pop('active',None)
            if stored!=bundle:raise ValueError('Immutable response bundle identity changed')
        else:bundle_path.write_text(encoded,encoding='utf-8',newline='\n')
        environment=local_environment() if local_dev else os.environ
        result=import_bundle(bundle_path,environment)
        if fixture:
            with connection(environment) as db:
                with db.cursor() as cursor:
                    cursor.execute("UPDATE reproduction_dataset SET metadata=JSON_SET(metadata,'$.active',CAST('false' AS JSON)) WHERE id=%s",(dataset,))
                    cursor.execute("INSERT INTO security_audit(actor,action,object_id,outcome) VALUES('baidu-fixture-adapter','FIXTURE_HIDDEN',%s,'SUCCESS')",(dataset,))
                db.commit()
        (self.output/(sha+('.fixture' if fixture else '.'+mode)+'.db-import.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
        return dict(datasetId=dataset,sourceType=source,observations=result['observations'],inputSha256=result['inputSha256'],passed=result['passed'])

def main():
    p=argparse.ArgumentParser(); p.add_argument('--config',type=pathlib.Path); p.add_argument('--output',type=pathlib.Path,required=True)
    p.add_argument('--offline',type=pathlib.Path); p.add_argument('--captured-at'); p.add_argument('--cycles',type=int,default=1)
    p.add_argument('--import-db',action='store_true',help='Explicitly import source-specific accepted rows through the V8 importer')
    p.add_argument('--local-dev',action='store_true',help='Use existing project-owned local launcher DB through DPAPI')
    p.add_argument('--fixture',action='store_true',help='Import only as synthetic_test with a clearly named fixture dataset')
    p.add_argument('--city-id',default='BAIDU');p.add_argument('--city-name',default='百度路况')
    args=p.parse_args(); config=json.loads(args.config.read_text(encoding='utf-8')) if args.config else {}
    collector=Collector(args.output,config)
    if args.import_db:collector.import_config=dict(local_dev=args.local_dev,fixture=args.fixture,city_id=args.city_id,city_name=args.city_name)
    if args.offline:
        if not args.captured_at: p.error('--offline requires actual --captured-at with timezone')
        if dt.datetime.fromisoformat(args.captured_at).utcoffset() is None: p.error('--captured-at requires timezone')
        print(json.dumps(collector.ingest(args.offline.read_bytes(),args.offline.stem,args.captured_at))); return
    for cycle in range(args.cycles):
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8,int(config.get('workers',2)))) as pool:
            results=list(pool.map(collector.fetch,config.get('requests',[])))
        print(json.dumps(results))
        if cycle+1<args.cycles: time.sleep(max(1,float(config.get('intervalSeconds',60))))

if __name__=='__main__': main()
