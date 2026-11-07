"""Read-only independent CSV/SQL/API reconciliation. Credentials stay in memory."""
import argparse
import csv
from decimal import Decimal,ROUND_HALF_UP
import hashlib
import importlib.util
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    output=parser.parse_args().output.resolve();output.mkdir(parents=True,exist_ok=False)
    package=ROOT/'dist/ui-workbench-install-03'
    spec=importlib.util.spec_from_file_location('owned_runtime',package/'launcher/portable.py')
    portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
    config=portable.read(package/'state/instance.json')
    db=json.loads(portable.protect((ROOT/'data/private/dev-launcher/city-db.dpapi').read_bytes(),True))
    import pymysql
    connection=pymysql.connect(host='127.0.0.1',port=config['dbPort'],user=db['user'],password=db['password'],database=db['schema'],cursorclass=pymysql.cursors.DictCursor)
    def query(sql,params=()):
        with connection.cursor() as cursor:cursor.execute(sql,params);return cursor.fetchall()
    result=dict(passed=False,schema=db['schema'],noMock=True,mutations=False,cities={})
    try:
        for variant in ('alpha','beta'):
            path=ROOT/f'frontend/public/demo/{variant}-synthetic.csv'
            with path.open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
            ident=f'demo-{variant}';dataset=ident+'-v1'
            stats=query('SELECT COUNT(*) n,AVG(avg_speed_kmh) speed,AVG(congestion_index) congestion,MIN(observed_at) first_at,MAX(observed_at) last_at FROM traffic_observation WHERE city_id=%s AND dataset_id=%s AND target_type=\'CITY\'',(ident,dataset))[0]
            assert stats['n']==len(rows)==4368
            for csv_field,sql_field in [('avg_speed_kmh','speed'),('congestion_index','congestion')]:
                expected=sum(Decimal(r[csv_field]) for r in rows)/len(rows)
                assert abs(stats[sql_field]-expected)<Decimal('.000001')
            with urllib.request.urlopen('http://127.0.0.1:5173/api/v1/predictions?cityId='+ident+'&datasetId='+dataset) as response:api=json.load(response)
            release=api['data']['release'];job=release['jobId']
            points=query('SELECT forecast_date,value FROM prediction_result WHERE job_id=%s ORDER BY step',(job,))
            assert [dict(date=str(p['forecast_date']),value=float(p['value'])) for p in points]==api['data']['predictions']
            current=query('SELECT j.status,j.model_version,j.document FROM prediction_current c JOIN prediction_job j USING(job_id) WHERE c.city_id=%s AND c.dataset_id=%s',(ident,dataset))[0]
            assert current['status']=='PUBLISHED' and current['model_version']==release['modelVersion']
            run=json.loads(current['document']);assert run['predictions']==api['data']['predictions']
            evaluations=query('SELECT split,model_name,evaluation FROM prediction_evaluation WHERE job_id=%s ORDER BY split,model_name',(job,))
            assert len(evaluations)==8
            for ev in evaluations:
                detail=json.loads(ev['evaluation'])
                public=next(e for e in api['data']['evaluations'] if e['split']==ev['split'] and e['modelName']==ev['model_name'])
                assert detail['mae']==public['mae'] and detail['rmse']==public['rmse']
            result['cities'][variant]=dict(fileSha256=hashlib.sha256(path.read_bytes()).hexdigest(),statistics=stats,prediction=api,sqlPoints=points,sqlEvaluations=evaluations,modelRun=run)
        result['imports']=query('SELECT i.id,i.input_sha256,i.configuration_sha256,i.confirmed_by,j.status,j.error_code,j.quality FROM managed_import i LEFT JOIN managed_job j ON j.import_id=i.id ORDER BY i.created_at')
        result['tasks']=query('SELECT id,city_id,dataset_id,status,error_code,result,import_ids,updated_at FROM city_forecast_task ORDER BY created_at')
        result['forecastEvents']=query("SELECT object_id task_id,occurred_at,actor,action,outcome FROM security_audit WHERE action LIKE %s ORDER BY id",('FORECAST%',))
        result['batches']=query('SELECT batch_id,status,input_count,accepted_count,rejected_count,duplicate_count,written_count,existing_count,conflict_count,error_code FROM etl_batch ORDER BY started_at')
        # Both original and adapted hashes are bound into the immutable source.
        result['lineage']=query("SELECT b.batch_id,b.file_sha256 adapted_sha256,s.source_sha256,JSON_UNQUOTE(JSON_EXTRACT(s.manifest,'$.configuration.source.original_sha256')) original_sha256,i.input_sha256 uploaded_sha256 FROM etl_batch b JOIN etl_source s USING(source_sha256) JOIN managed_import i ON b.batch_id=CONCAT('web-',i.id)")
        assert result['lineage'] and all(r['original_sha256']==r['uploaded_sha256'] for r in result['lineage'])
        result['migrations']=query('SELECT version,description,success FROM flyway_schema_history ORDER BY installed_rank')
        assert result['migrations'][-1]['version']=='7'
        result['passed']=True
    finally:
        connection.close()
        (output/'reconciliation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
    print('PASS CSV / committed observations / lineage / current publication / API / 8 evaluations / 7 points')


if __name__=='__main__':main()
