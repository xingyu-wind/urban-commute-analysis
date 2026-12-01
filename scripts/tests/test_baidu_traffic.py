import importlib.util, json, pathlib, tempfile, unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('baidu_traffic',pathlib.Path(__file__).parents[1]/'baidu_traffic.py')
b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b)

class CollectorTests(unittest.TestCase):
    def test_offline_idempotent_and_units(self):
        payload=json.dumps(dict(status=0,road_traffic=[dict(road_name='fixture',congestion_sections=[dict(speed=12.5,congestion_distance=1500,status=3)])])).encode()
        with tempfile.TemporaryDirectory() as td:
            c=b.Collector(td,{})
            self.assertFalse(c.ingest(payload,'fixture','2026-01-01T00:00:00Z')['reused'])
            self.assertTrue(c.ingest(payload,'fixture','2026-01-01T00:00:00Z')['reused'])
            result=json.loads(next(pathlib.Path(td).glob('*.accepted.json')).read_text())
            self.assertEqual(result['rows'][0]['congestedLengthKm'],1.5)
            self.assertEqual(result['mode'],'offline')
            self.assertEqual(result['rows'][0]['sourceType'],'baidu_official_response_offline')
    def test_status_failure_never_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError): b.Collector(td,{}).ingest(b'{"status":4}','fixture','2026-01-01T00:00:00Z')
            self.assertEqual(list(pathlib.Path(td).glob('*.accepted.json')),[])
    def test_retry_is_bounded_and_does_not_log_ak(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(b.os.environ,{'BAIDU_MAP_AK':'secret-fixture'}),patch.object(b.urllib.request,'urlopen',side_effect=TimeoutError('url secret-fixture')) as request,patch.object(b.time,'sleep'):
            c=b.Collector(td,{'retries':2})
            with self.assertRaises(RuntimeError): c.fetch(dict(id='fixture',kind='road',params={}))
            self.assertEqual(request.call_count,3)
            self.assertNotIn('secret-fixture',(pathlib.Path(td)/'events.jsonl').read_text())
    def test_invalid_numeric_values_never_become_physical_observations(self):
        response=dict(status=0,road_traffic=[dict(road_name='fixture',congestion_sections=[
            dict(speed=float('nan')),dict(speed=True),dict(speed=-1),dict(speed=0,congestion_distance=-1)])])
        rows=b.adapt(response,'fixture','2026-01-01T00:00:00Z')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['speedKmh'],0)
        self.assertIsNone(rows[0]['congestedLengthKm'])
    def test_offset_capture_uses_correct_utc_business_date(self):
        payload=dict(status=0,road_traffic=[dict(road_name='fixture',congestion_sections=[dict(speed=12)])])
        row=b.adapt(payload,'fixture','2026-11-15T01:00:00+08:00')[0]
        self.assertEqual(row['observedAt'],'2026-11-14T17:00:00+00:00')
        self.assertEqual(row['timezone'],'UTC')

if __name__=='__main__': unittest.main()
