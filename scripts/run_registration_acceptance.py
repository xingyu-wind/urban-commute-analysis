"""Provision a fresh scoped test database using the owned, running local demo MySQL."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=False)
package=ROOT/'dist/ui-workbench-install-03'
spec=importlib.util.spec_from_file_location('owned_runtime',package/'launcher/portable.py')
portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
secret=portable.credentials();config=portable.read(package/'state/instance.json')
env=dict(os.environ,PYTHONUTF8='1',S3_ADMIN_PASSWORD=secret['rootPassword'],S3_MYSQL_PORT=str(config['dbPort']),MYSQL_CLIENT=str(portable.runtime('mysql').parent/'mysql.exe'))
child=[sys.executable,str(ROOT/'scripts/verify_registration.py'),str(out/'checks')]
if len(sys.argv)>2:
    if sys.argv[2]!='security': raise ValueError('Only optional security suite is supported')
    child=[sys.executable,str(ROOT/'scripts/s8_checks.py'),'--output',str(out/'checks')]
raise SystemExit(subprocess.run([sys.executable,str(ROOT/'scripts/s3_database.py'),'--output',str(out/'database.json'),'--',*child],cwd=ROOT,env=env).returncode)
