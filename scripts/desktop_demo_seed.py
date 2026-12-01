"""Generate original, deterministic traffic records for the Windows installer."""

import argparse
from datetime import date, timedelta
import json
from pathlib import Path


def generate():
    datasets, entities, observations = [], [], []
    names = {'DAY': '区域日趋势', 'HOUR': '区域小时规律', 'ROAD': '道路运行'}
    for grain, name in names.items():
        dataset = 'DESKTOP_DEMO_' + grain
        datasets.append(dict(id=dataset, logicalDatasetId=dataset, cityId='DESKTOP_DEMO',
                             cityName='示例城', name=name, sourceType='synthetic_test',
                             timezone='Asia/Shanghai', metric='speedKmh', unit='km/h',
                             coordinateSystem='WGS84', taskFamily=grain,
                             severeSpeedKmh=16, congestedSpeedKmh=32))
        for number in range(1, 4):
            region = str(number)
            target = 'R' + region if grain == 'ROAD' else region
            kind = 'ROAD' if grain == 'ROAD' else 'REGION'
            longitude, latitude = 120 + number * .025, 30 + number * .025
            entity = dict(id=target, datasetId=dataset, targetType=kind,
                          name=('示例路段' if kind == 'ROAD' else '示例区域') + region,
                          longitude=longitude, latitude=latitude, coordinateSystem='WGS84')
            if kind == 'ROAD':
                entity.update(endLongitude=longitude + .01, endLatitude=latitude + .002,
                              lengthKm=1, regionId=region, parentId=region, regionIds=[region])
            entities.append(entity)
            days = range(70) if grain == 'DAY' else range(63, 70)
            for offset in days:
                day = date(2026, 1, 1) + timedelta(days=offset)
                hours = range(24) if grain == 'HOUR' else [8]
                for hour in hours:
                    speed = 27 + 4 * number + (offset % 7) - (5 if hour in (8, 17) else 0)
                    ident = f'{target}-{day}-{hour}'
                    observations.append(dict(id=ident, datasetId=dataset, targetType=kind,
                                             targetId=target, localDate=str(day),
                                             observedAt=None if grain == 'DAY' else f'{day}T{hour:02}:00:00',
                                             grain='DAY' if grain == 'DAY' else 'HOUR' if grain == 'HOUR' else 'INSTANT',
                                             sampleCount=1, speedKmh=speed, speedSumKmh=speed,
                                             lengthKm=1 if kind == 'ROAD' else None,
                                             sourceRowId=ident, raw=dict(speed=speed)))
    return dict(schemaVersion='teacher-traffic-v1', datasets=datasets, entities=entities,
                observations=observations, sourceFiles={}, quality={'accepted': len(observations)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(generate(), output, ensure_ascii=False, indent=2)
