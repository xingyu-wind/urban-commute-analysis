"""Independent original-cache checks for Stage 2 physical units and spatial links."""
import argparse,collections,hashlib,json
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,default=ROOT/'data/private/teacher-stage2/active/normalized.json');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    source=ROOT/'data/private/teacher-stage1/normalized.json';old=json.loads(source.read_text(encoding='utf-8'));new=json.loads(a.input.read_text(encoding='utf-8'))
    metadata={d['id']:d for d in new['datasets']};old_rows={(r['datasetId'],r['sourceRowId']):r for r in old['observations']}
    reference=[r for r in new['observations'] if r['datasetId'].startswith('REF_')]
    for r in reference:
        previous=old_rows[(metadata[r['datasetId']]['logicalDatasetId'],r['sourceRowId'])]
        assert r['raw']==previous['raw']
        assert all(r[k]==previous[k] for k in ('speedKmh','congestionIndex','localDate','observedAt','sampleCount','targetId'))
        assert all(r[k] is None for k in ('lengthKm','congestedLengthKm','travelTimeSeconds'))
    region_path=ROOT/'data/private/source-completion-20261115/chicago-region-sample.json'
    regions={r['region_id']:r for r in json.loads(region_path.read_text(encoding='utf-8'))}
    checked=0;observed={};unmatched=set()
    for r in new['observations']:
        if not r['datasetId'].startswith('CHICAGO_ROADS'):continue
        raw=r['raw'];coords=[(Decimal(raw['start_longitude']),Decimal(raw['start_latitude'])),(Decimal(raw['end_longitude']),Decimal(raw['end_latitude']))]
        expected=sorted([i for i,region in regions.items() if all(Decimal(region['west'])<=lon<=Decimal(region['east']) and Decimal(region['south'])<=lat<=Decimal(region['north']) for lon,lat in coords)],key=int)
        assert r['regionIds']==expected and r['regionId']==(expected[0] if len(expected)==1 else None)
        assert abs(r['lengthKm']-float(raw['length'])*1.609344)<1e-12
        assert abs(r['speedKmh']-float(raw['speed'])*1.609344)<1e-12
        observed[(r['datasetId'],r['targetId'])]=expected;checked+=1
        if not expected:unmatched.add((r['datasetId'],r['targetId']))
    seven={target:ids for (ds,target),ids in observed.items() if ds=='CHICAGO_ROADS_7D_V2'}
    assert seven['127']==['8'] and seven['129']==['4'] and seven['133']==[]
    assert len(new['datasets'])==53 and len(new['observations'])==81213 and len(reference)==9353
    assert sha(source)=='492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832'
    result=dict(passed=True,inputSha256=sha(a.input),originalBundleSha256=sha(source),
        datasets=53,observations=81213,referenceRowsComparedWithOriginal=9353,
        referenceRawAndIndexSpeedCalendarPreserved=True,unverifiedPhysicalQuantitiesNull=True,
        independentlyCheckedRoadObservations=checked,boundarySourceSha256=sha(region_path),
        membershipMethod='independent Decimal full-endpoint containment against source official region rectangles',
        sevenDayRoadRegions=seven,unmatchedSegments=len(unmatched),unmatchedPolicy='no nearest or guessed assignment')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result))
if __name__=='__main__':main()
