"""Run latch-controlled HTTP/MySQL race tests in NEW isolated schemas; never target the demo DB.

Can start only the configured owned MySQL when stopped; no production Java/Vite is started.
Credentials stay in child environments and are excluded from logs and arguments.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--test', default='LogoutUploadRaceIntegrationTest')
    p.add_argument('--suite', choices=('race', 'product', 'security'), default='race')
    p.add_argument('--child', action='store_true')
    args = p.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    if args.child:
        env = dict(os.environ, RACE_PRIVATE_ROOT=str(ROOT / 'data/private' / ('logout-race-' + uuid.uuid4().hex)), RACE_EVIDENCE=str(out / 'cases'), RACE_PYTHON=sys.executable)
        Path(env['RACE_PRIVATE_ROOT'], 'multipart').mkdir(parents=True)
        command = ['cmd','/c',str(ROOT/'backend/mvnw.cmd'),'-f',str(ROOT/'backend/pom.xml'),'-B','-ntp','-o','-Dtest='+args.test,'test']
        with (out/'maven.txt').open('w',encoding='utf-8') as log:
            r = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        (out/'result.json').write_text(json.dumps({'exitCode':r.returncode,'newSchema':env['TEST_DB_SCHEMA'],'test':args.test,'privateRoot':env['RACE_PRIVATE_ROOT']},indent=2),encoding='utf-8')
        return r.returncode
    spec=importlib.util.spec_from_file_location('owned_runtime',ROOT/'dist/ui-workbench-install-03/launcher/portable.py')
    portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
    config=portable.read(portable.STATE/'instance.json');secret=portable.credentials();job=None;started=False
    # Coordinate with the controlled launcher; never race a demo startup or stop its database.
    ownership=portable.exclusive();ownership.__enter__()
    with socket.socket() as probe:
        probe.settimeout(.5); running=probe.connect_ex(('127.0.0.1',config['dbPort']))==0
    def verify_identity():
        with portable.sql(config,secret,'',root=True) as conn:
            with conn.cursor() as c:
                c.execute('SELECT @@server_uuid,@@datadir');identity,directory=c.fetchone()
                if identity!=config['serverUuid'] or Path(directory).resolve()!=(portable.mysql_home()/'data').resolve():raise RuntimeError('Owned MySQL identity mismatch')
    try:
        if running: verify_identity()
        else:
            job=portable.Job();portable.start_mysql(job,config,secret);started=True;verify_identity()
        env=dict(os.environ,PYTHONUTF8='1',S3_ADMIN_PASSWORD=secret['rootPassword'],S3_MYSQL_PORT=str(config['dbPort']),MYSQL_CLIENT=str(portable.runtime('mysql').parent/'mysql.exe'))
        for k in list(env):
            if k.startswith('COMMUTE_BOOTSTRAP_'):env.pop(k)
        if args.suite=='race':
            command=[sys.executable,str(ROOT/'scripts/s3_database.py'),'--output',str(out/'database.json'),'--',sys.executable,__file__,'--child','--output',str(out/'checks'),'--test',args.test]
        else:
            command=[sys.executable,str(ROOT/'scripts/run_product_acceptance.py'),'--output',str(out/'acceptance')]
            if args.suite=='security': command.append('--security')
        return subprocess.run(command,cwd=ROOT,env=env).returncode
    finally:
        if started: portable.shutdown_mysql(config,secret)
        if job: job.close()
        ownership.__exit__(None,None,None)
        (out/'lifecycle.json').write_text(json.dumps({'reusedOwnedMySql':running,'startedOwnedMySql':started,'ownedMySqlStopped':started,'productionJavaOrViteTouched':False},indent=2),encoding='utf-8')


if __name__=='__main__': raise SystemExit(main())
