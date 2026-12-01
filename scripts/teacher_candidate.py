"""Build/check a local Windows candidate with actual Java and static frontend artifacts.

Runtime, input cache, source Python entry points and current-user DPAPI remain
documented external dependencies. This does not claim clean-machine portability.
"""
import argparse,datetime,hashlib,json,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PACKAGE=ROOT/'dist/ui-workbench-install-03'
ENTRY_FILES=['scripts/dev-runtime.py','scripts/teacher_demo_server.py','scripts/teacher_stage2.py','scripts/teacher_candidate.py',
 'scripts/teacher_web_ingest.py','scripts/teacher_stage2_data.py','scripts/teacher_data_prepare.py',
 'scripts/teacher_import.py','scripts/teacher_stage1.py','scripts/s8_adapter_bridge.py','ml/teacher_forecast.py']
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def write(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')

def build(target):
    target=target.resolve()
    if not target.is_relative_to(ROOT/'dist') or target.exists():raise ValueError('Use a new candidate directory within project dist')
    jar=ROOT/'backend/target/urban-commute-backend-0.1.0-SNAPSHOT.jar';web=ROOT/'frontend/dist'
    if not jar.is_file() or not (web/'index.html').is_file():raise ValueError('Build current backend and frontend first')
    target.mkdir(parents=True);(target/'backend').mkdir();shutil.copy2(jar,target/'backend/backend.jar');shutil.copytree(web,target/'frontend')
    entries=[]
    for name in ENTRY_FILES:
        path=ROOT/name;entries.append(dict(path=name,sha256=sha(path)))
        copied=target/'source-evidence'/name;copied.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,copied)
    # CMD only dispatches the owned Python launcher. All background processes are hidden by it.
    for name,action in [('START','start'),('STOP','stop')]:
        content='@echo off\r\n"'+str(ROOT/'ml/.venv/Scripts/python.exe')+'" "'+str(ROOT/'scripts/teacher_stage2.py')+'" '+action+' --candidate "%~dp0." --output "'+str(ROOT/'data/private/teacher-stage2')+'\\candidate-'+action+'-%RANDOM%-%RANDOM%"\r\nset "stage2Exit=%errorlevel%"\r\nif not "%stage2Exit%"=="0" pause\r\nexit /b %stage2Exit%\r\n'
        (target/(name+'.cmd')).write_bytes(content.encode('utf-8'))
    (target/'CHECK.cmd').write_bytes(('@echo off\r\n"'+str(PACKAGE/'runtime/python/python.exe')+'" "'+str(ROOT/'scripts/teacher_candidate.py')+'" check --candidate "%~dp0." --output "'+str(ROOT/'data/private/teacher-stage2')+'\\candidate-check-%RANDOM%-%RANDOM%.json"\r\nset "stage2Exit=%errorlevel%"\r\nif not "%stage2Exit%"=="0" pause\r\nexit /b %stage2Exit%\r\n').encode('utf-8'))
    (target/'README.md').write_text('# 第二阶段本机演示候选\n\n双击 CHECK.cmd、START.cmd，浏览器访问 http://127.0.0.1:5173；STOP.cmd 正常停止，保留数据库。\n\n此目录包含本次Java后端与前端静态构建，启动不需要Vite。运行依赖原Windows机器、Java、项目源码目录、便携MySQL/Python、锁定的ml/.venv、原始输入缓存和当前用户DPAPI。不是移机开箱安装包；不包含原始数据或凭据。\n\n首次准备使用项目 scripts/teacher_stage2.py init，新建独立profile；网页同步与训练和独立Hive/DataX批作业分开执行。详细步骤见 docs/guides/Teacher-Reproduction-Competition-Demo-20261115.md。\n',encoding='utf-8')
    files=[dict(path=str(p.relative_to(target)).replace('\\','/'),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(target.rglob('*')) if p.is_file()]
    manifest=dict(createdAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),projectRoot=str(ROOT),portablePackage=str(PACKAGE),
      profile='teacher-stage2',scope='local Windows source environment; actual backend jar and static frontend, no Vite at runtime',
      files=files,externalSourceFiles=entries,inputs=[dict(path='data/private/teacher-stage2/active/normalized.json',sha256=sha(ROOT/'data/private/teacher-stage2/active/normalized.json'))],
      requiredDependencies=['Java 21+','project portable MySQL/Python','ml/.venv pinned scientific environment','current-user DPAPI and input cache'],
      cleanMachinePortabilityVerified=False)
    write(target/'candidate.json',manifest);return dict(passed=True,directory=str(target),files=len(files),backendSha256=sha(target/'backend/backend.jar'),frontendIndexSha256=sha(target/'frontend/index.html'))

def check(target):
    target=target.resolve();m=read(target/'candidate.json');assert m['projectRoot']==str(ROOT)
    for item in m['files']:assert sha(target/item['path'])==item['sha256']
    for item in m['externalSourceFiles']+m['inputs']:assert sha(ROOT/item['path'])==item['sha256']
    for path in [PACKAGE/'runtime/python/python.exe',PACKAGE/'state/instance.json',ROOT/'ml/.venv/Scripts/python.exe',ROOT/'data/private/dev-launcher/teacher-stage2-db.dpapi']:assert path.is_file()
    java=shutil.which('java');assert java
    version=subprocess.run([java,'-version'],capture_output=True,text=True);assert version.returncode==0
    probe=subprocess.run([str(ROOT/'ml/.venv/Scripts/python.exe'),'-c',"import sys;sys.path.insert(0,'ml');from forecast import runtime_config;runtime_config()"],cwd=ROOT,capture_output=True);assert probe.returncode==0
    lines=(version.stderr or version.stdout).splitlines();java_version=next((line for line in lines if 'version "' in line),lines[0])
    return dict(passed=True,candidate=str(target),profile=m['profile'],filesChecked=len(m['files']),externalSourceFilesChecked=len(m['externalSourceFiles']),javaVersion=java_version,modelDependenciesVerified=True,cleanMachinePortabilityVerified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['build','check']);p.add_argument('--candidate',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.action=='build':result=build(a.output)
    else:
        if not a.candidate:p.error('--candidate required for check')
        result=check(a.candidate);a.output.parent.mkdir(parents=True,exist_ok=True);write(a.output,result)
    print(json.dumps(result))
if __name__=='__main__':main()
