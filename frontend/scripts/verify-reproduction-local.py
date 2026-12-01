"""Run the real browser flow using project-owned local demo credentials in memory.

No credentials, cookie values, or browser storage state are written to evidence.
The browser creates and later disables its own isolated reader account.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--skip-sync', action='store_true', help='Leave source synchronization for a separate run')
    parser.add_argument('--base', default='http://127.0.0.1:5173')
    args = parser.parse_args()
    running = json.loads((ROOT / 'data/private/dev-launcher/running.json').read_text(encoding='utf-8-sig'))
    package = Path(running['package'])
    spec = importlib.util.spec_from_file_location('browser_portable', package / 'launcher/portable.py')
    portable = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(portable)
    credentials = portable.credentials()['ADMIN']
    env = dict(os.environ)
    env.update(PRODUCT_BASE=args.base, COMMUTE_VERIFY_USER=credentials['username'],
               COMMUTE_VERIFY_PASSWORD=credentials['password'])
    if args.skip_sync: env['COMMUTE_BROWSER_SKIP_SYNC']='true'
    del credentials
    result = subprocess.run(['node', str(ROOT / 'frontend/scripts/verify-reproduction.mjs'), args.output],
                            cwd=ROOT, env=env)
    env.pop('COMMUTE_VERIFY_USER', None)
    env.pop('COMMUTE_VERIFY_PASSWORD', None)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
