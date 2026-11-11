"""Real HTTP and browser registration acceptance; run under s3_database.py only.

Credentials stay in process memory/environment. No browser trace or request logging.
"""
import concurrent.futures
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import pymysql

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=False)
assert os.environ['DB_URL'] == os.environ['TEST_DB_URL']
assert os.environ['TEST_DB_SCHEMA'].startswith('s3test_')
results = []
def check(name, condition):
    if not condition: raise AssertionError(name)
    results.append(name)
    (OUT/'http-results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print('PASS '+name, flush=True)
def db(sql, params=()):
    port=int(os.environ['DB_URL'].split(':')[3].split('/')[0])
    with pymysql.connect(host='127.0.0.1',port=port,user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'],database=os.environ['TEST_DB_SCHEMA'],autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql,params or None); return cur.fetchall()
def client(): return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def request(who, method, path, body=None, csrf=True, token=None, jsonraw=False):
    headers={}
    if method=='POST' and csrf:
        _, t=request(who,'GET','/auth/csrf')
        headers[t['headerName']]=token or t['token']
    if isinstance(body,dict): body=json.dumps(body).encode(); headers['Content-Type']='application/json'
    elif body is not None: headers['Content-Type']='application/json' if jsonraw else 'application/x-www-form-urlencoded'
    req=urllib.request.Request(base+'/api/v1'+path,data=body,method=method,headers=headers)
    try: response=who.open(req,timeout=30)
    except urllib.error.HTTPError as e: response=e
    return response.status,json.load(response)
def registration(name='registration-boundary', password=None, **extra):
    password=password or secrets.token_urlsafe(24)
    return dict(username=name,password=password,confirmPassword=password,**extra)
def login(who, name, password):
    return request(who,'POST','/auth/login',urllib.parse.urlencode(dict(username=name,password=password)).encode())[0]
def free_port():
    with socket.socket() as s: s.bind(('127.0.0.1',0)); return s.getsockname()[1]
port=free_port(); base=f'http://127.0.0.1:{port}'
env=dict(os.environ,COMMUTE_DEMO_REGISTRATION_ENABLED='true',COMMUTE_PYTHON=sys.executable,
    COMMUTE_BRIDGE=str(ROOT/'scripts/s8_adapter_bridge.py'),COMMUTE_PRIVATE_ROOT=str(OUT/'private/imports'),
    COMMUTE_UPLOAD_TMP=str(OUT/'private/multipart'))
Path(env['COMMUTE_UPLOAD_TMP']).mkdir(parents=True)
passwords={r:secrets.token_urlsafe(24) for r in ('ADMIN','READER')}
java=None; vite=None
logs=[]
def start_java(enabled=True):
    global java
    launch_env=dict(env,COMMUTE_DEMO_REGISTRATION_ENABLED=str(enabled).lower())
    log=(OUT/f'java-{len(logs)}.log').open('w',encoding='utf-8'); logs.append(log)
    java=subprocess.Popen(['java','-jar',str(ROOT/'backend/target/urban-commute-backend-0.1.0-SNAPSHOT.jar'),f'--server.port={port}','--server.address=127.0.0.1'],cwd=ROOT,env=launch_env,stdout=log,stderr=subprocess.STDOUT)
    for _ in range(180):
        if java.poll() is not None: raise RuntimeError('isolated backend exited; inspect log')
        try:
            with urllib.request.urlopen(base+'/health',timeout=1) as r:
                if json.load(r)['status']=='UP': return
        except OSError: pass
        time.sleep(.3)
    raise RuntimeError('backend readiness timeout')
def stop_java():
    java.terminate(); java.wait(timeout=30)
try:
    with (OUT/'backend-verify.log').open('w',encoding='utf-8') as log:
        r=subprocess.run(['cmd','/c','backend\\mvnw.cmd','-f','backend/pom.xml','-B','-ntp','-o','test'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
    check('backend Maven test',r.returncode==0)
    for role,pw_old in passwords.items():
        env['COMMUTE_BOOTSTRAP_'+role+'_USER']='registration-old-'+role.lower()
        env['COMMUTE_BOOTSTRAP_'+role+'_PASSWORD']=pw_old
    start_java()
    pw=secrets.token_urlsafe(24); body=registration(password=pw)
    check('registration enabled',request(client(),'GET','/auth/registration')[1]['enabled'])
    check('missing CSRF denied',request(client(),'POST','/auth/register',body,csrf=False)[0]==401)
    check('invalid CSRF denied',request(client(),'POST','/auth/register',body,token='invalid')[0]==401)
    check('register success',request(client(),'POST','/auth/register',body)[0]==201)
    row=db('SELECT password_hash,role,enabled FROM app_user WHERE username=%s',(body['username'],))[0]
    check('only BCrypt hash and fixed ADMIN persisted',row[0]!=pw and row[0].startswith('$2a$12$') and row[1:] == ('ADMIN',1))
    who=client(); check('new chosen password actual login',login(who,body['username'],pw)==200)
    check('wrong password denied',login(client(),body['username'],secrets.token_urlsafe(24))==401)
    check('duplicate rejected',request(client(),'POST','/auth/register',body)[0]==409)
    check('case sensitive username retained',request(client(),'POST','/auth/register',registration(name=body['username'].upper()))[0]==201)
    check('case variant cannot use original password',login(client(),body['username'].upper(),pw)==401)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        statuses=list(pool.map(lambda _:request(client(),'POST','/auth/register',registration(name='registration-race'))[0],range(2)))
    check('concurrent unique constraint winner',sorted(statuses)==[201,409] and db("SELECT COUNT(*) FROM app_user WHERE username='registration-race'")[0][0]==1)
    for name in ('','ab','a'*65,'bad.name','空用户名',' space'):
        check('invalid username '+str(len(name))+repr(name[:3]),request(client(),'POST','/auth/register',registration(name=name))[0]==400)
    for index,password in enumerate(('', 'a'*15,'a'*73,'中'*25,'😀'*19)):
        invalid=registration(name='registration-invalid-'+str(index));invalid.update(password=password,confirmPassword=password)
        check('password boundary rejected '+str(index),request(client(),'POST','/auth/register',invalid)[0]==400)
    for index,password in enumerate((secrets.token_hex(8),secrets.token_hex(36),''.join(secrets.choice('中文测试随机') for _ in range(24)),''.join(secrets.choice('😀😁😂😃') for _ in range(18)))):
        name='registration-valid-'+str(index)
        check('password boundary accepted '+str(index),request(client(),'POST','/auth/register',registration(name=name,password=password))[0]==201)
        check('password boundary login '+str(index),login(client(),name,password)==200)
    for name in ('r'+secrets.token_hex(1),secrets.token_hex(32)):
        check('username accepted boundary '+str(len(name)),request(client(),'POST','/auth/register',registration(name=name))[0]==201)
    for fields in ({'role':'READER'},{'enabled':False},{'unknown':'x'}):
        check('extra field rejected '+next(iter(fields)),request(client(),'POST','/auth/register',registration(**fields))[0]==400)
    check('mismatch rejected',request(client(),'POST','/auth/register',{**registration(), 'confirmPassword':'different'})[0]==400)
    check('empty JSON rejected',request(client(),'POST','/auth/register',{})[0]==400)
    for malformed in ([], {'username':4,'password':'x','confirmPassword':'x'}, {'username':'valid','password':4,'confirmPassword':4}, {'username':'valid','password':'x'}, None):
        check('invalid JSON shape '+str(type(malformed).__name__),request(client(),'POST','/auth/register',json.dumps(malformed).encode(),jsonraw=True)[0]==400)
    for malformed in (b'{"username":"safe","username":"other","password":"x","confirmPassword":"x"}', b'{} {}', b'{'):
        check('ambiguous or malformed JSON rejected',request(client(),'POST','/auth/register',malformed,jsonraw=True)[0]==400)
    check('oversized body rejected',request(client(),'POST','/auth/register',{'password':'a'*3000})[0]==413)
    repeated=client();request(repeated,'POST','/auth/register',{})
    check('repeat submission rate limited',request(repeated,'POST','/auth/register',{})[0]==429)
    check('register success audit count matches accounts',db("SELECT COUNT(*) FROM security_audit WHERE action='REGISTER' AND outcome='SUCCESS'")[0][0]==db("SELECT COUNT(*) FROM app_user WHERE username NOT IN ('registration-old-admin','registration-old-reader')")[0][0])
    db("ALTER TABLE security_audit ADD CONSTRAINT registration_test_failure CHECK (actor <> 'registration-audit-fail')")
    check('audit failure rejects registration',request(client(),'POST','/auth/register',registration(name='registration-audit-fail'))[0]>=500)
    check('audit failure rolls back account',not db("SELECT username FROM app_user WHERE username='registration-audit-fail'"))
    db('ALTER TABLE security_audit DROP CHECK registration_test_failure')
    for role,pw_old in passwords.items():
        old=client();check('original '+role+' login',login(old,'registration-old-'+role.lower(),pw_old)==200)
        check('original '+role+' role preserved',request(old,'GET','/auth/me')[1]['role']==role)
        if role=='READER': check('reader cannot upload',request(old,'POST','/operations/uploads',{})[0]==403)
    check('anonymous cannot upload',request(client(),'POST','/operations/uploads',{})[0]==401)
    check('logout',request(who,'POST','/auth/logout',{})[0]==200)
    check('logout denies protected operation',request(who,'POST','/operations/forecasts',{})[0]==401)
    webport=free_port();web_env=dict(env,DEV_BACKEND_URL=base,REGISTRATION_BASE=f'http://127.0.0.1:{webport}',REGISTRATION_OUT=str(OUT))
    log=(OUT/'vite.log').open('w',encoding='utf-8');logs.append(log)
    vite=subprocess.Popen(['node',str(ROOT/'frontend/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port',str(webport),'--strictPort'],cwd=ROOT/'frontend',env=web_env,stdout=log,stderr=subprocess.STDOUT)
    with (OUT/'browser.log').open('w',encoding='utf-8') as log:
        browser=subprocess.Popen(['node',str(ROOT/'frontend/scripts/verify-registration.mjs')],cwd=ROOT,env=web_env,stdout=log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+1200
        while browser.poll() is None and time.monotonic()<deadline:
            marker=OUT/'restart.request'
            if marker.exists():
                marker.unlink();stop_java();start_java();(OUT/'restart.ready').write_text('ready')
            time.sleep(.5)
        if browser.poll() is None: browser.terminate();browser.wait();raise RuntimeError('browser acceptance timeout')
        check('real browser full lifecycle and restart',browser.returncode==0)
    stop_java();start_java(False)
    check('disabled mode advertised',not request(client(),'GET','/auth/registration')[1]['enabled'])
    check('disabled mode rejects server registration',request(client(),'POST','/auth/register',registration(name='registration-disabled'))[0]==403)
    check('disabled account never inserted',not db("SELECT username FROM app_user WHERE username='registration-disabled'"))
finally:
    for process in (vite,java):
        if process and process.poll() is None: process.terminate();process.wait(timeout=30)
    for log in logs:log.close()
