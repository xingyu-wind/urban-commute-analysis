"""Source-aware short-history daily forecasting, independent of the legacy CITY contract.

JSON input: {series:[{date,value,sampleCount}], identity:{cityId,datasetId,
taskType,unit,timezone,sourceType,sourceHashes}}. Dates are business calendar dates.
"""
from __future__ import annotations
import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor

NAMES = ('naive', 'seasonal7', 'random_forest', 'xgboost')
CONFIG = dict(profile='teacher-seven-day-v1', seed=20261115, historyWindow=7,
              horizon=7, minDays=49, validationDays=14, testDays=14,
              strategy='expanding-origin recursive seven-day; no missing-label imputation',
              selection='validation MAE then RMSE then fixed candidate order; ML >=1% baseline improvement')


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def features(history, day):
    if len(history) < 7:
        raise ValueError('seven historical values required')
    return list(history[-7:]) + [float(np.mean(history[-7:])), float(np.std(history[-7:])),
                               day.weekday(), int(day.weekday() >= 5), day.month,
                               float(np.sin(2*np.pi*day.timetuple().tm_yday/365.2425)),
                               float(np.cos(2*np.pi*day.timetuple().tm_yday/365.2425))]


def fit(name, values, start):
    if name in NAMES[:2]:
        return None
    model = (RandomForestRegressor(n_estimators=80, max_depth=6, min_samples_leaf=2,
                                   n_jobs=1, random_state=CONFIG['seed']) if name == 'random_forest'
             else XGBRegressor(n_estimators=80, max_depth=2, learning_rate=.04, n_jobs=1,
                               tree_method='hist', objective='reg:squarederror', random_state=CONFIG['seed']))
    model.fit(np.asarray([features(values[:i], start + timedelta(days=i)) for i in range(7,len(values))]),
              np.asarray(values[7:]))
    return model


def predict(name, model, history, first_day):
    history = list(history)
    result = []
    for i in range(7):
        value = (history[-1] if name == 'naive' else history[-7] if name == 'seasonal7'
                 else float(model.predict(np.asarray([features(history, first_day+timedelta(days=i))]))[0]))
        # Physical nonnegative targets; deliberately no legacy 0–10 index cap.
        value = max(0., float(value))
        result.append(value)
        history.append(value)
    return result


def metrics(actual, predicted):
    actual, predicted = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    errors = predicted - actual
    mse = float(np.mean(errors**2))
    denominator = float(np.sum((actual-np.mean(actual))**2))
    return dict(mse=mse, rmse=float(np.sqrt(mse)), mae=float(np.mean(np.abs(errors))),
                r2=None if denominator == 0 else 1-float(np.sum(errors**2))/denominator,
                sampleCount=int(actual.size))


def backtest(name, values, start, origins):
    windows = []
    actual, predicted = [], []
    for origin in origins:
        model = fit(name, values[:origin], start)
        forecast = predict(name, model, values[:origin], start+timedelta(days=origin))
        truth = values[origin:origin+7]
        windows.append(dict(origin=(start+timedelta(days=origin)).isoformat(),
                            fittedThrough=(start+timedelta(days=origin-1)).isoformat(),
                            trainingSampleCount=origin-7, actual=truth, predictions=forecast))
        actual.extend(truth)
        predicted.extend(forecast)
    return dict(**metrics(actual,predicted), windows=windows)


def select(validation):
    key = lambda name: (validation[name]['mae'],validation[name]['rmse'],NAMES.index(name))
    baseline, winner = min(NAMES[:2],key=key), min(NAMES,key=key)
    return baseline if winner in NAMES[2:] and validation[winner]['mae'] >= validation[baseline]['mae']*.99 else winner


def train_series(series, identity, output):
    if len(series) < CONFIG['minDays']:
        raise ValueError('at least 49 consecutive daily labels required for 21 train + 14 validation + 14 test')
    start = date.fromisoformat(series[0]['date'])
    for i,row in enumerate(series):
        if date.fromisoformat(row['date']) != start+timedelta(days=i):
            raise ValueError('nonconsecutive dates; select a documented continuous segment')
        if not np.isfinite(float(row['value'])) or float(row['value']) < 0 or row.get('sampleCount',1) < 1:
            raise ValueError('invalid observed label')
    for key in ('cityId','datasetId','taskType','unit','timezone','sourceType','sourceHashes'):
        if key not in identity:
            raise ValueError('missing task identity: '+key)
    values = [float(row['value']) for row in series]
    n = len(values)
    validation = {name:backtest(name,values,start,range(n-28,n-14,7)) for name in NAMES}
    selected = select(validation) # Frozen before touching test scores.
    test = {name:backtest(name,values,start,range(n-14,n,7)) for name in NAMES}
    final_model = fit(selected,values,start)
    future = predict(selected,final_model,values,start+timedelta(days=n))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    runtime = {name:version(name) for name in ('numpy','scikit-learn','xgboost','joblib')}
    config = dict(**CONFIG, runtime=runtime, codeSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    model_version = digest(dict(series=series,identity=identity,config=config))
    evaluation = dict(selected=selected, selectionReason=CONFIG['selection'],validation=validation,test=test,
                      boundaries=dict(trainEnd=series[n-29]['date'],validationStart=series[n-28]['date'],
                                      validationEnd=series[n-15]['date'],testStart=series[n-14]['date'],testEnd=series[-1]['date']))
    write(output/'training-input.json',dict(series=series,identity=identity))
    write(output/'evaluation.json',evaluation)
    joblib.dump(dict(model=final_model,name=selected,history=values,config=config),output/'model.joblib')
    now = datetime.now(timezone.utc).isoformat()
    result = dict(**identity, modelVersion=model_version,modelName=selected,trainedAt=now,generatedAt=now,
                  dataCutoff=(start+timedelta(days=n)).isoformat(),dataAsOf=series[-1]['date'],
                  config=config,metrics={k:v for k,v in test[selected].items() if k!='windows'},
                  history=series[-28:],predictions=[dict(date=(start+timedelta(days=n+i)).isoformat(),value=round(v,6)) for i,v in enumerate(future)],
                  inputSha256=digest(dict(series=series,identity=identity)),
                  artifacts={name:hashlib.sha256((output/name).read_bytes()).hexdigest() for name in ('evaluation.json','training-input.json','model.joblib')})
    write(output/'run.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    data=json.loads(Path(args.input).read_text(encoding='utf-8-sig'))
    result=train_series(data['series'],data['identity'],args.output)
    print(json.dumps(dict(modelVersion=result['modelVersion'],modelName=result['modelName'],metrics=result['metrics'])))


if __name__=='__main__':
    main()
