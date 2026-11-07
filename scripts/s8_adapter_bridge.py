"""Fixed local S8 worker protocol. No command, path or actor comes from browser input.

Invoked by Java with an allowlisted action and server-generated private paths.
stdout/stderr are never copied into responses or evidence. Raw files stay private.
"""
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ml'))
from data_adapter import inspect_file, confirm, convert, read_table
from domain_evaluation import suitability


def execute(request):
    action = request['action']
    from city_workflow import VERSION, inspect as city_inspect, confirm as city_confirm, import_city, forecast_city
    if action in ('city_check', 'city_train'):
        return forecast_city(request)
    raw = Path(request['file'])
    if action == 'inspect':
        if raw.suffix == '.csv':
            with raw.open(encoding='utf-8-sig', newline='') as stream:
                rows = csv.reader(stream, strict=True)
                fields = next(rows)
                if not 3 <= len(fields) <= 400 or any(not f or len(f) > 128 for f in fields):
                    raise ValueError('invalid headers')
                count = 0
                for row in rows:
                    count += 1
                    if len(row) != len(fields): raise ValueError('invalid row width')
                if not count: raise ValueError('no records')
        count = 0
        for fields, row, _, valid in read_table(raw):
            count += 1
            if not valid or len(fields) > 400 or any(not k or len(k) > 128 for k in fields):
                raise ValueError('invalid table')
            if count > 20000: raise ValueError('row limit')
        if not count: raise ValueError('no records')
        proposal = inspect_file(raw)
        try: proposal['city'] = city_inspect(raw)
        except ValueError: proposal['city'] = None  # Keep legacy sparse JSON research uploads compatible.
        from data_adapter import hash_json
        proposal['proposalSha256'] = hash_json({k:v for k,v in proposal.items() if k != 'proposalSha256'})
        return proposal
    if action == 'confirm':
        if request['review'].get('mode') == VERSION:
            return city_confirm(raw, request['proposal'], request['review'], request['actor'], request['acknowledgement'])
        return confirm(request['proposal'], request['review'], request['actor'], request['acknowledgement'])
    if action == 'import':
        if request['configuration'].get('mode') == VERSION:
            return import_city(request)
        data = convert(raw, request['configuration'])
        quality = suitability(data)
        # A valid upload is not a waiver of S7 quality/rights/task applicability.
        if quality['status'] == 'NOT_EVALUABLE': raise ValueError('not evaluable')
        dest = Path(request['normalized'])
        with dest.open('x', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False)
        return dict(outputSha256=data['normalized_sha256'], quality=quality)
    raise ValueError('unsupported action')


if __name__ == '__main__':
    # Java always writes UTF-8. -I ignores PYTHONUTF8 on Windows, so an
    # inherited legacy code page must not corrupt non-ASCII city names.
    sys.stdin.reconfigure(encoding='utf-8')
    try:
        result = dict(ok=True, value=execute(json.load(sys.stdin)))
    except Exception as error:
        # Never return parser excerpts, external field values, filesystem paths or secrets.
        # Only closed, non-sensitive classifications cross the process boundary.
        message = str(error) if isinstance(error, ValueError) else ''
        code = ('MODEL_RUNTIME_MISMATCH' if type(error).__name__ == 'PackageNotFoundError' or 'installed runtime differs' in message or message == 'Python 3.11 required' else
                'INSUFFICIENT_HISTORY_OR_COVERAGE' if any(s in message for s in ('insufficient', 'missing day', 'late-collected'))
                else 'DATA_CONFLICT' if 'conflict' in message else
                message if message in {'FILE_CHANGED','CONFIG_CHANGED','CITY_LEVEL_REQUIRED','FILE_METADATA_CONFLICT','AMBIGUOUS_FIELD_MAPPING','NO_VALID_TIME','CITY_FORM_REQUIRES_SYNTHETIC_TEST','CONFIRM_COLLECTION_TIME','CONFIRM_FIELD_MAPPING','CONFIRM_CITY_AND_RIGHTS','CONFIRM_TIMEZONE_AND_SAMPLING'} else 'ADAPTER_REJECTED')
        result = dict(ok=False, code=code)
    with Path(sys.argv[1]).open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, allow_nan=False)
