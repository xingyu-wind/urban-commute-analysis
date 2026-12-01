"""Archive the current reviewable source without private data or build runtimes."""
import argparse,datetime,hashlib,json,subprocess,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'docs/stage-reports/evidence/Teacher-Reproduction-Stage-1-20261115'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--evidence',type=Path,default=EVIDENCE);a=p.parse_args();target=a.output.resolve();evidence=a.evidence.resolve()
    if not evidence.is_relative_to(ROOT/'docs/stage-reports/evidence'):raise ValueError('Evidence must be within the project evidence directory')
    if target.exists():raise ValueError('Refusing to replace an existing delivery archive')
    if not target.is_relative_to(ROOT/'dist'):raise ValueError('Delivery archive must be in project dist')
    raw=subprocess.check_output(['git','ls-files','-z','--cached','--others','--exclude-standard'],cwd=ROOT).decode('utf-8')
    own={str((evidence/n).relative_to(ROOT)).replace('\\','/') for n in ('source-manifest.json','source-delivery.json')}
    files=[]
    for name in sorted(set(raw.split('\0'))-{' '}):
        if not name:continue
        path=ROOT/name
        if name in own or not path.is_file():continue
        if name.startswith(('data/private/','data/raw/','data/external/','dist/','backend/target/','frontend/outputs/')) or any(part in ('.git','node_modules','.venv') for part in Path(name).parts) or path.suffix=='.dpapi' or path.name=='.env':
            raise ValueError('Private/build path unexpectedly entered the source listing: '+name)
        files.append(dict(path=name,bytes=path.stat().st_size,sha256=sha(path)))
    manifest=dict(capturedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        gitHead=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        branch=subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip(),
        scope='current tracked and nonignored source, including preserved pre-existing edits; no git commit or release created',
        fileCount=len(files),files=files,excludedSelf=['source-manifest.json','source-delivery.json'])
    evidence.mkdir(parents=True,exist_ok=True);manifest_path=evidence/'source-manifest.json'
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for item in files:z.write(ROOT/item['path'],item['path'])
        z.write(manifest_path,str(manifest_path.relative_to(ROOT)))
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:raise ValueError('Archive CRC verification failed')
        for item in files:
            if hashlib.sha256(z.read(item['path'])).hexdigest()!=item['sha256']:raise ValueError('Source archive mismatch')
    delivery=dict(passed=True,archive=str(target.relative_to(ROOT)).replace('\\','/'),archiveBytes=target.stat().st_size,archiveSha256=sha(target),
                  manifestSha256=sha(manifest_path),sourceFiles=len(files),allArchivedFileHashesVerified=True,rawDataAndCredentialsIncluded=False,gitHead=manifest['gitHead'])
    (evidence/'source-delivery.json').write_text(json.dumps(delivery,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(delivery))
if __name__=='__main__':main()
