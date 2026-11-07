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
            portable.write(running_file, dict(pid=os.getpid(), ready=False, package=str(package)))
            print('Service logs: ' + str(portable.STATE / 'dev-backend.log') + ' and dev-frontend.log', flush=True)
            print('Starting project MySQL...', flush=True)
            portable.start_mysql(job, config, secret)
            mysql_started = True
            env = portable.clean_env()
            env.update(DB_URL=f'jdbc:mysql://127.0.0.1:{config["dbPort"]}/{config["schema"]}?connectionTimeZone=UTC',
                       DB_USER=config['dbUser'], DB_PASSWORD=secret['dbPassword'],
                       COMMUTE_PYTHON=str(portable.runtime('python')),
                       COMMUTE_BRIDGE=str(ROOT / 'scripts/s8_adapter_bridge.py'),
                       COMMUTE_PRIVATE_ROOT=str(STATE / 'uploads'),
                       COMMUTE_UPLOAD_TMP=str(STATE / 'multipart'))
            (STATE / 'multipart').mkdir(exist_ok=True)
            java = shutil.which('java')
            node = shutil.which('node')
            if not java or not node:
                raise RuntimeError('Java and Node must be available on PATH.')
            native_tmp = portable.mysql_home() / 'j'
            native_tmp.mkdir(exist_ok=True)
            job.launch([java, '-Djdk.net.unixdomain.tmpdir=' + str(native_tmp),
                        '-jar', ROOT / 'backend/target/urban-commute-backend-0.1.0-SNAPSHOT.jar',
                        '--server.address=127.0.0.1', f'--server.port={args.api_port}'],
                       'dev-backend', env=env, cwd=ROOT)
            wait_http(f'http://127.0.0.1:{args.api_port}/health', job, stop_file, 'UP')
            web_env = portable.clean_env()
            web_env['DEV_BACKEND_URL'] = f'http://127.0.0.1:{args.api_port}'
            job.launch([node, ROOT / 'frontend/node_modules/vite/bin/vite.js', '--host', '127.0.0.1',
                        '--port', '5173', '--strictPort'], 'dev-frontend', env=web_env, cwd=ROOT / 'frontend')
            wait_http('http://127.0.0.1:5173', job, stop_file)
            portable.write(running_file, dict(pid=os.getpid(), ready=True, url='http://127.0.0.1:5173', package=str(package)))
            print('READY: http://127.0.0.1:5173 | Use stop-dev.bat or Ctrl+C here to stop all services.', flush=True)
            webbrowser.open('http://127.0.0.1:5173')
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
