import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from teacher_forecast import features, metrics, predict, select, train_series


class TeacherForecastTests(unittest.TestCase):
    def test_constant_r2_and_negative_r2(self):
        self.assertIsNone(metrics([2,2],[3,3])['r2'])
        self.assertLess(metrics([1,2],[10,10])['r2'],0)

    def test_recursive_lags_use_predictions(self):
        class Model:
            def predict(self,x):
                return [x[0][6]+1]
        self.assertEqual(predict('random_forest',Model(),[1]*7,date(2026,1,1)),[2,3,4,5,6,7,8])

    def test_no_index_ten_cap(self):
        self.assertEqual(predict('naive',None,[120]*7,date(2026,1,1)),[120]*7)

    def test_features_only_past(self):
        self.assertEqual(features(list(range(7)),date(2026,1,1))[:7],list(range(7)))

    def test_validation_fallback(self):
        data={n:dict(mae=m,rmse=m) for n,m in [('naive',1.),('seasonal7',2.),('random_forest',.995),('xgboost',1.1)]}
        self.assertEqual(select(data),'naive')

    def test_gap_rejected_before_any_fit(self):
        rows=[dict(date=(date(2026,1,1)+timedelta(days=i+(i>=30))).isoformat(),value=1,sampleCount=1) for i in range(49)]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'nonconsecutive'):
                train_series(rows,{},Path(tmp)/'run')


if __name__=='__main__':
    unittest.main()
