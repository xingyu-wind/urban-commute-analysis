"""Adversarial checks against the actual successful Hive export, without publishing."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from teacher_warehouse import reconcile,sha

def checks(bundle,evidence,output):
    bundle=Path(bundle);evidence=Path(evidence);results=[]
    original=reconcile(bundle,evidence)
    # Real export corruption must be rejected independently, not just total counts.
    for name,mutator in (
        ('missing-daily-row',lambda lines:lines[:-1]),
        ('changed-daily-sample-count',lambda lines:[lines[0].split('\t')[0]+'\t'+'\t'.join(lines[0].split('\t')[1:3])+'\t999999\t'+'\t'.join(lines[0].split('\t')[4:])]+lines[1:]),
        ('duplicate-aggregate-key',lambda lines:lines+[lines[0]])):
        with tempfile.TemporaryDirectory(prefix='teacher-hive-check-',dir=bundle.parent) as tmp:
            target=Path(tmp)/'exports';target.mkdir()
            for filename in ('daily.tsv','weekday.tsv','hour.tsv','road_length.tsv'):
                shutil.copyfile(evidence/filename,target/filename)
            path=target/'daily.tsv';lines=path.read_text(encoding='utf-8').splitlines();path.write_text('\n'.join(mutator(lines))+'\n',encoding='utf-8')
            try:reconcile(bundle,target)
            except ValueError as e:results.append(dict(case=name,rejected=True,reason=str(e)))
            else:raise AssertionError('Corrupt Hive output accepted: '+name)
    result=dict(passed=True,actualInputRows=original['inputRows'],checkedValues=sum(x['checkedValues'] for x in original['topics'].values()),
        positive='all original actual Hive aggregate fields matched original source rows',negativeCases=results)
    Path(output).write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result));return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bundle',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();checks(a.bundle,a.evidence,a.output)
