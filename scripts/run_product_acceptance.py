"""New scoped schemas via s3_database.py; no fault cases or uploads in the demo schema.

Only child environment carries bootstrap/DB credentials. Logs omit credentials and browser traces.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--child', action='store_true')
    parser.add_argument('--security', action='store_true')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    if not args.child:
        package = ROOT / 'dist/ui-workbench-install-03'
        spec = importlib.util.spec_from_file_location('owned_runtime', package / 'launcher/portable.py')
        portable = importlib.util.module_from_spec(spec); spec.loader.exec_module(portable)
        config = portable.read(package / 'state/instance.json'); secret = portable.credentials()
        env = dict(os.environ, PYTHONUTF8='1', S3_ADMIN_PASSWORD=secret['rootPassword'], S3_MYSQL_PORT=str(config['dbPort']),
                   MYSQL_CLIENT=str(portable.runtime('mysql').parent / 'mysql.exe'))
        child = [sys.executable, str(ROOT / 'scripts/s8_checks.py'), '--output', str(out / 'security')] if args.security else [sys.executable, __file__, '--child', '--output', str(out / 'checks')]
        command = [sys.executable, str(ROOT / 'scripts/s3_database.py'), '--output', str(out / 'database.json'), '--', *child]
        return subprocess.run(command, cwd=ROOT, env=env).returncode

    import pymysql
    match = re.fullmatch(r'jdbc:mysql://127\.0\.0\.1:(\d+)/(s3test_[0-9a-f]{32})\?connectionTimeZone=UTC', os.environ['DB_URL'])
    assert match and os.environ['DB_URL'] == os.environ['TEST_DB_URL']
    private = ROOT / 'data/private' / ('product-acceptance-' + secrets.token_hex(8))
    (private / 'multipart').mkdir(parents=True)
    sys.path.insert(0, str(ROOT / 'ml'))
    from examples.fixtures import make_long
    research_file, research_review = make_long(private / 'research', days=14)
    review_file = private / 'research-review.json'; review_file.write_text(json.dumps(research_review), encoding='utf-8')

    def free_port():
        with socket.socket() as s: s.bind(('127.0.0.1', 0)); return s.getsockname()[1]

    api_port, web_port = free_port(), free_port()
    env = dict(os.environ, COMMUTE_PYTHON=sys.executable, COMMUTE_BRIDGE=str(ROOT / 'scripts/s8_adapter_bridge.py'),
               COMMUTE_PRIVATE_ROOT=str(private / 'imports'), COMMUTE_UPLOAD_TMP=str(private / 'multipart'),
               COMMUTE_DEMO_REGISTRATION_ENABLED='true', DEV_BACKEND_URL=f'http://127.0.0.1:{api_port}',
               PRODUCT_BASE=f'http://127.0.0.1:{web_port}', ADVANCED_INPUT_PATH=str(research_file), ADVANCED_REVIEW_PATH=str(review_file))
    for role in ('ADMIN', 'READER'):
        env['COMMUTE_BOOTSTRAP_' + role + '_USER'] = 'rollout-' + role.lower()
        env['COMMUTE_BOOTSTRAP_' + role + '_PASSWORD'] = secrets.token_urlsafe(24)
        env['PRODUCT_' + role + '_USER'] = env['COMMUTE_BOOTSTRAP_' + role + '_USER']
        env['PRODUCT_' + role + '_PASSWORD'] = env['COMMUTE_BOOTSTRAP_' + role + '_PASSWORD']
    env['PRODUCT_REG_PASSWORD'] = secrets.token_urlsafe(24)
    owned = []; logs = []
    result = dict(newScopedSchema=True, demoDataModified=False, schema=match[2], apiPort=api_port, webPort=web_port, passed=False)

    def launch(name, command, cwd):
        log = (out / (name + '.log')).open('w', encoding='utf-8'); logs.append(log)
        p = subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        owned.append(p); return p

    def ready(url, p):
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if p.poll() is not None: raise RuntimeError('Owned service exited; inspect service log')
            try:
                with urllib.request.urlopen(url, timeout=2) as response:
                    if response.status == 200: return
            except OSError: pass
            time.sleep(.3)
        raise RuntimeError('Owned service readiness timeout')

    try:
        java = launch('java', ['java', '-jar', str(ROOT / 'backend/target/urban-commute-backend-0.1.0-SNAPSHOT.jar'), '--server.address=127.0.0.1', f'--server.port={api_port}'], ROOT)
        ready(f'http://127.0.0.1:{api_port}/health', java)
        vite = launch('vite', [shutil.which('node'), str(ROOT / 'frontend/node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', str(web_port), '--strictPort'], ROOT / 'frontend')
        ready(env['PRODUCT_BASE'], vite)
        browser = launch('browser', [shutil.which('node'), str(ROOT / 'frontend/scripts/verify-product-rollout.mjs'), str(out / 'browser')], ROOT)
        code = browser.wait(timeout=1800)
        if code: raise RuntimeError('Browser acceptance failed; inspect browser.log (credentials excluded)')
        # Reuse this exact isolated database/private root across a controlled stop/restart.
        def public(route):
            with urllib.request.urlopen(f'http://127.0.0.1:{api_port}/api/v1/' + route, timeout=10) as response:
                return json.load(response)
        routes = {
            'prediction': 'predictions?cityId=demo-alpha&datasetId=demo-alpha-v1',
            'summary': 'traffic/summary?cityId=demo-alpha&datasetId=demo-alpha-v1&from=2026-10-12T00:00:00Z&to=2026-10-19T00:00:00Z'
        }
        before = {key: public(route) for key, route in routes.items()}
        for service in (vite, java):
            service.terminate(); service.wait(timeout=30)
        java = launch('java-restarted', ['java', '-jar', str(ROOT / 'backend/target/urban-commute-backend-0.1.0-SNAPSHOT.jar'), '--server.address=127.0.0.1', f'--server.port={api_port}'], ROOT)
        ready(f'http://127.0.0.1:{api_port}/health', java)
        vite = launch('vite-restarted', [shutil.which('node'), str(ROOT / 'frontend/node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', str(web_port), '--strictPort'], ROOT / 'frontend')
        ready(env['PRODUCT_BASE'], vite)
        after = {key: public(route) for key, route in routes.items()}
        assert all(before[key]['data'] == after[key]['data'] for key in routes), 'Persisted public results changed after restart'
        (out / 'restart.json').write_text(json.dumps(dict(passed=True, before=before, after=after), indent=2), encoding='utf-8')
        restart_browser = launch('browser-restarted', [shutil.which('node'), str(ROOT / 'frontend/scripts/verify-demo-restart.mjs'), str(out / 'browser-restarted')], ROOT)
        assert restart_browser.wait(timeout=180) == 0, 'Restart browser checks failed'
        result['restartPersistenceVerified'] = True
        raws = list((private / 'imports').glob('*/input.*'))
        assert raws and all(re.fullmatch(r'[0-9a-f-]{36}', p.parent.name) and p.name in ('input.csv','input.json') for p in raws)
        assert not (private / 'escape.csv').exists() and not list((private / 'multipart').iterdir())
        result.update(fixedStorageNames=True, retainedUploadCount=len(raws), temporaryMultipartCount=0)
        with pymysql.connect(host='127.0.0.1', port=int(match[1]), user=env['DB_USER'], password=env['DB_PASSWORD'], database=match[2]) as connection:
            with connection.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute('SELECT city_id,dataset_id,COUNT(*) AS observations FROM traffic_observation GROUP BY city_id,dataset_id')
                result['cityCounts'] = cursor.fetchall()
        result['passed'] = True
        return 0
    finally:
        for p in reversed(owned):
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=30)
                except subprocess.TimeoutExpired: p.kill(); p.wait(timeout=10)
        for log in logs: log.close()
        result['ownedProcessesStopped'] = all(p.poll() is not None for p in owned)
        (out / 'summary.json').write_text(json.dumps(result, indent=2, default=str), encoding='utf-8')


if __name__ == '__main__': raise SystemExit(main())
