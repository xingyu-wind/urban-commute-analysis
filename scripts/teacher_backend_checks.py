"""Run existing Java tests only in an independently provisioned random MySQL schema.

The existing project-owned MySQL is located via the Windows launcher state. Its
administrator secret is decrypted only in memory and passed only to s3_database.py.
No existing schema is cleared, reused or removed; tests cannot see development data.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]


def child(output):
    # s3_database has already supplied TEST_DB_*. Preserve no administrative key.
    if 'S3_ADMIN_PASSWORD' in os.environ or 'MYSQL_PWD' in os.environ:
        raise RuntimeError('Administrator environment reached test child')
    schema=os.environ.get('TEST_DB_SCHEMA','')
    if not schema.startswith('s3test_') or len(schema)!=39:
        raise RuntimeError('Missing isolated schema identity')
    command=[str(ROOT/'backend/mvnw.cmd'),'-f',str(ROOT/'backend/pom.xml'),'-B','-ntp','-o','test']
    # maven's existing sure-fire files are deliberately not treated as this run's
    # evidence: XML must have a timestamp newer than the invocation start.
    import time
    start=time.time()
    with (output/'maven.log').open('x',encoding='utf-8') as log:
        result=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,env=os.environ.copy())
    suites=[]
    for path in sorted((ROOT/'backend/target/surefire-reports').glob('TEST-*.xml')):
        if path.stat().st_mtime < start-2:
            continue
        root=ET.parse(path).getroot()
        suites.append(dict(name=root.attrib['name'],tests=int(root.attrib.get('tests',0)),
                           failures=int(root.attrib.get('failures',0)),errors=int(root.attrib.get('errors',0)),
                           skipped=int(root.attrib.get('skipped',0)),seconds=float(root.attrib.get('time',0)),
                           xmlSha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    summary=dict(command=command,exitCode=result.returncode,isolatedSchema=schema,
                 tests=sum(s['tests'] for s in suites),failures=sum(s['failures'] for s in suites),
                 errors=sum(s['errors'] for s in suites),skipped=sum(s['skipped'] for s in suites),suites=suites)
    summary['passed']=result.returncode==0 and bool(suites) and summary['failures']==summary['errors']==0
    (output/'surefire-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:summary[k] for k in ('exitCode','passed','tests','failures','errors','skipped')}),flush=True)
    return result.returncode if result.returncode else (0 if summary['passed'] else 1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--child',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    output=args.output.resolve()
    if args.child:
        return child(output)
    output.mkdir(parents=True,exist_ok=False)
    running=json.loads((ROOT/'data/private/dev-launcher/running.json').read_text(encoding='utf-8-sig'))
    package=Path(running['package'])
    spec=importlib.util.spec_from_file_location('backend_acceptance_portable',package/'launcher/portable.py')
    portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
    config=portable.read(portable.STATE/'instance.json')
    secrets=portable.credentials()
    env={k:v for k,v in os.environ.items() if not (k.startswith(('DB_','TEST_DB_','COMMUTE_BOOTSTRAP_','S3_')) or k=='MYSQL_PWD')}
    env.update(S3_ADMIN_PASSWORD=secrets['rootPassword'],S3_MYSQL_HOST='127.0.0.1',
               S3_MYSQL_PORT=str(config['dbPort']),MYSQL_CLIENT=str(portable.runtime('mysql').parent/'mysql.exe'),
               PYTHONIOENCODING='utf-8',RACE_PRIVATE_ROOT=str(ROOT/'data/private/teacher-backend-race'/uuid.uuid4().hex),
               RACE_PYTHON=str(ROOT/'ml/.venv/Scripts/python.exe'),RACE_EVIDENCE=str(output/'logout-upload-race'))
    command=[sys.executable,str(ROOT/'scripts/s3_database.py'),'--output',str(output/'isolated-database.json'),'--',
             sys.executable,str(Path(__file__).resolve()),'--child','--output',str(output)]
    result=subprocess.run(command,cwd=ROOT,env=env)
    (output/'command.json').write_text(json.dumps(dict(command=command,exitCode=result.returncode,
        codeSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        administrationSecretStored=False,existingSchemaDeleted=False),indent=2)+'\n',encoding='utf-8')
    return result.returncode


if __name__=='__main__':raise SystemExit(main())
