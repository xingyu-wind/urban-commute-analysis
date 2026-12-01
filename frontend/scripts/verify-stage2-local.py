"""Run stage-two browser acceptance with local operator credentials kept in memory."""
import argparse,importlib.util,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True);p.add_argument('--base',default='http://127.0.0.1:5173')
    p.add_argument('--read-only',action='store_true')
    args=p.parse_args();env=dict(os.environ);env['SERVICE_BASE']=args.base
    if not args.read_only and not (env.get('COMMUTE_VERIFY_USER') and env.get('COMMUTE_VERIFY_PASSWORD')):
        running=json.loads((ROOT/'data/private/dev-launcher/running.json').read_text(encoding='utf-8-sig'))
        package=Path(running['package']);spec=importlib.util.spec_from_file_location('stage2_browser_portable',package/'launcher/portable.py')
        portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
        credentials=portable.credentials()['ADMIN']
        env.update(COMMUTE_VERIFY_USER=credentials['username'],COMMUTE_VERIFY_PASSWORD=credentials['password'])
        del credentials
    if args.read_only:
        env.pop('COMMUTE_VERIFY_USER',None);env.pop('COMMUTE_VERIFY_PASSWORD',None)
    try:
        result=subprocess.run(['node',str(ROOT/'frontend/scripts/verify-stage2-reproduction.mjs'),args.output],cwd=ROOT,env=env)
        return result.returncode
    finally:
        env.pop('COMMUTE_VERIFY_USER',None);env.pop('COMMUTE_VERIFY_PASSWORD',None)
if __name__=='__main__':raise SystemExit(main())
