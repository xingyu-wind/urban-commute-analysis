"""Independently recompute all held-out metrics, chronology and artifact checksums."""
import argparse
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path


def verify(root):
    checked=[]
    for path in sorted((root/'runs').glob('*/run.json')):
        result=json.loads(path.read_text(encoding='utf-8'))
        folder=path.parent
        evaluation=json.loads((folder/'evaluation.json').read_text(encoding='utf-8'))
        training=json.loads((folder/'training-input.json').read_text(encoding='utf-8'))
        assert len(result['predictions'])==7
        assert result['dataAsOf']==training['series'][-1]['date']
        for i,pred in enumerate(result['predictions']):
            assert date.fromisoformat(pred['date'])==date.fromisoformat(result['dataAsOf'])+timedelta(days=i+1)
            assert math.isfinite(pred['value']) and pred['value']>=0
        count=0
        for split in ('validation','test'):
            for name,stats in evaluation[split].items():
                actual=[]
                predicted=[]
                for window in stats['windows']:
                    assert date.fromisoformat(window['fittedThrough'])<date.fromisoformat(window['origin'])
                    actual.extend(window['actual'])
                    predicted.extend(window['predictions'])
                errors=[p-a for p,a in zip(predicted,actual)]
                mse=sum(e*e for e in errors)/len(errors)
                mae=sum(abs(e) for e in errors)/len(errors)
                mean=sum(actual)/len(actual)
                ss=sum((a-mean)**2 for a in actual)
                r2=None if ss==0 else 1-sum(e*e for e in errors)/ss
                assert stats['sampleCount']==len(actual)==14
                for metric,value in [('mse',mse),('mae',mae),('rmse',math.sqrt(mse)),('r2',r2)]:
                    assert stats[metric] is None if value is None else math.isclose(stats[metric],value,abs_tol=1e-8,rel_tol=1e-10)
                count+=1
        for name,expected in result['artifacts'].items():
            assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==expected
        checked.append(dict(run=folder.name,metricsVerified=count,forecastPoints=7,modelName=result['modelName'],modelVersion=result['modelVersion']))
    assert checked
    return dict(status='PASS',runs=len(checked),candidateMetricSets=sum(c['metricsVerified'] for c in checked),
                forecastPoints=7*len(checked),details=checked,
                method='independent scalar arithmetic, chronology and SHA256; no model deserialization')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    result=verify(Path(args.root))
    Path(args.output).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='details'}))
