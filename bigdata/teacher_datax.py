"""Execute official DataX on the exact source bundle and reconcile every output row."""
import argparse, hashlib, json, pathlib, subprocess, sys

FIELDS=['id','datasetId','cityId','targetType','targetId','localDate','observedAt','speedKmh','congestionIndex','volume','lengthKm','sampleCount']

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',type=pathlib.Path,required=True); p.add_argument('--datax-home',type=pathlib.Path,required=True)
    p.add_argument('--output',type=pathlib.Path,required=True); args=p.parse_args()
    if args.output.exists(): raise ValueError('Use a new evidence output directory')
    args.output.mkdir(parents=True); export=args.output/'source.tsv'; target=args.output/'synced'; target.mkdir()
    data=json.loads(args.input.read_text(encoding='utf-8'))
    records=['\t'.join(str(r.get(f)) if r.get(f) is not None else 'NULL' for f in FIELDS) for r in data['observations']]
    export.write_text('\n'.join(records)+'\n',encoding='utf-8')
    job=dict(job=dict(setting=dict(speed=dict(channel=1),errorLimit=dict(record=0,percentage=0)),content=[dict(
        reader=dict(name='txtfilereader',parameter=dict(path=[export.resolve().as_posix()],encoding='UTF-8',fieldDelimiter='\t',
                  column=[dict(index=i,type='string') for i in range(len(FIELDS))])),
        writer=dict(name='txtfilewriter',parameter=dict(path=target.resolve().as_posix(),fileName='observations',writeMode='truncate',
                  encoding='UTF-8',fieldDelimiter='\t',fileFormat='text')))]))
    jobpath=args.output/'job.json'; jobpath.write_text(json.dumps(job,indent=2),encoding='utf-8')
    home=args.datax_home.resolve()
    command=['java','-Xms256m','-Xmx512m','-Dfile.encoding=UTF-8','-Ddatax.home='+str(home),
             '-Dlogback.configurationFile='+str(home/'conf/logback.xml'),'-classpath',str(home/'lib/*'),
             'com.alibaba.datax.core.Engine','-mode','standalone','-jobid','-1','-job',str(jobpath.resolve())]
    process=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    (args.output/'datax.log').write_bytes(process.stdout)
    rows=[]
    for f in target.glob('*'):
        if f.is_file(): rows+=f.read_text(encoding='utf-8').splitlines()
    matched=sorted(rows)==sorted(records)
    result=dict(engine='Alibaba DataX 202309 official distribution',exitCode=process.returncode,inputSha256=sha(args.input),
                sourceTsvSha256=sha(export),inputRows=len(records),outputRows=len(rows),allRowsEqual=matched,fields=FIELDS,
                runtimeCommand=command,scope='normalized TSV → DataX reader/channel/writer → TSV archive; not Hive or MySQL execution')
    (args.output/'reconciliation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result)); sys.exit(0 if matched and process.returncode==0 else 1)

if __name__=='__main__': main()
