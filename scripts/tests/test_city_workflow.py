import csv
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'ml')]
from city_workflow import inspect,prepare,confirm,VERSION
from data_adapter import inspect_file,hash_json


def review(path):
    p=inspect(path)
    return dict(mode=VERSION,mapping={k:v[0] for k,v in p['suggestions'].items()},**p['metadata'],collected_policy='field',level='CITY',rights_confirmed=True)


def test_samples_pass_real_daily_gate():
    from forecast import daily
    for name in ('alpha','beta'):
        path=ROOT/f'frontend/public/demo/{name}-synthetic.csv'
        _,_,rows,report,_,quality=prepare(path,review(path))
        assert report['accepted_count']==4368 and quality['status']=='READY'
        records=[dict(r,dataset_version='1',source_type='synthetic_test') for r in rows]
        assert len(daily(records,f'demo-{name}',f'demo-{name}-v1','2026-10-19T00:00:00.000Z'))==1092


def test_problem_exact_quality():
    path=ROOT/'frontend/public/demo/problem-synthetic.csv'
    *_,quality=prepare(path,review(path))
    assert (quality['input_count'],quality['accepted_count'],quality['rejected_count'],quality['duplicate_count'],quality['missingCount'])==(13,9,3,1,1)
    assert quality['status']=='REJECTED'


@pytest.mark.parametrize('change,error',[
    ({'source_type':'historical_snapshot'},'SYNTHETIC'),({'level':'REGION'},'CITY'),
    ({'rights_confirmed':False},'RIGHTS'),({'timezone':'Asia/Shanghai'},'TIMEZONE'),
    ({'city_id':'other-city'},'METADATA_CONFLICT')])
def test_explicit_semantic_boundary(change,error):
    p=ROOT/'frontend/public/demo/template.csv';r=review(p);r.update(change)
    with pytest.raises(ValueError,match=error): prepare(p,r)


def test_utf8_worker_protocol_and_confirmation(tmp_path):
    path=ROOT/'frontend/public/demo/template.csv';proposal=inspect_file(path)
    proposal['city']=inspect(path);proposal['proposalSha256']=hash_json({k:v for k,v in proposal.items() if k!='proposalSha256'})
    req=dict(action='confirm',file=str(path),proposal=proposal,review=review(path),actor='utf8-test',acknowledgement=proposal['proposalSha256'])
    output=tmp_path/'result.json'
    result=subprocess.run([sys.executable,'-I',str(ROOT/'scripts/s8_adapter_bridge.py'),str(output)],input=json.dumps(req,ensure_ascii=False).encode('utf-8'),capture_output=True)
    assert result.returncode==0
    cfg=json.loads(output.read_text(encoding='utf-8'))
    assert cfg['ok'] and cfg['value']['review']['city_name']=='原创合成ALPHA城'


@pytest.mark.parametrize('field,value',[
    ('speed_unit','m/s'),('congestion_unit','0-100'),('timezone','explicit_offset'),
    ('sampling','hourly'),('city_name','另一名称'),('dataset_version','2')])
def test_file_declarations_cannot_be_silently_overridden(field,value):
    path=ROOT/'frontend/public/demo/template.csv';r=review(path);r[field]=value
    with pytest.raises(ValueError,match='FILE_METADATA_CONFLICT'):prepare(path,r)


@pytest.mark.parametrize('field,value',[
    ('region_id','east-region'),('road_segment_id','road-a'),('district_id','district-a'),
    ('dist_code','district-a'),('target_id','some-other-target'),('target_type','REGION')])
def test_subcity_observations_cannot_be_relabelled_city(tmp_path,field,value):
    original=ROOT/'frontend/public/demo/template.csv'
    with original.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream);fields=list(reader.fieldnames);rows=list(reader)
    if field not in fields:fields.append(field)
    for row in rows:row[field]=value
    path=tmp_path/'regional.csv'
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    with pytest.raises(ValueError,match='CITY_LEVEL_REQUIRED'):prepare(path,review(path))


def test_external_city_metadata_still_supported(tmp_path):
    path=ROOT/'frontend/public/demo/template.csv';r=review(path)
    with path.open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
    fields=['observed_at','collected_at','avg_speed_kmh','congestion_index']
    external=tmp_path/'metrics.csv'
    with external.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    *_,quality=prepare(external,r)
    assert quality['accepted_count']==4 and quality['status']=='READY'


@pytest.mark.parametrize('retain_mapping',[True,False])
def test_supplied_collection_time_cannot_be_discarded(retain_mapping):
    path=ROOT/'frontend/public/demo/template.csv';r=review(path)
    r['collected_policy']='same_as_observed'
    if not retain_mapping:r['mapping']['collected_at']=''
    with pytest.raises(ValueError,match='CONFIRM_COLLECTION_TIME'):prepare(path,r)


def test_explicit_instantaneous_collection_when_metadata_absent(tmp_path):
    path=ROOT/'frontend/public/demo/template.csv';r=review(path)
    with path.open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
    fields=['observed_at','avg_speed_kmh','congestion_index'];dest=tmp_path/'instantaneous.csv'
    with dest.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    r['collected_policy']='same_as_observed';r['mapping']['collected_at']=''
    _,_,accepted,_,_,quality=prepare(dest,r)
    assert quality['status']=='READY' and all(row['collected_at']==row['observed_at'] for row in accepted)
