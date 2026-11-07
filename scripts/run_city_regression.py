"""Provision fresh isolated databases on the owned local MySQL; never test in demo DB."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--child',action='store_true')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    steps=[]
    def run(name,command,env=None):
        with (out/(name+'.log')).open('w',encoding='utf-8') as log:
            result=subprocess.run(list(map(str,command)),cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        steps.append(dict(name=name,command=list(map(str,command)),exitCode=result.returncode))
        (out/'commands.json').write_text(json.dumps(steps,indent=2)+'\n',encoding='utf-8')
        print(name+': exit '+str(result.returncode),flush=True)
        if result.returncode: raise RuntimeError(name+' failed; inspect '+str(out/(name+'.log')))
    if args.child:
        run('backend-verify',['cmd','/c','backend\\mvnw.cmd','-f','backend/pom.xml','-B','-ntp','-o','verify'])
        run('python',[sys.executable,'-m','pytest','ml/tests','data-pipeline/tests','scripts/tests/test_city_workflow.py','-q','--junitxml='+str(out/'pytest.xml')])
        return
    package=ROOT/'dist/ui-workbench-install-03'
    spec=importlib.util.spec_from_file_location('owned_runtime',package/'launcher/portable.py')
    portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
    secret=portable.credentials();config=portable.read(package/'state/instance.json')
    env=dict(os.environ,S3_ADMIN_PASSWORD=secret['rootPassword'],S3_MYSQL_PORT=str(config['dbPort']),MYSQL_CLIENT=str(portable.runtime('mysql').parent/'mysql.exe'))
    prefix=[sys.executable,ROOT/'scripts/s3_database.py']
    run('isolated-core',prefix+['--output',out/'core-database.json','--',sys.executable,__file__,'--child','--output',out/'core'],env)
    run('isolated-security',prefix+['--output',out/'security-database.json','--',sys.executable,ROOT/'scripts/s8_checks.py','--output',out/'security'],env)


if __name__=='__main__': main()
