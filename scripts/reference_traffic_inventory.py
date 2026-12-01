"""Read a bounded MySQL dump subset as data, never execute SQL.

Only the three teacher traffic tables are exported. All record files stay under
the repository's ignored data/private directory. This is inventory, not ETL
admission: units, coordinate system, timezone and observation provenance remain
unverified. SQL strings and decimal lexemes are preserved without conversion.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / 'data' / 'private'
TABLES = ('his_traffic_data', 'district_traffic_data', 'road_traffic_data')
SOURCE_TYPE = 'teacher_reference_unverified'
IDENT = r'(?:`([A-Za-z_][A-Za-z_0-9]*)`|([A-Za-z_][A-Za-z_0-9]*))'


class DumpError(ValueError):
    """Messages contain positions and fixed labels, never input values."""


def statements(text):
    """Split semicolons outside MySQL strings/comments; reject truncated input."""
    buf, quote, i = [], None, 0
    while i < len(text):
        c = text[i]
        if quote:
            buf.append(c)
            if c == '\\' and quote != '`':
                i += 1
                if i >= len(text):
                    raise DumpError('truncated escape')
                buf.append(text[i])
            elif c == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    i += 1
                    buf.append(text[i])
                else:
                    quote = None
        elif text.startswith('/*', i):
            end = text.find('*/', i + 2)
            if end < 0:
                raise DumpError('unterminated comment')
            # Executable comments are deliberately never interpreted.
            comment = text[i + 2:end]
            if comment.startswith('!') and re.search(r'\b(?:INSERT|REPLACE|UPDATE|DELETE|CREATE)\b', comment, re.I) and any(re.search(r'\b' + t + r'\b', comment, re.I) for t in TABLES):
                raise DumpError('traffic data inside executable comment is unsupported')
            buf.append(' ')
            i = end + 1
        elif c == '#' or (text.startswith('--', i) and (i + 2 == len(text) or text[i + 2].isspace())):
            end = text.find('\n', i)
            if end < 0:
                i = len(text)
                continue
            buf.append('\n')
            i = end
        elif c in "'\"`":
            quote = c
            buf.append(c)
        elif c == ';':
            statement = ''.join(buf).strip()
            if statement:
                yield statement
            buf = []
        else:
            buf.append(c)
        i += 1
    if quote:
        raise DumpError('unterminated quoted token')
    if ''.join(buf).strip():
        raise DumpError('statement missing final semicolon')


def split_top(text):
    """Split a CREATE body by top-level commas, preserving quoted comments."""
    parts, start, depth, quote, i = [], 0, 0, None, 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == '\\' and quote != '`':
                i += 1
            elif c == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    i += 1
                else:
                    quote = None
        elif c in "'\"`":
            quote = c
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        elif c == ',' and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
        if depth < 0:
            raise DumpError('unbalanced CREATE parentheses')
        i += 1
    if quote or depth:
        raise DumpError('unbalanced CREATE body')
    return parts + [text[start:].strip()]


def names(text):
    result = []
    for part in text.split(','):
        m = re.fullmatch(IDENT, part.strip())
        if not m:
            raise DumpError('unsupported column identifier')
        result.append(m[1] or m[2])
    if len(set(result)) != len(result):
        raise DumpError('duplicate columns')
    return result


def values(text):
    """Accept only tuples of NULL, finite numeric literals and SQL strings."""
    i, n = 0, len(text)
    escapes = {'0': '\0', 'b': '\b', 'n': '\n', 'r': '\r', 't': '\t', 'Z': '\x1a', "'": "'", '"': '"', '\\': '\\', '%': '\\%', '_': '\\_'}
    def space():
        nonlocal i
        while i < n and text[i].isspace():
            i += 1
    while True:
        space()
        if i >= n or text[i] != '(':
            raise DumpError('expected VALUES tuple')
        i += 1
        row = []
        while True:
            space()
            if i < n and text[i] == "'":
                i += 1
                chars, closed = [], False
                while i < n:
                    c = text[i]
                    i += 1
                    if c == '\\':
                        if i >= n or text[i] not in escapes:
                            raise DumpError('unsupported string escape')
                        chars.append(escapes[text[i]])
                        i += 1
                    elif c == "'":
                        if i < n and text[i] == "'":
                            chars.append("'")
                            i += 1
                        else:
                            closed = True
                            break
                    else:
                        chars.append(c)
                if not closed:
                    raise DumpError('unterminated VALUES string')
                row.append(''.join(chars))
            else:
                m = re.match(r'(NULL|[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)', text[i:], re.I)
                if not m:
                    raise DumpError('unsupported VALUES expression')
                token = m[0]
                i += len(token)
                row.append(None if token.upper() == 'NULL' else token)
            space()
            if i < n and text[i] == ',':
                i += 1
                continue
            if i >= n or text[i] != ')':
                raise DumpError('expected VALUES delimiter')
            i += 1
            yield row
            break
        space()
        if i == n:
            return
        if text[i] != ',':
            raise DumpError('unsupported INSERT suffix')
        i += 1


def parse_dump(text):
    if re.search(r'\b(?:NO_BACKSLASH_ESCAPES|ANSI_QUOTES)\b', text, re.I):
        raise DumpError('unsupported SQL quoting mode')
    schemas, records, inserts = {}, {t: [] for t in TABLES}, Counter()
    for number, sql in enumerate(statements(text), 1):
        create = re.match(r'CREATE\s+TABLE\s+' + IDENT, sql, re.I)
        insert = re.match(r'INSERT\s+INTO\s+' + IDENT, sql, re.I)
        match = create or insert
        if not match:
            # Ignore ordinary dump setup, but never silently discard a write to
            # an allowlisted table using an unsupported grammar (e.g. REPLACE).
            if re.match(r'(?:INSERT|REPLACE|UPDATE|DELETE|CREATE)\b', sql, re.I) and any(re.search(r'\b' + t + r'\b', sql, re.I) for t in TABLES):
                raise DumpError(f'unsupported traffic statement {number}')
            continue
        table = (match[1] or match[2]).lower()
        if table not in TABLES:
            qualified = re.match(r'\s*\.\s*' + IDENT, sql[match.end():])
            if qualified and (qualified[1] or qualified[2]).lower() in TABLES:
                raise DumpError(f'qualified traffic table unsupported at statement {number}')
            continue
        try:
            tail = sql[match.end():].strip()
            if create:
                m = re.fullmatch(r'\((.*)\)\s*(?:ENGINE\s*=.*)?', tail, re.I | re.S)
                if not m or table in schemas:
                    raise DumpError('unsupported or duplicate CREATE')
                columns = []
                for part in split_top(m[1]):
                    if re.match(r'(?:PRIMARY|UNIQUE|KEY|INDEX|CONSTRAINT|FOREIGN|CHECK)\b', part, re.I):
                        continue
                    col = re.match(IDENT + r'\s+', part)
                    if not col:
                        raise DumpError('unsupported CREATE column')
                    columns.append(col[1] or col[2])
                if not columns or len(set(columns)) != len(columns):
                    raise DumpError('empty or duplicate CREATE columns')
                schemas[table] = columns
            else:
                if table not in schemas:
                    raise DumpError('INSERT before CREATE')
                explicit = re.match(r'\(([^()]*)\)\s*', tail, re.S)
                columns = names(explicit[1]) if explicit else schemas[table]
                if explicit:
                    tail = tail[explicit.end():]
                if set(columns) != set(schemas[table]):
                    raise DumpError('INSERT must specify every known column')
                m = re.match(r'VALUES\s*', tail, re.I)
                if not m:
                    raise DumpError('only literal VALUES is supported')
                for row in values(tail[m.end():]):
                    if len(row) != len(columns):
                        raise DumpError('column/value count mismatch')
                    records[table].append(dict(zip(columns, row)))
                inserts[table] += 1
        except DumpError as exc:
            raise DumpError(f'{table} statement {number}: {exc}') from None
    if set(schemas) != set(TABLES):
        raise DumpError('all three traffic CREATE definitions are required')
    return schemas, records, inserts


def table_report(table, columns, rows, insert_count):
    time_field = {'his_traffic_data': 'collect_time', 'district_traffic_data': 'time_human', 'road_traffic_data': 'record_time'}[table]
    date_counts, invalid_dates = Counter(), 0
    formats = {8: '%Y%m%d', 12: '%Y%m%d%H%M', 14: '%Y%m%d%H%M%S'}
    for row in rows:
        value = row.get(time_field)
        try:
            parsed = datetime.strptime(value, formats[len(value)])
            date_counts[parsed.isoformat()] += 1
        except (KeyError, TypeError, ValueError):
            invalid_dates += 1
    identities, exact, id_conflicts = {}, set(), 0
    duplicate_rows = 0
    for row in rows:
        canonical = json.dumps(row, sort_keys=True, ensure_ascii=False)
        duplicate_rows += canonical in exact
        exact.add(canonical)
        key = row.get('id')
        if key is not None and key in identities and identities[key] != canonical:
            id_conflicts += 1
        if key is not None:
            identities[key] = canonical
    coordinate_field = 'location' if table == 'road_traffic_data' else 'center_point'
    pairs, invalid_coordinates, missing_coordinates = [], 0, 0
    for row in rows:
        raw = row.get(coordinate_field)
        if raw is None or raw == '':
            missing_coordinates += 1
            continue
        try:
            parts = raw.split(',')
            pair = tuple(Decimal(p.strip()) for p in parts)
            if len(pair) != 2 or not all(p.is_finite() for p in pair):
                raise ValueError()
            pairs.append(pair)
        except (InvalidOperation, ValueError, AttributeError):
            invalid_coordinates += 1
    metric_columns = [c for c in ('congest_index', 'avg_speed', 'congest_length', 'congest_ratio',
                                  'flow_index', 'flow_ratio', 'traffic_index', 'speed', 'length') if c in columns]
    metrics = {}
    for column in metric_columns:
        numeric, missing, nonnumeric = [], 0, 0
        for row in rows:
            value = row[column]
            if value is None or value == '':
                missing += 1
                continue
            try:
                number = Decimal(value)
                if not number.is_finite():
                    raise InvalidOperation()
                numeric.append(number)
            except (InvalidOperation, ValueError):
                nonnumeric += 1
        metrics[column] = dict(numeric=len(numeric), missing=missing, nonnumeric=nonnumeric,
                               negative=sum(n < 0 for n in numeric),
                               min=str(min(numeric)) if numeric else None, max=str(max(numeric)) if numeric else None,
                               unit_and_semantics='unverified; no normalization or clipping')
    key_fields = {'his_traffic_data': ['city', 'area_id', 'collect_time'],
                  'district_traffic_data': ['city', 'dist_code', 'road_type', 'time_human'],
                  'road_traffic_data': ['city', 'road_seg_id', 'record_time']}[table]
    business_seen, duplicate_keys, conflicting_keys, incomplete_keys = {}, 0, 0, 0
    for row in rows:
        key = tuple(row.get(c) for c in key_fields)
        if any(v is None or v == '' for v in key):
            incomplete_keys += 1
            continue
        content = {c: v for c, v in row.items() if c != 'id'}
        if key in business_seen:
            duplicate_keys += 1
            conflicting_keys += business_seen[key] != content
        business_seen[key] = content
    return dict(columns=columns, rows=len(rows), insert_statements=insert_count,
                missing_by_column={c: sum(r[c] is None or r[c] == '' for r in rows) for c in columns},
                exact_duplicate_rows=duplicate_rows, conflicting_id_rows=id_conflicts,
                candidate_business_key=dict(fields=key_fields, duplicate_rows=duplicate_keys,
                                            conflicting_rows=conflicting_keys, incomplete_rows=incomplete_keys,
                                            status='inventory heuristic; not an approved ETL identity'),
                metric_ranges=metrics,
                date_field=time_field, date_min=min(date_counts, default=None), date_max=max(date_counts, default=None),
                distinct_time_values=len(date_counts), invalid_or_missing_dates=invalid_dates,
                timezone='unverified; date strings preserved without timezone assignment',
                cities=dict(sorted(Counter(r.get('city') for r in rows if r.get('city')).items())),
                coordinates=dict(field=coordinate_field, parsed_pairs=len(pairs), missing=missing_coordinates,
                                 invalid=invalid_coordinates, x_min=str(min(p[0] for p in pairs)) if pairs else None,
                                 x_max=str(max(p[0] for p in pairs)) if pairs else None,
                                 y_min=str(min(p[1] for p in pairs)) if pairs else None,
                                 y_max=str(max(p[1] for p in pairs)) if pairs else None,
                                 outside_lonlat_bounds=sum(abs(p[0]) > 180 or abs(p[1]) > 90 for p in pairs),
                                 coordinate_system='unverified; bounds do not establish CRS'))


def extract(input_path, output_path):
    source, output = Path(input_path).resolve(strict=True), Path(output_path).resolve()
    private = PRIVATE.resolve()
    if not output.is_relative_to(private) or output == private:
        raise DumpError('output must be a new child directory of repository data/private')
    if output.exists():
        raise DumpError('output already exists; overwrite refused')
    # Guard the actual path against symlink escapes and require the repository's
    # ignore rule rather than relying on a filename convention.
    import subprocess
    ignored = subprocess.run(['git', 'check-ignore', '-q', '--', str(output)], cwd=ROOT, capture_output=True)
    if ignored.returncode != 0:
        raise DumpError('output is not Git ignored')
    raw = source.read_bytes()
    schemas, records, inserts = parse_dump(raw.decode('utf-8-sig', errors='strict'))
    report = dict(source_type=SOURCE_TYPE, source_sha256=hashlib.sha256(raw).hexdigest(), source_bytes=len(raw),
                  notice='Read-only reference extraction. Not admitted traffic observations. No SQL executed. No accounts, predictions or precomputed analyses exported.',
                  tables={t: table_report(t, schemas[t], records[t], inserts[t]) for t in TABLES})
    output.mkdir(parents=True, exist_ok=False)
    for table in TABLES:
        (output / f'{table}.json').write_text(json.dumps(dict(source_type=SOURCE_TYPE, rows=records[table]), ensure_ascii=False, indent=2), encoding='utf-8')
        with (output / f'{table}.csv').open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=schemas[table])
            writer.writeheader()
            writer.writerows(records[table])
    (output / 'inventory.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        report = extract(args.input, args.output)
    except DumpError as exc:
        parser.exit(2, f'Reference extraction refused: {exc}. No SQL executed.\n')
    except (OSError, UnicodeError):
        # Input/path/codec exceptions may contain private text. Do not echo them.
        parser.exit(2, 'Reference extraction failed; unsupported input, unsafe/existing output or unreadable file. No SQL executed.\n')
    print(json.dumps({'source_type': SOURCE_TYPE, 'rows': {t: v['rows'] for t, v in report['tables'].items()}}, ensure_ascii=False))


if __name__ == '__main__':
    main()
