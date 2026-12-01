import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import reference_traffic_inventory as inventory


def dump(values="(1,'北京',NULL)", columns='`id`,`city`,`collect_time`'):
    prefix = ''.join(f'CREATE TABLE `{t}` (`id` int,`city` varchar(50),`collect_time` varchar(50),PRIMARY KEY (`id`)) ENGINE=InnoDB;' for t in inventory.TABLES)
    return prefix + f'INSERT INTO his_traffic_data ({columns}) VALUES {values};'


def test_literals_multiline_comments_and_exclusion():
    sql = dump("(1,'中文;--/*文字*/\\nO\\\'Brien',NULL),\n(2,'double''quote','20260401')")
    sql += "CREATE TABLE sys_user (`password` text); INSERT INTO sys_user VALUES ('private-password');"
    sql += "INSERT INTO traffic_prediction_ml VALUES ('fake forecast'); INSERT INTO part1 VALUES ('fake analysis');"
    schemas, records, inserts = inventory.parse_dump(sql)
    assert set(schemas) == set(inventory.TABLES)
    assert records['his_traffic_data'][0]['city'] == "中文;--/*文字*/\nO'Brien"
    assert records['his_traffic_data'][1]['city'] == "double'quote"
    assert inserts['his_traffic_data'] == 1
    assert 'private-password' not in json.dumps(records)
    assert 'fake forecast' not in json.dumps(records)


def test_implicit_and_reordered_columns_preserve_numbers():
    sql = dump("('北京',1,1.25e2)", '`city`,`id`,`collect_time`')
    sql += "INSERT INTO his_traffic_data VALUES (2,'上海',NULL);"
    rows = inventory.parse_dump(sql)[1]['his_traffic_data']
    assert rows[0] == {'id': '1', 'city': '北京', 'collect_time': '1.25e2'}
    assert rows[1]['collect_time'] is None


@pytest.mark.parametrize('tail', [
    "INSERT INTO his_traffic_data VALUES (1,'x');",
    "INSERT INTO his_traffic_data VALUES (1,'x',NOW());",
    "INSERT INTO his_traffic_data VALUES (1,'x',NULL) ON DUPLICATE KEY UPDATE city='x';",
    "INSERT INTO his_traffic_data VALUES (1,'x',NULL),;",
    "INSERT INTO his_traffic_data VALUES (1,'x',NULL)",
    "INSERT INTO his_traffic_data VALUES (1,'x\\q',NULL);",
    "INSERT INTO his_traffic_data (`id`,`city`) VALUES (1,'x');",
    "REPLACE INTO his_traffic_data VALUES (1,'x',NULL);",
    "INSERT IGNORE INTO his_traffic_data VALUES (1,'x',NULL);",
    "INSERT INTO his_traffic_data VALUES (1,'unterminated,NULL);",
])
def test_unsupported_traffic_format_is_not_silently_ignored(tail):
    with pytest.raises(inventory.DumpError):
        inventory.parse_dump(dump() + tail)


def test_expression_is_never_executed(tmp_path):
    marker = tmp_path / 'injection'
    sql = dump(f"(1,__import__('pathlib').Path('{marker.as_posix()}').touch(),NULL)")
    with pytest.raises(inventory.DumpError):
        inventory.parse_dump(sql)
    assert not marker.exists()


def test_inventory_dates_duplicates_conflicts_missing_and_coordinates():
    rows = [dict(id='1', city='北京', collect_time='20260131', center_point='116.2,39.8'),
            dict(id='1', city='北京', collect_time='20260131', center_point='116.2,39.8'),
            dict(id='1', city='北京', collect_time='20260230', center_point='12960223,4828790'),
            dict(id='2', city=None, collect_time=None, center_point=None),
            dict(id='3', city='北京', collect_time='20260201', center_point='bad')]
    result = inventory.table_report('his_traffic_data', list(rows[0]), rows, 2)
    assert result['rows'] == 5
    assert result['exact_duplicate_rows'] == 1
    assert result['conflicting_id_rows'] == 1
    assert result['date_min'] == '2026-01-31T00:00:00'
    assert result['date_max'] == '2026-02-01T00:00:00'
    assert result['invalid_or_missing_dates'] == 2
    assert result['coordinates']['outside_lonlat_bounds'] == 1
    assert result['coordinates']['invalid'] == 1
    assert result['coordinates']['missing'] == 1
    assert result['missing_by_column']['city'] == 1


def test_output_whitelist_and_reject_existing(tmp_path, monkeypatch):
    # Isolate filesystem output while retaining the ignored-path check contract.
    monkeypatch.setattr(inventory, 'PRIVATE', tmp_path / 'private')
    import subprocess
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess([], 0))
    source = tmp_path / 'input.sql'
    source.write_text(dump() + "INSERT INTO sys_user VALUES ('secret-password');", encoding='utf-8')
    output = tmp_path / 'private' / 'new'
    report = inventory.extract(source, output)
    assert report['source_type'] == 'teacher_reference_unverified'
    assert len(report['source_sha256']) == 64
    assert len(list(output.iterdir())) == 7
    assert all('secret-password' not in p.read_text(encoding='utf-8') for p in output.iterdir())
    assert 'teacher_reference_unverified' in (output / 'his_traffic_data.json').read_text(encoding='utf-8')
    with pytest.raises(inventory.DumpError, match='already exists'):
        inventory.extract(source, output)


def test_output_path_escape_and_nonignored_rejected(tmp_path, monkeypatch):
    source = tmp_path / 'input.sql'
    source.write_text(dump(), encoding='utf-8')
    monkeypatch.setattr(inventory, 'PRIVATE', tmp_path / 'private')
    for target in [tmp_path / 'outside', tmp_path / 'private', tmp_path / 'private' / '..' / 'escape']:
        with pytest.raises(inventory.DumpError, match='new child'):
            inventory.extract(source, target)
    import subprocess
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess([], 1))
    with pytest.raises(inventory.DumpError, match='Git ignored'):
        inventory.extract(source, tmp_path / 'private' / 'new')


def test_parse_failure_leaves_no_output(tmp_path, monkeypatch):
    source = tmp_path / 'input.sql'
    source.write_text(dump() + '/* unterminated', encoding='utf-8')
    monkeypatch.setattr(inventory, 'PRIVATE', tmp_path / 'private')
    import subprocess
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess([], 0))
    output = tmp_path / 'private' / 'new'
    with pytest.raises(inventory.DumpError):
        inventory.extract(source, output)
    assert not output.exists()


def test_required_schema_and_quoting_modes():
    with pytest.raises(inventory.DumpError, match='all three'):
        inventory.parse_dump('CREATE TABLE his_traffic_data (`id` int);')
    with pytest.raises(inventory.DumpError, match='quoting mode'):
        inventory.parse_dump(dump() + "SET SQL_MODE='NO_BACKSLASH_ESCAPES';")


def test_qualified_traffic_table_is_rejected():
    with pytest.raises(inventory.DumpError, match='qualified'):
        inventory.parse_dump(dump() + "INSERT INTO `db`.`his_traffic_data` VALUES (1,'x',NULL);")


def test_create_comments_parentheses_and_literal_strings():
    text = dump("(1,'逗号,括号()分号;',NULL)")
    text = text.replace('`id` int,', "`id` decimal(10,2) COMMENT '逗号,括号()分号;',", 1)
    assert inventory.parse_dump(text)[1]['his_traffic_data'][0]['city'] == '逗号,括号()分号;'


def test_metric_ranges_preserve_unverified_values():
    rows = [dict(id='1', city='北京', collect_time='20260101', flow_ratio='-1', congest_index='14.3890'),
            dict(id='2', city='北京', collect_time='20260102', flow_ratio='--', congest_index='1.2'),
            dict(id='3', city='北京', collect_time='20260103', flow_ratio=None, congest_index='0')]
    report = inventory.table_report('his_traffic_data', list(rows[0]), rows, 1)
    assert report['metric_ranges']['congest_index']['max'] == '14.3890'
    assert report['metric_ranges']['flow_ratio']['negative'] == 1
    assert report['metric_ranges']['flow_ratio']['nonnumeric'] == 1
    assert report['metric_ranges']['flow_ratio']['missing'] == 1
    assert rows[0]['congest_index'] == '14.3890'


def test_candidate_business_conflict_and_executable_comments():
    rows = [dict(id='1', city='北京', area_id='area', collect_time='20260101', avg_speed='20'),
            dict(id='2', city='北京', area_id='area', collect_time='20260101', avg_speed='21')]
    report = inventory.table_report('his_traffic_data', list(rows[0]), rows, 1)
    assert report['candidate_business_key']['duplicate_rows'] == 1
    assert report['candidate_business_key']['conflicting_rows'] == 1
    with pytest.raises(inventory.DumpError, match='executable comment'):
        inventory.parse_dump(dump() + "/*! INSERT INTO his_traffic_data VALUES (1,'x',NULL) */;")
