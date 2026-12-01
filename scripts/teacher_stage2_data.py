"""Append-only Stage 2 unit/geometry corrections, rebuilt from original caches.

The original Stage 1 bundle and evidence are never rewritten. Only an explicit
new output directory is accepted. No database is modified by this builder.
"""
from __future__ import annotations
import argparse,collections,copy,hashlib,json
from pathlib import Path
from teacher_data_prepare import ROOT,prepare,token,digest

def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')

def build(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    original_path=ROOT/'data/private/teacher-stage1/normalized.json'
    original_sha=digest(original_path)
    if original_sha!='492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832':
        raise ValueError('Stage 1 immutable baseline changed')
    fresh=prepare(output/'prepared')
    nyc_path=ROOT/'data/private/teacher-stage1-nyc-v2/normalized.json'
    nyc=json.loads(nyc_path.read_text(encoding='utf-8'))
    # Reuse the already-corrected NYC append-only version exactly, rather than
    # creating another version or changing its recorded research unit evidence.
    for key in ('datasets','entities','observations'):
        fresh[key]=[r for r in fresh[key] if r.get('datasetId',r.get('id')) not in ('NYC_RECENT','NYC_HISTORY')]
        fresh[key].extend(copy.deepcopy(nyc[key]))
    mapping={d['id']:d['id']+'_V2' for d in fresh['datasets']
             if d['id'].startswith('REF_') or d['id'] in ('CHICAGO_DAILY','CHICAGO_ROADS','CHICAGO_ROADS_7D')}
    if len(mapping)!=48:raise ValueError('Unexpected correction scope')
    for d in fresh['datasets']:
        old=d['id']
        if old not in mapping:continue
        family=old.rsplit('_',1)[-1] if old.startswith('REF_') else 'DAILY' if old=='CHICAGO_DAILY' else 'ROADS'
        d.update(id=mapping[old],logicalDatasetId=old,taskFamily=family,supersedes=old,
            semanticVersion='teacher-stage2-20261116',
            correctionReason='Unverified reference physical lengths excluded; official Chicago road-region containment recorded')
        if old=='CHICAGO_DAILY':
            d.update(linkedHourlyDatasetId='CHICAGO_HOURLY',linkedRoadDatasetId='CHICAGO_ROADS_7D_V2')
    for key in ('entities','observations'):
        for r in fresh[key]:
            old=r['datasetId']
            if old in mapping:
                r['datasetId']=mapping[old]
                if key=='observations':r['id']=token(r['datasetId']+'|'+r['sourceRowId'])
    fresh['quality']['stage2Correction']=dict(sourceBundleSha256=original_sha,nycCorrectionSha256=digest(nyc_path),
        referenceLengthUnit='unverified; raw preserved; physical values null',
        spatialAssociation='Official traffic-region bounding rectangles; full supplied segment containment; all matching IDs retained')
    fresh['correctionManifest']=dict(stage='teacher-reproduction-stage2',supersedes=mapping,
        originalBundleSha256=original_sha,codeSha256={p.name:digest(p) for p in (Path(__file__),ROOT/'scripts/teacher_data_prepare.py')})
    target=output/'normalized.json'
    target.write_text(json.dumps(fresh,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    reference=[r for r in fresh['observations'] if r['datasetId'].startswith('REF_')]
    seven=[e for e in fresh['entities'] if e['datasetId']=='CHICAGO_ROADS_7D_V2']
    checks=dict(activeDatasets=len(fresh['datasets'])==53,activeObservations=len(fresh['observations'])==81213,
        referenceRows=len(reference)==9353,
        referencePhysicalQuantitiesUnknown=all(r['lengthKm'] is None and r['congestedLengthKm'] is None and r['travelTimeSeconds'] is None for r in reference),
        rawReferenceLengthRetained=any(r['raw'].get('length') is not None for r in reference),
        road127Region8=any(e['id']=='127' and '8' in e['regionIds'] for e in seven),
        chicagoPhysicalLengthsStillKnown=all(r['lengthKm'] is not None for r in fresh['observations'] if r['datasetId']=='CHICAGO_ROADS_7D_V2'),
        stage1BundleUnchanged=digest(original_path)==original_sha,
        uniqueObservationIds=len({r['id'] for r in fresh['observations']})==len(fresh['observations']))
    summary=dict(passed=all(checks.values()),inputSha256=digest(target),sourceSha256=original_sha,
        datasets=len(fresh['datasets']),observations=len(fresh['observations']),entities=len(fresh['entities']),
        byDataset=dict(collections.Counter(r['datasetId'] for r in fresh['observations'])),supersedes=mapping,
        roadRegions=[dict(id=e['id'],regionId=e['regionId'],regionIds=e['regionIds'],method=e['regionAssociation']['method']) for e in seven],checks=checks)
    write(output/'correction.json',summary)
    if not summary['passed']:raise ValueError('Stage 2 correction checks failed')
    print(json.dumps(summary,ensure_ascii=True));return fresh

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();build(a.output)
