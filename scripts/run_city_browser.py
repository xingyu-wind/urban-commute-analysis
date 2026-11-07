"""Pass local DPAPI credentials only in child environment, never in evidence/argv."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
package=ROOT/'dist/ui-workbench-install-03'
spec=importlib.util.spec_from_file_location('owned_runtime',package/'launcher/portable.py')
portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
secret=portable.credentials()
env=os.environ.copy()
for role in ('ADMIN','READER'):
    env['CITY_'+role+'_USER']=secret[role]['username']
    env['CITY_'+role+'_PASSWORD']=secret[role]['password']
code=subprocess.run([shutil.which('node'),str(ROOT/'frontend/scripts/verify-city-workflow.mjs'),*sys.argv[1:]],env=env,cwd=ROOT).returncode
if code==0 and len(sys.argv)>2 and sys.argv[2]=='failures':
    print('Stopping the owned development instance during the pending real task for restart verification.',flush=True)
    code=subprocess.run(['cmd','/c',str(ROOT/'stop-dev.bat')],cwd=ROOT).returncode
raise SystemExit(code)
