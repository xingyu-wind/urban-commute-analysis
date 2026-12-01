"""Interrupt an actual newly submitted fit, restart, and retry without fabricating tasks."""
import argparse,datetime,json,time
from pathlib import Path
from teacher_stage2 import ROOT,BEIJING,CHICAGO,start,stop,client,forecast,wait_task

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--candidate',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);package=ROOT/'dist/ui-workbench-install-03'
    proof=dict(passed=False,capturedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),attempts=[])
    def save():(out/'summary.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    save()
    try:
        c=client(package);saved={id:forecast(c,id)['release']['modelVersion'] for id in (BEIJING,CHICAGO,'UCI_VOLUME')}
        catalog=c.call('GET','/api/v1/reproduction/catalog')['datasets'];candidates=[d['id'] for d in catalog if d.get('taskFamily')=='HISTORY' and not forecast(c,d['id'])['release']]
        interrupted=None
        for i,id in enumerate(candidates[:3]):
            task=c.call('POST','/api/v1/operations/reproduction/forecast',dict(datasetId=id))
            admitted=c.call('GET','/api/v1/operations/reproduction/tasks/'+task['id'])
            # Actual owned service shutdown; no SQL task rows are inserted or rewritten by this verifier.
            stop();start(package,out/('restart-'+str(i)),candidate=a.candidate)
            c=client(package);after=c.call('GET','/api/v1/operations/reproduction/tasks/'+task['id'])
            proof['attempts'].append(dict(taskId=task['id'],datasetId=id,beforeShutdown=admitted['status'],afterRestart=after['status'],errorCode=after.get('error_code')));save()
            if after['status']=='FAILED':interrupted=after;break
        assert interrupted is not None,'Fitting completed before each shutdown; no interruption was actually observed'
        assert interrupted['error_code']=='SERVER_RESTARTED'
        retry=c.call('POST','/api/v1/operations/reproduction/tasks/'+interrupted['id']+'/retry',{})
        success,states=wait_task(c,retry['id']);assert success['status']=='SUCCEEDED' and success['attempts']==2
        for id,version in saved.items():assert forecast(c,id)['release']['modelVersion']==version
        assert c.call('GET','/api/v1/reproduction/warehouse?datasetId='+BEIJING)['release']['id']=='teacher-stage2-reference-chicago-20261116'
        proof.update(passed=True,exitCode=0,retry=dict(taskId=success['id'],states=states,attempts=success['attempts'],modelVersion=success['result']['modelVersion'],forecastPoints=len(success['result']['predictions'])),existingModelVersionsRetained=saved)
        save();print(json.dumps(proof))
    except Exception as e:proof.update(exitCode=1,failureType=type(e).__name__);save();raise
if __name__=='__main__':main()
