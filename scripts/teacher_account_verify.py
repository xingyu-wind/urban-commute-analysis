"""Actual Java/MySQL account, privilege, password and avatar acceptance.

Creates only a uniquely named acceptance account, then soft-deletes that account.
No password, session cookie, CSRF token or profile image is written to evidence.
"""
from __future__ import annotations
import argparse
import hashlib
import http.cookiejar
import importlib.util
import json
from pathlib import Path
import secrets
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
import zlib
from teacher_import import ROOT, connection, local_environment


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',default='http://127.0.0.1:8080')
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    evidence=dict(status='RUNNING',command=[sys.executable,*sys.argv],checks=[],http=[],
                  codeSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    def save():
        (args.output/'summary.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    def check(name,**facts):
        evidence['checks'].append(dict(check=name,passed=True,**facts));save();print(name,flush=True)
    def client():
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(agent,method,path,body=None,statuses=(200,),csrf=True,form=False,multipart=False):
        headers={}
        if method not in ('GET','HEAD'):
            if csrf:
                token=request(agent,'GET','/api/v1/auth/csrf')
                headers[token['headerName']]=token['token']
            if multipart:
                boundary='TeacherAcceptanceBoundary'
                headers['Content-Type']='multipart/form-data; boundary='+boundary
                body=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="avatar.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+body+f'\r\n--{boundary}--\r\n'.encode())
            else:
                headers['Content-Type']='application/x-www-form-urlencoded' if form else 'application/json'
                body=urllib.parse.urlencode(body or {}).encode() if form else json.dumps(body or {}).encode()
        try:
            with agent.open(urllib.request.Request(args.base+path,data=body,headers=headers,method=method),timeout=30) as response:
                status=response.status;data=response.read();content_type=response.headers.get('Content-Type','')
        except urllib.error.HTTPError as error:
            status=error.code;data=error.read();content_type=error.headers.get('Content-Type','')
        if '/auth/' not in path:
            evidence['http'].append(dict(method=method,path=path,status=status));save()
        assert status in statuses,f'{method} {path} returned {status}, expected {statuses}'
        return json.loads(data) if 'json' in content_type and data else data
    admin,reader,anonymous=client(),client(),client()
    username='stage1verify_'+secrets.token_hex(6)
    password='S1!'+secrets.token_hex(16)
    next_password='S1Next!'+secrets.token_hex(16)
    created=False
    registered=None
    try:
        env=local_environment()
        running=json.loads((ROOT/'data/private/dev-launcher/running.json').read_text(encoding='utf-8-sig'))
        spec=importlib.util.spec_from_file_location('account_acceptance_portable',Path(running['package'])/'launcher/portable.py')
        portable=importlib.util.module_from_spec(spec);spec.loader.exec_module(portable)
        credentials=portable.credentials()['ADMIN']
        request(admin,'POST','/api/v1/auth/login',credentials,form=True)
        del credentials
        request(anonymous,'GET','/api/v1/account/profile',statuses=(401,))
        request(anonymous,'GET','/api/v1/admin/users',statuses=(401,))
        request(admin,'POST','/api/v1/admin/users',dict(username=username,password=password,role='READER'),statuses=(200,201))
        created=True
        search=request(admin,'GET','/api/v1/admin/users?'+urllib.parse.urlencode(dict(q=username,page=1)))
        assert search['total']==1 and len(search['items'])==1
        request(reader,'POST','/api/v1/auth/login',dict(username=username,password=password),form=True)
        request(reader,'GET','/api/v1/admin/users',statuses=(403,))
        request(reader,'POST','/api/v1/operations/reproduction/forecast',dict(datasetId='CHICAGO_DAILY'),statuses=(403,))
        check('administrator-create-search-and-reader-access-denial',temporaryUsername=username)
        request(reader,'PUT','/api/v1/account/profile',dict(displayName='阶段验收账户',avatar='purple',introduction='独立账户功能核验'),csrf=False,statuses=(403,))
        profile=request(reader,'PUT','/api/v1/account/profile',dict(displayName='阶段验收账户',avatar='purple',introduction='独立账户功能核验'))
        assert profile['displayName']=='阶段验收账户' and profile['avatar']=='purple'
        profile=request(reader,'GET','/api/v1/account/profile')
        assert profile['username']==username and profile['displayName']=='阶段验收账户'
        check('self-profile-edit-persists-and-CSRF-required')
        # Tiny valid PNG; the service decodes and re-encodes instead of trusting filename/MIME.
        def png_chunk(kind,payload):
            return struct.pack('!I',len(payload))+kind+payload+struct.pack('!I',zlib.crc32(kind+payload)&0xffffffff)
        image=(b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',struct.pack('!2I5B',1,1,8,2,0,0,0))
               +png_chunk(b'IDAT',zlib.compress(b'\0\x60\xa0\x80'))+png_chunk(b'IEND',b''))
        request(reader,'POST','/api/v1/account/avatar',image,multipart=True,statuses=(200,201))
        avatar=request(reader,'GET','/api/v1/account/avatar')
        assert avatar.startswith(b'\x89PNG\r\n\x1a\n')
        request(reader,'POST','/api/v1/account/avatar',b'not a PNG image',multipart=True,statuses=(400,415,422))
        check('avatar-decode-reencode-read-and-invalid-image-rejection',storedBytes=len(avatar))
        request(reader,'POST','/api/v1/account/password',dict(currentPassword='IncorrectPassword!123',newPassword=next_password),statuses=(403,))
        request(reader,'POST','/api/v1/account/password',dict(currentPassword=password,newPassword=next_password))
        request(reader,'GET','/api/v1/account/profile',statuses=(401,))
        request(reader,'POST','/api/v1/auth/login',dict(username=username,password=password),form=True,statuses=(401,))
        request(reader,'POST','/api/v1/auth/login',dict(username=username,password=next_password),form=True)
        check('password-change-invalidates-old-session-and-old-password')
        request(admin,'PATCH','/api/v1/admin/users/'+username,dict(role='ADMIN',enabled=True))
        request(reader,'GET','/api/v1/admin/users')
        request(admin,'PATCH','/api/v1/admin/users/'+username,dict(role='READER',enabled=True))
        request(reader,'GET','/api/v1/admin/users',statuses=(403,))
        check('role-changes-enforced-on-existing-session')
        request(admin,'DELETE','/api/v1/admin/users/'+username)
        created=False
        request(reader,'GET','/api/v1/account/profile',statuses=(401,))
        request(reader,'POST','/api/v1/auth/login',dict(username=username,password=next_password),form=True,statuses=(401,))
        with connection(env) as db:
            with db.cursor() as cursor:
                cursor.execute('SELECT enabled,password_hash FROM app_user WHERE username=%s',(username,))
                enabled,stored_hash=cursor.fetchone()
                assert not enabled and stored_hash!=next_password and stored_hash.startswith('$2')
                cursor.execute('SELECT COUNT(*) FROM security_audit WHERE object_id=%s OR actor=%s',(username,username))
                audit_count=cursor.fetchone()[0]
                assert audit_count>=5
        check('soft-delete-invalidates-session-and-login-with-password-hash-and-audit',auditEvents=audit_count)
        registration=request(anonymous,'GET','/api/v1/auth/registration')
        if registration.get('enabled'):
            registered='stage1register_'+secrets.token_hex(6)
            registration_password='S1Register!'+secrets.token_hex(16)
            request(anonymous,'POST','/api/v1/auth/register',dict(username=registered,password=registration_password,confirmPassword=registration_password),statuses=(201,))
            request(anonymous,'POST','/api/v1/auth/login',dict(username=registered,password=registration_password),form=True)
            assert request(anonymous,'GET','/api/v1/auth/me')['username']==registered
            request(anonymous,'POST','/api/v1/auth/logout')
            request(anonymous,'GET','/api/v1/auth/me',statuses=(401,))
            request(admin,'DELETE','/api/v1/admin/users/'+registered)
            registered=None
            check('local-registration-login-logout-and-cleanup')
        request(admin,'POST','/api/v1/auth/logout')
        request(admin,'GET','/api/v1/auth/me',statuses=(401,))
        check('logout-invalidates-session')
        evidence['status']='PASS';evidence['exitCode']=0;save()
    except Exception as error:
        evidence['status']='FAIL';evidence['exitCode']=1
        evidence['failure']=dict(type=type(error).__name__,message=str(error) if isinstance(error,AssertionError) else 'See local service logs; sensitive values omitted')
        save();raise
    finally:
        if created:
            try:request(admin,'DELETE','/api/v1/admin/users/'+username)
            except Exception:pass
        if registered:
            try:request(admin,'DELETE','/api/v1/admin/users/'+registered)
            except Exception:pass


if __name__=='__main__':main()
