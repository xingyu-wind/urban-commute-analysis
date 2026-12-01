"""Import the immutable source-specific bundle into V8; credentials never enter output.

Uses DB_URL/DB_USER/DB_PASSWORD, or --local-dev to use the existing project-owned
Windows launcher instance through its DPAPI credentials. Does not start/stop MySQL.
"""
import argparse
import collections
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
from urllib.parse import urlparse
import pymysql

ROOT=Path(__file__).resolve().parents[1]

def mysql_json_equal(actual,expected):
    """MySQL binary JSON may normalize a derived IEEE float by one ULP.

    Source numeric text, integers, nulls and all structure remain exact. This is
    representation equivalence, never a cleaning tolerance on measured values.
    """
    if isinstance(actual,dict) and isinstance(expected,dict):
        return actual.keys()==expected.keys() and all(mysql_json_equal(actual[k],expected[k]) for k in actual)
    if isinstance(actual,list) and isinstance(expected,list):
        return len(actual)==len(expected) and all(mysql_json_equal(a,b) for a,b in zip(actual,expected))
    if isinstance(actual,float) and isinstance(expected,float):
        return math.isfinite(actual) and math.isfinite(expected) and abs(actual-expected)<=max(math.ulp(actual),math.ulp(expected))
    return type(actual)==type(expected) and actual==expected

def local_environment():
    state=ROOT/'data/private/dev-launcher'
    running=json.loads((state/'running.json').read_text(encoding='utf-8-sig'))
    package=Path(running['package'])
    spec=importlib.util.spec_from_file_location('teacher_portable',package/'launcher/portable.py')
    portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
    config=portable.read(portable.STATE/'instance.json')
    key='teacher-stage2-db.dpapi' if running.get('databaseProfile')=='teacher-stage2' else 'city-db.dpapi'
    db=json.loads(portable.protect((state/key).read_bytes(),True))
    return dict(DB_URL=f'jdbc:mysql://127.0.0.1:{config["dbPort"]}/{db["schema"]}?connectionTimeZone=UTC',DB_USER=db['user'],DB_PASSWORD=db['password'])

def connection(env):
    url=urlparse(env['DB_URL'].removeprefix('jdbc:'))
    if url.hostname not in ('127.0.0.1','localhost'):raise ValueError('This demo importer requires a local project database')
    return pymysql.connect(host=url.hostname,port=url.port or 3306,user=env['DB_USER'],password=env['DB_PASSWORD'],database=url.path.lstrip('/'),charset='utf8mb4',autocommit=False)

def import_bundle(path,env):
    content=path.read_bytes();sha=hashlib.sha256(content).hexdigest();data=json.loads(content)
    if data['schemaVersion']!='teacher-traffic-v1':raise ValueError('Invalid schema')
    encode=lambda obj:json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    with connection(env) as db:
        with db.cursor() as c:
            c.execute('SELECT id,input_sha256 FROM reproduction_dataset');existing=dict(c.fetchall())
            for d in data['datasets']:
                if d['id'] in existing and existing[d['id']]!=sha:
                    # Bundle changes in another city do not change this immutable dataset.
                    # Reuse only after independently comparing every source payload and entity.
                    c.execute('SELECT metadata FROM reproduction_dataset WHERE id=%s',(d['id'],));stored=json.loads(c.fetchone()[0])
                    if not mysql_json_equal(stored,d):raise ValueError('Dataset metadata changed; use a new dataset version')
                    c.execute('SELECT payload FROM reproduction_observation WHERE dataset_id=%s',(d['id'],));actual_rows={r['id']:r for (value,) in c.fetchall() for r in [json.loads(value)]}
                    expected_rows={r['id']:r for r in data['observations'] if r['datasetId']==d['id']}
                    c.execute('SELECT metadata FROM reproduction_entity WHERE dataset_id=%s',(d['id'],));actual_entities={r['id']:r for (value,) in c.fetchall() for r in [json.loads(value)]}
                    expected_entities={r['id']:r for r in data['entities'] if r['datasetId']==d['id']}
                    if not mysql_json_equal(actual_rows,expected_rows) or not mysql_json_equal(actual_entities,expected_entities):raise ValueError('Immutable dataset content changed; use a new dataset version')
                c.execute('INSERT IGNORE INTO reproduction_dataset(id,metadata,input_sha256,quality) VALUES(%s,%s,%s,%s)',(d['id'],encode(d),sha,encode(dict(sourceFiles=data['sourceFiles'],quality=data['quality']))))
            c.executemany('INSERT IGNORE INTO reproduction_entity(dataset_id,id,kind,metadata) VALUES(%s,%s,%s,%s)',[(e['datasetId'],e['id'],e['targetType'],encode(e)) for e in data['entities']])
            records=[]
            for r in data['observations']:
                ident=hashlib.sha256((r['datasetId']+'|'+r['id']).encode()).hexdigest()
                records.append((ident,r['datasetId'],r['targetType'],r['targetId'],r['localDate'],r['observedAt'],r['sampleCount'],encode(r)))
            for offset in range(0,len(records),1000):c.executemany('INSERT IGNORE INTO reproduction_observation(id,dataset_id,target_type,target_id,local_date,observed_at,sample_count,payload) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)',records[offset:offset+1000])
            c.execute('SELECT dataset_id,COUNT(*) FROM reproduction_observation GROUP BY dataset_id');actual=dict(c.fetchall())
            expected=dict(collections.Counter(r['datasetId'] for r in data['observations']))
            if any(actual.get(k)!=v for k,v in expected.items()):raise ValueError('Database row reconciliation failed')
            c.execute("INSERT INTO security_audit(actor,action,object_id,outcome) VALUES('local-importer','REPRODUCTION_IMPORT',%s,'SUCCESS')",(sha,))
        db.commit()
    return dict(passed=True,inputSha256=sha,datasets=len(data['datasets']),entities=len(data['entities']),observations=len(records),byDataset=expected,idempotent=True)

def supersede_nyc(env):
    """Keep original provenance, stop exposing the superseded unit interpretation."""
    with connection(env) as db:
        with db.cursor() as c:
            for old,new in [('NYC_RECENT','NYC_RECENT_V2'),('NYC_HISTORY','NYC_HISTORY_V2')]:
                c.execute('SELECT id FROM reproduction_dataset WHERE id=%s',(new,))
                if not c.fetchone():raise ValueError('Correction must be imported first')
                c.execute("UPDATE reproduction_dataset SET metadata=JSON_SET(metadata,'$.active',FALSE,'$.supersededBy',%s,'$.correctionReason','travel time unit unverified; use corrected source contract') WHERE id=%s",(new,old))
                c.execute("INSERT INTO security_audit(actor,action,object_id,outcome) VALUES('local-importer','SOURCE_CONTRACT_CORRECTION',%s,'SUPERSEDED')",(old,))
        db.commit()

def supersede_sources(mapping,env):
    """Audit catalog supersession; immutable observations, tasks and releases stay intact."""
    changed=[]
    with connection(env) as db:
        with db.cursor() as c:
            for old,new in sorted(mapping.items()):
                c.execute('SELECT metadata FROM reproduction_dataset WHERE id=%s',(new,));row=c.fetchone()
                if row is None:raise ValueError('Corrected source must be imported before supersession')
                replacement=json.loads(row[0])
                if replacement.get('supersedes')!=old:raise ValueError('Replacement does not identify its predecessor')
                c.execute('SELECT metadata FROM reproduction_dataset WHERE id=%s FOR UPDATE',(old,));previous=c.fetchone()
                if previous is None:continue
                meta=json.loads(previous[0])
                if any(meta.get(k)!=replacement.get(k) for k in ('cityId','metric','sourceType')):raise ValueError('Source correction identity mismatch')
                if meta.get('active') is False and meta.get('supersededBy')==new:continue
                c.execute("UPDATE reproduction_dataset SET metadata=JSON_SET(metadata,'$.active',FALSE,'$.supersededBy',%s,'$.correctionReason',%s) WHERE id=%s",(new,replacement['correctionReason'],old))
                c.execute("INSERT INTO security_audit(actor,action,object_id,outcome) VALUES('source-correction','SOURCE_CONTRACT_CORRECTION',%s,'SUPERSEDED')",(old,));changed.append(old)
        db.commit()
    return changed

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,default=ROOT/'data/private/teacher-stage1/normalized.json');p.add_argument('--output',type=Path,required=True);p.add_argument('--local-dev',action='store_true');p.add_argument('--supersede-nyc',action='store_true');args=p.parse_args()
    env=local_environment() if args.local_dev else os.environ
    result=import_bundle(args.input,env)
    if args.supersede_nyc:supersede_nyc(env);result['superseded']=['NYC_RECENT','NYC_HISTORY']
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result))
if __name__=='__main__':main()
