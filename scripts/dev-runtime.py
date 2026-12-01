"""Use the configured local demo's owned MySQL with current development sources.

Secrets stay in memory. The package's lock, identity checks and Windows Job Object
protect its database and contain only this launcher's child processes.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'data/private/dev-launcher'


def wait_http(url, job, stop_file, expected_status=None):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if stop_file.exists():
            raise InterruptedError('Stop requested')
        if any(child.poll() is not None for child in job.children):
            raise RuntimeError('A development service exited; inspect the log paths shown above.')
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    if expected_status and json.load(response).get('status') != expected_status:
                        raise RuntimeError('Unexpected backend health response')
                    return
        except (OSError, ValueError):
            time.sleep(.4)
    raise RuntimeError('Service readiness timed out; inspect the log paths shown above.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--api-port', type=int, default=8080)
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--profile', choices=('city-workflow-v1','teacher-stage2'), default='city-workflow-v1')
    parser.add_argument('--backend-jar', type=Path)
    parser.add_argument('--static-root', type=Path, help='Serve a built candidate instead of Vite')
    args = parser.parse_args()
    package = args.package.resolve()
    spec = importlib.util.spec_from_file_location('project_portable', package / 'launcher/portable.py')
    portable = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(portable)
    print('Verifying local runtime files (this can take a little while)...', flush=True)
    portable.verify()
    config = portable.read(portable.STATE / 'instance.json')
    if not config.get('initialized'):
        raise RuntimeError('Project demo setup is incomplete; existing data was retained.')
    config['schema'] = config['schemas']['model']
    # Decrypt through Windows current-user DPAPI; never print or write credentials.
    secret = portable.credentials()
    model_python = Path(os.environ.get('COMMUTE_PYTHON', ROOT / 'ml/.venv/Scripts/python.exe')).resolve()
    if not model_python.is_file():
        raise RuntimeError('Missing Python 3.11 model environment. Install ml/.venv with ml and data-pipeline requirement locks; see docs/guides/city-workflow.md.')
    probe = subprocess.run([str(model_python), '-c', "import sys;sys.path.insert(0,'ml');from forecast import runtime_config;runtime_config()"], cwd=ROOT, capture_output=True)
    if probe.returncode:
        raise RuntimeError('Model Python does not match the pinned scientific dependency locks; existing data retained.')
    portable.private_directory(STATE)
    stop_file = STATE / 'stop.request'
    running_file = STATE / 'running.json'
    with portable.exclusive():
        # Check before starting any process; never connect to an unknown port owner.
        held = []
        try:
            for port in (config['dbPort'], args.api_port, 5173):
                probe = socket.socket()
                held.append(probe)
                probe.bind(('127.0.0.1', port))
        finally:
            for probe in held:
                probe.close()
        stop_file.unlink(missing_ok=True)
        job = portable.Job()
        mysql_started = False
        try:
            portable.write(running_file, dict(pid=os.getpid(), ready=False, package=str(package),databaseProfile=args.profile))
            print('Service logs: ' + str(portable.STATE / 'dev-backend.log') + ' and dev-frontend.log', flush=True)
            print('Starting project MySQL...', flush=True)
            portable.start_mysql(job, config, secret)
            mysql_started = True
            # Forward-only migrations run only against this NEW dedicated schema.
            # Keep old model/warehouse schemas, accounts and data untouched.
            private_db = STATE / ('teacher-stage2-db.dpapi' if args.profile=='teacher-stage2' else 'city-db.dpapi')
            if private_db.exists():
                city_db = json.loads(portable.protect(private_db.read_bytes(), True))
            else:
                import secrets
                import uuid
                city_db = dict(schema='s3test_'+uuid.uuid4().hex, user='s3t_'+secrets.token_hex(10), password=secrets.token_hex(24))
                with portable.sql(config, secret, '', root=True) as connection:
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT @@server_uuid')
                        city_db['uuid'] = cursor.fetchone()[0]
                        cursor.execute('CREATE DATABASE `'+city_db['schema']+'` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci')
                        cursor.execute("CREATE USER %s@'%%' IDENTIFIED BY %s",(city_db['user'],city_db['password']))
                        grant = city_db['schema'].replace('_',r'\_')
                        cursor.execute('GRANT SELECT,INSERT,UPDATE,DELETE,CREATE,ALTER,INDEX,REFERENCES ON `'+grant+"`.* TO %s@'%%'",(city_db['user'],))
                private_db.write_bytes(portable.protect(json.dumps(city_db).encode()))
            print('City workflow database: '+city_db['schema']+' (dedicated; existing demo schemas retained)',flush=True)
            print('Current source: '+str(ROOT)+' | '+args.profile+' | current Java + frontend',flush=True)
            env = portable.clean_env()
            env['COMMUTE_DEMO_REGISTRATION_ENABLED'] = os.environ.get('COMMUTE_DEMO_REGISTRATION_ENABLED', 'true')
            # Explicit operator-controlled model path; used for recovery drills as well as deployment.
            if os.environ.get('COMMUTE_REPRODUCTION_MODEL'):
                env['COMMUTE_REPRODUCTION_MODEL'] = os.environ['COMMUTE_REPRODUCTION_MODEL']
            if args.profile=='teacher-stage2':
                env['COMMUTE_REPRODUCTION_ROOT']=str(ROOT/'data/private/teacher-stage2/tasks')
                env['COMMUTE_REPRODUCTION_STAGE']='2'
            env.update(DB_URL=f'jdbc:mysql://127.0.0.1:{config["dbPort"]}/{city_db["schema"]}?connectionTimeZone=UTC',
                       DB_USER=city_db['user'], DB_PASSWORD=city_db['password'],
                       COMMUTE_PYTHON=str(model_python),
                       COMMUTE_BRIDGE=str(ROOT / 'scripts/s8_adapter_bridge.py'),
                       COMMUTE_PRIVATE_ROOT=str(STATE / ('uploads-stage2' if args.profile=='teacher-stage2' else 'uploads')),
                       COMMUTE_UPLOAD_TMP=str(STATE / 'multipart'))
            env.update(TEST_DB_URL=env['DB_URL'], TEST_DB_USER=city_db['user'], TEST_DB_PASSWORD=city_db['password'],
                       TEST_DB_SCHEMA=city_db['schema'], TEST_DB_SERVER_UUID=city_db['uuid'])
            for role in ('ADMIN','READER'):
                env['COMMUTE_BOOTSTRAP_'+role+'_USER']=secret[role]['username']
                env['COMMUTE_BOOTSTRAP_'+role+'_PASSWORD']=secret[role]['password']
            (STATE / 'multipart').mkdir(exist_ok=True)
            java = shutil.which('java')
            node = shutil.which('node')
            if not java or (not args.static_root and not node):
                raise RuntimeError('Java and Node must be available on PATH.')
            native_tmp = portable.mysql_home() / 'j'
            native_tmp.mkdir(exist_ok=True)
            backend_jar=(args.backend_jar or ROOT/'backend/target/urban-commute-backend-0.1.0-SNAPSHOT.jar').resolve()
            job.launch([java, '-Djdk.net.unixdomain.tmpdir=' + str(native_tmp),
                        '-jar', backend_jar,
                        '--server.address=127.0.0.1', f'--server.port={args.api_port}'],
                       'dev-backend', env=env, cwd=ROOT)
            wait_http(f'http://127.0.0.1:{args.api_port}/health', job, stop_file, 'UP')
            web_env = portable.clean_env()
            web_env['DEV_BACKEND_URL'] = f'http://127.0.0.1:{args.api_port}'
            if args.static_root:
                job.launch([str(package/'runtime/python/python.exe'),ROOT/'scripts/teacher_demo_server.py',
                            '--root',args.static_root.resolve(),'--backend',f'http://127.0.0.1:{args.api_port}'],
                           'dev-frontend',env=web_env,cwd=ROOT)
            else:
                job.launch([node, ROOT / 'frontend/node_modules/vite/bin/vite.js', '--host', '127.0.0.1',
                            '--port', '5173', '--strictPort'], 'dev-frontend', env=web_env, cwd=ROOT / 'frontend')
            wait_http('http://127.0.0.1:5173', job, stop_file)
            portable.write(running_file, dict(pid=os.getpid(), ready=True, url='http://127.0.0.1:5173', package=str(package),
                sourcePath=str(ROOT),workflowVersion=args.profile,databaseProfile=args.profile,backendPath=str(backend_jar),
                frontendPath=str(args.static_root.resolve()) if args.static_root else None,backendSha256=portable.sha(backend_jar)))
            print('READY: http://127.0.0.1:5173 | Use stop-dev.bat or Ctrl+C here to stop all services.', flush=True)
            if not args.no_open: webbrowser.open('http://127.0.0.1:5173')
            while not stop_file.exists():
                if any(child.poll() is not None for child in job.children):
                    raise RuntimeError('A service exited; inspect development logs.')
                time.sleep(.3)
        finally:
            try:
                # Stop Java and Vite before shutting down their owned database.
                for child in reversed(job.children[1:]):
                    if child.poll() is None:
                        child.terminate()
                        child.wait(timeout=15)
                if mysql_started:
                    portable.shutdown_mysql(config, secret)
            finally:
                job.close()
                running_file.unlink(missing_ok=True)
                stop_file.unlink(missing_ok=True)
                print('Development services stopped. Database data retained.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, InterruptedError):
        pass
    except Exception as error:
        print(f'Startup failed ({type(error).__name__}): {error}', flush=True)
        raise SystemExit(1)
