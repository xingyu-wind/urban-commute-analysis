"""Real DataX MySQL reader export with exact JDBC/Python row reconciliation.

The temporary private job holds the application account only during execution;
it is erased in finally. Saved job/log evidence is redacted before persistence.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from teacher_import import local_environment,connection

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--datax-home',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--local-dev',action='store_true')
    p.add_argument('--input-sha',default='492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832')
    p.add_argument('--expected-rows',type=int,help='Require the complete expected immutable source row count before starting DataX')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);target=a.output/'synced';target.mkdir()
    env=local_environment() if a.local_dev else os.environ
    query="SELECT o.id,o.dataset_id,o.target_type,o.target_id,DATE_FORMAT(o.local_date,'%Y-%m-%d'),COALESCE(o.observed_at,'NULL'),o.sample_count FROM reproduction_observation o JOIN reproduction_dataset d ON d.id=o.dataset_id WHERE d.input_sha256='"+a.input_sha+"'"
    if len(a.input_sha)!=64 or any(c not in '0123456789abcdef' for c in a.input_sha):raise ValueError('Invalid input SHA')
    with connection(env) as db:
        with db.cursor() as c:c.execute(query);rows=c.fetchall()
    expected=['\t'.join(str(v) for v in row) for row in rows]
    if not expected or (a.expected_rows is not None and len(expected)!=a.expected_rows):raise ValueError('Immutable source row count does not match the expected nonempty batch')
    jdbc=env['DB_URL']+('&' if '?' in env['DB_URL'] else '?')+'useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=UTC&characterEncoding=utf8'
    job=dict(job=dict(setting=dict(speed=dict(channel=1),errorLimit=dict(record=0,percentage=0)),content=[dict(
        reader=dict(name='mysqlreader',parameter=dict(username=env['DB_USER'],password=env['DB_PASSWORD'],connection=[dict(jdbcUrl=[jdbc],querySql=[query])])),
        writer=dict(name='txtfilewriter',parameter=dict(path=target.resolve().as_posix(),fileName='mysql-observations',writeMode='truncate',encoding='UTF-8',fieldDelimiter='\t',fileFormat='text')))]))
    private=a.output/'transient-private-job.json';private.write_text(json.dumps(job),encoding='utf-8')
    home=a.datax_home.resolve();command=['java','-Xms256m','-Xmx512m','-Dfile.encoding=UTF-8','-Ddatax.home='+str(home),'-Dlogback.configurationFile='+str(home/'conf/logback.xml'),'-classpath',str(home/'lib/*'),'com.alibaba.datax.core.Engine','-mode','standalone','-jobid','-1','-job',str(private.resolve())]
    try:
        run=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        log=run.stdout.decode('utf-8',errors='replace').replace(env['DB_PASSWORD'],'REDACTED')
        (a.output/'datax.log').write_text(log,encoding='utf-8')
    finally:private.unlink(missing_ok=True)
    job['job']['content'][0]['reader']['parameter']['password']='${DB_PASSWORD}'
    job['job']['content'][0]['reader']['parameter']['username']='${DB_USER}'
    job['job']['content'][0]['reader']['parameter']['connection'][0]['jdbcUrl']=['${DB_URL}']
    (a.output/'job.redacted.json').write_text(json.dumps(job,indent=2),encoding='utf-8')
    actual=[]
    for path in target.glob('*'):
        if path.is_file():actual.extend(path.read_text(encoding='utf-8').splitlines())
    result=dict(passed=run.returncode==0 and sorted(actual)==sorted(expected),engine='Alibaba DataX 202309',inputSha256=a.input_sha,
        inputRows=len(expected),outputRows=len(actual),exitCode=run.returncode,allRowsEqual=sorted(actual)==sorted(expected),
        expectedSortedSha256=hashlib.sha256('\n'.join(sorted(expected)).encode()).hexdigest(),actualSortedSha256=hashlib.sha256('\n'.join(sorted(actual)).encode()).hexdigest(),
        scope='Actual DataX MySQL JDBC reader to immutable TSV archive, independently compared with Python JDBC-equivalent SQL result; no credentials retained')
    (a.output/'reconciliation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
