"""Independent assertions over the actual prepared teacher/public traffic bundle."""
import collections, hashlib, json, pathlib, sys

def main():
    path=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'data/private/teacher-stage1/normalized.json')
    d=json.loads(path.read_text(encoding='utf-8')); rows=d['observations']; datasets={r['id']:r for r in d['datasets']}
    checks={}
    checks['unique_ids']=len({r['id'] for r in rows})==len(rows)
    checks['complete_lineage']=all((pathlib.Path(p['path']).exists() and hashlib.sha256(pathlib.Path(p['path']).read_bytes()).hexdigest()==p['sha256']) for p in d['sourceFiles'])
    checks['entity_binding']=all((r['datasetId'],r['targetId']) in {(e['datasetId'],e['id']) for e in d['entities']} for r in rows)
    checks['reference_history_9000']=sum(1 for r in rows if r['datasetId'].startswith('REF_') and r['datasetId'].endswith('HISTORY'))==9000
    checks['reference_index_not_clipped']=max(r['congestionIndex'] for r in rows if r['congestionIndex'] is not None)==14.389
    checks['negative_optional_preserved']=any(float(r['raw']['congest_ratio'])<0 for r in rows if r['raw'].get('congest_ratio') is not None)
    checks['daily_has_no_fabricated_time']=all(r['observedAt'] is None for r in rows if r['grain']=='DAY')
    checks['no_negative_speed']=all(r['speedKmh'] is None or r['speedKmh']>=0 for r in rows)
    checks['chicago_zero_not_missing']=any(r['speedKmh']==0 for r in rows if r['datasetId']=='CHICAGO_ROADS')
    hourly=[r for r in rows if r['datasetId']=='CHICAGO_HOURLY']
    checks['hourly_3x28x24']=len(hourly)==2016 and len({(r['targetId'],r['observedAt']) for r in hourly})==2016
    checks['daily_server_count']=sum(r['sampleCount'] for r in rows if r['datasetId']=='CHICAGO_DAILY')==360963
    checks['mph_conversion']=all(abs(r['speedKmh']-float(r['raw']['speed'])*1.609344)<1e-9 for r in rows if r['datasetId']=='CHICAGO_ROADS')
    uci=[r for r in rows if r['datasetId']=='UCI_VOLUME']
    checks['uci_hour_unique']=len(uci)==len({r['observedAt'] for r in uci})==40575
    checks['uci_zero_retained']=sum(r['volume']==0 for r in uci)>0
    checks['source_identity']=all(datasets[r['datasetId']]['cityId']==r['cityId'] for r in rows)
    result=dict(inputSha256=hashlib.sha256(path.read_bytes()).hexdigest(),observations=len(rows),checks=checks,passed=all(checks.values()))
    print(json.dumps(result,indent=2)); sys.exit(0 if result['passed'] else 1)

if __name__=='__main__': main()
