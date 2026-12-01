"""Download bounded public Chicago traffic data without credentials or DB writes.

Examples and source semantics: docs/design/Traffic-Source-Completion-20261115.md.
Output is an immutable new directory under this repository's data/private.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATASETS = {'segment': ('4g9f-3jbs', 'segment_id'), 'region': ('kf7e-cur8', 'region_id')}


def fetch_json(url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'UrbanCommuteResearch/1.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read()
            return raw, json.loads(raw)
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def run(args):
    first, last = date.fromisoformat(args.start), date.fromisoformat(args.end)
    if not 0 < (last - first).days <= 366:
        raise ValueError('date window must contain 1..366 calendar days; end is exclusive')
    if not 1 <= args.page_size <= 5000 or not 1 <= args.max_rows <= 100000:
        raise ValueError('page size 1..5000 and max rows 1..100000 required')
    if args.ids and not re.fullmatch(r'\d+(?:,\d+)*', args.ids):
        raise ValueError('ids must be comma-separated nonnegative integer identifiers')
    destination = args.output.resolve()
    private = (ROOT / 'data/private').resolve()
    if not destination.is_relative_to(private) or destination == private or destination.exists():
        raise ValueError('output must be a new child of repository data/private')
    dataset, entity = DATASETS[args.dataset]
    where = f"time >= '{first.isoformat()}T00:00:00' AND time < '{last.isoformat()}T00:00:00'"
    if args.ids:
        where += f' AND {entity} in ({args.ids})'
    query = {'$where': where}
    if args.grain == 'raw':
        query['$order'] = f'time,{entity},record_id'
    else:
        bucket = 'date_trunc_ymd(time)'
        hour_select = ',hour' if args.grain == 'hour' else ''
        # Filtering -1 follows the official dictionary. Zero is retained.
        query['$where'] += ' AND speed >= 0'
        query['$select'] = f'{entity},{bucket} as bucket{hour_select},count(*) as sample_count,sum(speed) as speed_sum,avg(speed) as speed_mph,min(time) as first_source_time,max(time) as last_source_time'
        query['$group'] = f'{entity},{bucket}{hour_select}'
        query['$order'] = f'bucket{hour_select},{entity}'
    metadata_url = f'https://data.cityofchicago.org/api/views/{dataset}.json'
    metadata_raw, metadata = fetch_json(metadata_url)
    destination.mkdir(parents=True, exist_ok=False)
    (destination / 'metadata.json').write_bytes(metadata_raw)
    manifest = dict(dataset_id=dataset, dataset_kind=args.dataset, grain=args.grain,
                    raw_or_server_aggregate='raw_records' if args.grain == 'raw' else 'official_SoQL_server_aggregate',
                    query=query, end_exclusive=True, timestamp_semantics='source floating local timestamp, not UTC; local hour/day fields available',
                    fetched_at=datetime.now(timezone.utc).isoformat(), metadata_url=metadata_url,
                    metadata_sha256=hashlib.sha256(metadata_raw).hexdigest(), metadata_title=metadata.get('name'),
                    source_license=metadata.get('license'), pages=[], rows=0, complete=False)
    manifest_path = destination / 'manifest.json'
    def save():
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    save()
    offset = 0
    while True:
        remaining = args.max_rows - manifest['rows']
        # Probe one extra row at the bound to distinguish complete from truncated.
        take = min(args.page_size, remaining) if remaining else 1
        parameters = dict(query, **{'$limit': str(take), '$offset': str(offset)})
        url = f'https://data.cityofchicago.org/resource/{dataset}.json?' + urllib.parse.urlencode(parameters)
        raw, rows = fetch_json(url)
        if not isinstance(rows, list):
            raise ValueError('expected list response')
        if remaining == 0:
            manifest['complete'] = not rows
            manifest['truncated_by_max_rows'] = bool(rows)
            manifest['bound_probe_url'] = url
            save()
            break
        filename = f'page-{len(manifest["pages"]):04d}.json'
        (destination / filename).write_bytes(raw)
        manifest['pages'].append(dict(file=filename, url=url, rows=len(rows), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
        manifest['rows'] += len(rows)
        offset += len(rows)
        if len(rows) < take:
            manifest['complete'] = True
            save()
            break
        save()
    return dict(dataset=dataset, grain=args.grain, rows=manifest['rows'], complete=manifest['complete'], output=str(destination))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', choices=DATASETS, required=True)
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    parser.add_argument('--ids', default='')
    parser.add_argument('--grain', choices=('raw', 'hour', 'day'), default='raw')
    parser.add_argument('--page-size', type=int, default=1000)
    parser.add_argument('--max-rows', type=int, default=50000)
    parser.add_argument('--output', type=Path, required=True)
    print(json.dumps(run(parser.parse_args()), ensure_ascii=False))


if __name__ == '__main__':
    main()
