"""Fixed server-side cached source adapters -> quality -> idempotent V8 MySQL import."""
import argparse,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from teacher_data_prepare import prepare
from teacher_import import import_bundle,supersede_nyc,supersede_sources,ROOT

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    # Never replace previous raw inputs or previous cleaning evidence.
    from teacher_stage2_data import build
    prepared=a.output.parent/'prepared-stage2'
    data=build(prepared)
    result=import_bundle(prepared/'normalized.json',os.environ)
    result['superseded']=supersede_sources(data['correctionManifest']['supersedes'],os.environ)
    supersede_nyc(os.environ)
    result['quality']=data['quality']
    result['semanticVersion']='teacher-stage2-20261116'
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
