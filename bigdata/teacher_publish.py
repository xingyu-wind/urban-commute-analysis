"""Publish only authenticated successful CI Hive artifacts after row-level checks."""
import argparse
import base64
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from teacher_import import local_environment,connection
from teacher_ci import GitHub,IMAGE
from teacher_warehouse import reconcile,read_source,FIELDS,sha

TOPICS={
    'daily':('daily',['datasetId','cityId','date','sampleCount','observationCount','speedKmh','congestionIndex','volume']),
    'weekday':('weekday',['datasetId','cityId','kind','sampleCount','speedKmh','congestionIndex','volume']),
    'hour':('hour',['datasetId','cityId','hour','sampleCount','speedKmh','volume']),
    'road_length':('roadLength',['datasetId','cityId','observedAt','observedRoads','observedLengthKm','congestedLengthShare','severeRoads','derivedTravelSeconds','stoppedRoads'])}

def gitsha(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def equivalent(left,right):
    # MySQL's binary JSON double serialization can round the last IEEE-754 bit.
    # Identity strings, hashes, keys and every value are still checked.
    if isinstance(left,bool) or isinstance(right,bool):return left is right
    if isinstance(left,(int,float)) and isinstance(right,(int,float)):
        return abs(Decimal(str(left))-Decimal(str(right)))<=Decimal('0.000000000001')*max(Decimal(1),abs(Decimal(str(right))))
    if isinstance(left,dict) and isinstance(right,dict):return left.keys()==right.keys() and all(equivalent(left[k],right[k]) for k in left)
    if isinstance(left,list) and isinstance(right,list):return len(left)==len(right) and all(equivalent(a,b) for a,b in zip(left,right))
    return left==right

def validate_ci(bundle,evidence):
    meta=json.loads((evidence/'ci-run.json').read_text(encoding='utf-8'));gh=GitHub();run=gh.api('/actions/runs/'+str(meta['id']))
    manifest=json.loads((bundle/'manifest.json').read_text(encoding='utf-8'));private=manifest.get('privateTransport',False)
    if run['conclusion']!='success' or run['head_sha']!=meta['head_sha'] or not run['head_branch'].startswith(('codex/teacher-hive-evidence-','codex/teacher-hive-private-')):raise ValueError('Unsuccessful or mismatched CI execution')
    files=[('bigdata/evidence-input/manifest.json',bundle/'manifest.json')]
    if not private:files.append(('bigdata/evidence-input/source.tsv',bundle/'source.tsv'))
    for remote,path in files:
        r=gh.api('/contents/'+remote+'?ref='+run['head_sha'])
        if path.name=='manifest.json':
            if json.loads(base64.b64decode(r['content']))!=json.loads(path.read_text(encoding='utf-8')):raise ValueError('CI manifest identity mismatch')
        elif r['sha']!=gitsha(path.read_bytes()):raise ValueError('CI commit input differs from local frozen bundle')
    artifacts=gh.api('/actions/runs/'+str(meta['id'])+'/artifacts')['artifacts']
    if len(artifacts)!=1:raise ValueError('Expected one authenticated CI artifact')
    expected=artifacts[0].get('digest')
    if expected and expected!='sha256:'+sha(evidence/'artifact.zip'):raise ValueError('CI artifact archive digest mismatch')
    with zipfile.ZipFile(evidence/'artifact.zip') as z:
        proof='hdfs-roundtrip.json' if private else 'download.tsv'
        for name in ('runtime.log','daily.tsv','weekday.tsv','hour.tsv','road_length.tsv',proof,'image-inspect.json'):
            if z.read(name)!=(evidence/name).read_bytes():raise ValueError('Extracted artifact was modified: '+name)
        if private and ('download.tsv' in z.namelist() or 'source.tsv' in z.namelist()):raise ValueError('Private source rows leaked into artifact')
    if private:
        proof=json.loads((evidence/'hdfs-roundtrip.json').read_text(encoding='utf-8'))
        if proof['sha256']!=manifest['sourceTsvSha256'] or proof['rows']!=manifest['inputRows']:raise ValueError('Private HDFS roundtrip mismatch')
    if 'TEACHER_REAL_HDFS_HIVE_PASS' not in (evidence/'runtime.log').read_text(encoding='utf-8'):raise ValueError('Missing actual runtime completion marker')
    return dict(runId=run['id'],commit=run['head_sha'],url=run['html_url'],image=IMAGE,artifactSha256=sha(evidence/'artifact.zip'))

def publish(bundle,evidence,release,env):
    bundle=Path(bundle);evidence=Path(evidence)
    execution=validate_ci(bundle,evidence);checked=reconcile(bundle,evidence)
    manifest=json.loads((bundle/'manifest.json').read_text(encoding='utf-8'));datasets={k:dict(daily=[],weekday=[],hour=[],roadLength=[]) for k in manifest['byDataset']}
    for topic,(name,columns) in TOPICS.items():
        for line in (evidence/(topic+'.tsv')).read_text(encoding='utf-8').splitlines():
            fields=line.split('\t');row={}
            for i,(key,value) in enumerate(zip(columns,fields)):
                row[key]=value if i<3 else None if value in ('NULL','\\N','null') else float(value)
            datasets[row['datasetId']][name].append(row)
    result=dict(datasets=datasets,reconciliation=checked,execution=execution)
    encode=lambda value:json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    expected_rows={r['id']:r for r in read_source(bundle/'source.tsv')}
    with connection(env) as db:
        with db.cursor() as c:
            # Database and Hive must refer to the same immutable ingested rows.
            placeholders=','.join('%s' for _ in datasets)
            c.execute('SELECT id,input_sha256 FROM reproduction_dataset WHERE id IN ('+placeholders+')',tuple(datasets))
            stored=dict(c.fetchall())
            if set(stored)!=set(datasets) or any(v!=checked['inputSha256'] for v in stored.values()):raise ValueError('Database dataset lineage mismatch')
            c.execute('SELECT payload FROM reproduction_observation WHERE dataset_id IN ('+placeholders+') AND withdrawn=FALSE',tuple(datasets))
            db_rows=[json.loads(r[0]) for r in c.fetchall()]
            if len(db_rows)!=len(expected_rows) or {r['id'] for r in db_rows}!=set(expected_rows):raise ValueError('Database observation identities differ from real Hive input')
            for row in db_rows:
                expected=expected_rows[row['id']]
                for key in FIELDS:
                    actual=row.get(key);want=expected[key]
                    if key in ('speedKmh','congestionIndex','volume','lengthKm'):
                        if (actual is None)!=(want is None) or (actual is not None and abs(Decimal(str(actual))-want)>Decimal('0.000000001')*max(Decimal(1),abs(want))):raise ValueError('Database numeric field mismatch: '+key)
                    elif ('NULL' if actual is None else str(actual))!=str(want):raise ValueError('Database identity or time field mismatch: '+key)
            c.execute('SELECT input_sha256,result FROM reproduction_warehouse_release WHERE id=%s',(release,));old=c.fetchone()
            if old:
                if old[0]!=checked['inputSha256'] or not equivalent(json.loads(old[1]),result):raise ValueError('Release id cannot be reused with another result')
                reused=True
            else:
                c.execute("INSERT INTO reproduction_warehouse_release(id,input_sha256,status,manifest,result) VALUES(%s,%s,'PUBLISHED',%s,%s)",(release,checked['inputSha256'],encode(manifest),encode(result)))
                c.execute("INSERT INTO security_audit(actor,action,object_id,outcome) VALUES('local-hive-publisher','HIVE_PUBLISH',%s,'SUCCESS')",(release,));reused=False
        db.commit()
    summary=dict(passed=True,releaseId=release,reused=reused,inputSha256=checked['inputSha256'],datasets=list(datasets),execution=execution,checkedValues=sum(t['checkedValues'] for t in checked['topics'].values()))
    (evidence/'publication.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary));return summary

def main():
    import os
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bundle',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--release',required=True);p.add_argument('--local-dev',action='store_true');a=p.parse_args()
    publish(a.bundle,a.evidence,a.release,local_environment() if a.local_dev else os.environ)
if __name__=='__main__':main()
