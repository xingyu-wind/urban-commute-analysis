"""City upload boundary: reuse S5 clean/load and unchanged S7 admission/train/publish.

Only called by the fixed Java worker protocol; no browser-supplied paths or commands.
"""
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'data-pipeline'))
from commute_etl.clean import clean, identifier, canonical, timestamp

VERSION = 'city-upload-v1'
ALIASES = dict(observed_at=['observed_at', 'timestamp', '观测时间'], collected_at=['collected_at', '采集时间'],
               speed=['avg_speed_kmh', 'velocity', 'speed', '平均速度'], congestion=['congestion_index', 'index', '拥堵指数'])


def table(path):
    raw = path.read_bytes()
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError('FILE_SIZE')
    if path.suffix == '.csv':
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), strict=True)
        fields = reader.fieldnames
        rows = list(reader)
    else:
        rows = json.loads(raw.decode('utf-8-sig'), parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))
        fields = list(rows[0]) if isinstance(rows, list) and rows and isinstance(rows[0], dict) else []
    if (not fields or len(fields) > 400 or len(fields) != len(set(fields)) or
        any(not isinstance(k, str) or not k or len(k) > 128 for k in fields) or
        not isinstance(rows, list) or not 1 <= len(rows) <= 20000 or
        any(not isinstance(r, dict) or set(r) != set(fields) or any(isinstance(v, (list, dict)) for v in r.values()) for r in rows)):
        raise ValueError('INVALID_TABLE')
    return fields, rows


def inspect(path):
    fields, rows = table(path)
    suggestions = {k: [f for f in fields if f in aliases] for k, aliases in ALIASES.items()}
    metadata = {}
    for key in ('city_id', 'city_name', 'dataset_id', 'dataset_version', 'source_type', 'speed_unit', 'congestion_unit', 'timezone', 'sampling'):
        values = {str(r.get(key, '')) for r in rows}
        metadata[key] = values.pop() if len(values) == 1 else ''
    return dict(version=VERSION, fields=fields, preview=rows[:5], rowCount=len(rows), suggestions=suggestions, metadata=metadata)


def prepare(path, review, checked_at=None):
    fields, rows = table(path)
    expected = {'mode', 'mapping', 'city_id', 'city_name', 'dataset_id', 'dataset_version', 'source_type',
                'speed_unit', 'congestion_unit', 'timezone', 'sampling', 'collected_policy', 'level', 'rights_confirmed'}
    if set(review) != expected or review['mode'] != VERSION or review['level'] != 'CITY' or review['rights_confirmed'] is not True:
        raise ValueError('CONFIRM_CITY_AND_RIGHTS')
    identifier(review['city_id']); identifier(review['dataset_id'])
    if review['source_type'] != 'synthetic_test':
        raise ValueError('CITY_FORM_REQUIRES_SYNTHETIC_TEST')
    if review['timezone'] not in ('UTC', 'explicit_offset') or not isinstance(review['sampling'], str) or not review['sampling'].strip() or len(review['sampling']) > 120:
        raise ValueError('CONFIRM_TIMEZONE_AND_SAMPLING')
    mapping = review['mapping']
    if set(mapping) != set(ALIASES) or any(mapping[k] not in fields for k in ('observed_at', 'speed', 'congestion')):
        raise ValueError('CONFIRM_FIELD_MAPPING')
    used = [v for v in mapping.values() if v]
    if len(set(used)) != len(used):
        raise ValueError('AMBIGUOUS_FIELD_MAPPING')
    if review['collected_policy'] not in ('field', 'same_as_observed') or (review['collected_policy'] == 'field' and mapping['collected_at'] not in fields):
        raise ValueError('CONFIRM_COLLECTION_TIME')
    if review['collected_policy'] == 'same_as_observed' and (mapping['collected_at'] or any(f in fields for f in ALIASES['collected_at'])):
        # An instantaneous-collection declaration fills absent metadata only;
        # it must never discard supplied collection times to bypass S7 admission.
        raise ValueError('CONFIRM_COLLECTION_TIME')
    for row in rows:
        for key in ('city_id', 'city_name', 'dataset_id', 'source_type', 'dataset_version', 'speed_unit', 'congestion_unit', 'timezone', 'sampling'):
            if key in fields and str(row[key]) != review[key]:
                raise ValueError('FILE_METADATA_CONFLICT')
        if ('target_type' in fields and row['target_type'] != 'CITY') or ('level' in fields and row['level'] != 'CITY'):
            raise ValueError('CITY_LEVEL_REQUIRED')
        if any(row.get(key) not in (None, '') for key in ('region_id', 'road_segment_id', 'district_id', 'dist_code')):
            raise ValueError('CITY_LEVEL_REQUIRED')
        if 'target_id' in fields and row['target_id'] != review['city_id']:
            raise ValueError('CITY_LEVEL_REQUIRED')
    # The original file remains immutable and separately hashed in the manifest;
    # S5 receives an adapted input with explicit CITY constants, never a speed->index cast.
    normalized = []
    for row in rows:
        item = {k: row.get(mapping[k]) for k in ('observed_at', 'speed', 'congestion')}
        item['collected_at'] = row.get(mapping['collected_at']) if review['collected_policy'] == 'field' else item['observed_at']
        item.update(city_id=review['city_id'], target_id=review['city_id'], target_type='CITY')
        normalized.append(item)
    times = []
    for row in normalized:
        try: times.append(timestamp(row['observed_at'], 'UTC' if review['timezone'] == 'UTC' else None))
        except (ValueError, TypeError): pass
    if not times:
        raise ValueError('NO_VALID_TIME')
    start = min(times)[:10] + 'T00:00:00.000Z'
    end = (datetime.fromisoformat(max(times).replace('Z', '+00:00')).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    config = dict(format='json', fields={k:k for k in ('city_id','target_type','target_id','observed_at','collected_at','speed','congestion')},
        speed_unit=review['speed_unit'], congestion_unit=review['congestion_unit'], naive_timezone='UTC' if review['timezone']=='UTC' else None,
        dataset=dict(dataset_id=review['dataset_id'], dataset_version=review['dataset_version'], source_name='Confirmed city upload',
            source_type='synthetic_test', license_status='not_applicable', license_url=None, description='User-confirmed original synthetic demonstration; not real traffic.'),
        catalog=dict(cities=[dict(id=review['city_id'], name=review['city_name'])], regions=[], roads=[]),
        source=dict(admission='synthetic_test', name='Confirmed city upload', url='local-upload:sha256:' + hashlib.sha256(path.read_bytes()).hexdigest(),
            license_evidence='User explicitly confirmed rights and synthetic_test origin.', checked_at=checked_at or datetime.now(timezone.utc).date().isoformat(), time_coverage=[start,end],
            granularity='CITY; ' + review['sampling'], field_dictionary=mapping, time_information=review['timezone']+'; collection='+review['collected_policy'],
            coordinate_system='not_applicable; CITY only', upload_adapter=VERSION, original_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    adapted = (canonical(normalized) + '\n').encode()
    accepted, report, manifest = clean(adapted, config)
    safe = {k:v for k,v in report.items() if k not in ('rejections','duplicates')}
    safe['errors'] = [dict(row=r['row_number'], reason=r['reason']) for r in report['rejections'][:100]]
    safe['errorCount'] = report['rejected_count']
    safe['missingCount'] = sum(r['reason'].startswith('missing_required:') for r in report['rejections'])
    safe.update(coverage=[start,end], originalSha256=config['source']['original_sha256'], status='REJECTED' if report['rejected_count'] else 'READY')
    safe['predictionRequirement'] = '>=365 consecutive UTC days; >=4 samples/day covering all four 6h slots; same-day collection; no imputation'
    return adapted, config, accepted, report, manifest, safe


def confirm(path, proposal, review, actor, acknowledgement):
    if acknowledgement != proposal['proposalSha256'] or hashlib.sha256(path.read_bytes()).hexdigest() != proposal['file']['sha256']:
        raise ValueError('FILE_CHANGED')
    *_, quality = prepare(path, review)
    result = dict(state='CONFIRMED', mode=VERSION, file=proposal['file'], review=review, quality=quality,
                  actor=actor, confirmedAt=datetime.now(timezone.utc).isoformat())
    result['configurationSha256'] = hashlib.sha256(canonical(result).encode()).hexdigest()
    return result


def import_city(request):
    from commute_etl.store import connect, load
    path = Path(request['file']); config = request['configuration']
    if config['configurationSha256'] != hashlib.sha256(canonical({k:v for k,v in config.items() if k!='configurationSha256'}).encode()).hexdigest():
        raise ValueError('CONFIG_CHANGED')
    if hashlib.sha256(path.read_bytes()).hexdigest() != config['file']['sha256']:
        raise ValueError('FILE_CHANGED')
    adapted, etl_config, accepted, report, manifest, quality = prepare(path, config['review'], config['confirmedAt'][:10])
    if report['rejected_count']:
        return dict(status='REJECTED', quality=quality)
    output = Path(request['directory']) / 'etl'
    output.mkdir(exist_ok=True)
    # Before load, persist complete replay artifacts. S5 admission compares all
    # normalized rows with committed DB lineage; private files alone never pass.
    for name, value in [('normalized.json',accepted),('quality.json',report),('source.json',manifest)]:
        (output/name).write_text(canonical(value)+'\n',encoding='utf-8')
    (output/'adapted.json').write_bytes(adapted)
    connection = connect()
    try: batch = load(connection, etl_config, accepted, report, manifest, 'web-'+request['id'], path.name)
    finally: connection.close()
    (output/'batch.json').write_text(canonical(batch)+'\n',encoding='utf-8')
    return dict(status='SUCCEEDED', outputSha256=hashlib.sha256(canonical(accepted).encode()).hexdigest(), quality=quality,
                batch=batch, cityId=config['review']['city_id'], datasetId=config['review']['dataset_id'])


def forecast_city(request):
    from forecast import admit, train, publish, runtime_config
    import tempfile
    runtime_config()  # Check the complete official dependency gate before enqueue.
    inputs = [Path(p)/'etl' for p in request['inputs']]
    # Bounds are computed from the selected CITY observations, never from clock
    # time or another city's latest result.
    rows = [r for p in inputs for r in json.loads((p/'normalized.json').read_text(encoding='utf-8'))
            if r['city_id']==request['city'] and r['dataset_id']==request['dataset'] and r['target_type']=='CITY']
    if not rows: raise ValueError('NO_CITY_OBSERVATIONS')
    start = min(r['observed_at'] for r in rows)[:10]+'T00:00:00.000Z'
    cutoff = (datetime.fromisoformat(max(r['observed_at'] for r in rows).replace('Z','+00:00')).replace(hour=0,minute=0,second=0,microsecond=0)+timedelta(days=1)).isoformat(timespec='milliseconds').replace('+00:00','Z')
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='city-admit-') as temp:
        series, identity = admit(inputs, Path(temp)/'bundle', request['city'], request['dataset'], start, cutoff)
    if request['action']=='city_check':
        return dict(days=len(series), samples=sum(r['sampleCount'] for r in series), cutoff=cutoff, status='READY')
    output = Path(request['output'])
    run = train(series, identity, output)
    publication = publish(output, inputs)
    return dict(status='SUCCEEDED', publication=publication, elapsedSeconds=round(time.monotonic()-started,3),
                model=run['modelName'], metrics=run['metrics'], dataCutoff=run['dataCutoff'])
