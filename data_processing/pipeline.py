"""Run the data workflow, with optional raw inputs or full model retraining."""
from pathlib import Path
import argparse
import subprocess
import sys

root = Path(__file__).resolve().parent
def run(file):
    print('>>>',file,flush=True)
    subprocess.run([sys.executable,'-u',str(root/file)],cwd=root,check=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--kbo',action='store_true',help='KBO 원본 10개에서 재추출')
    parser.add_argument('--subway',action='store_true',help='prep/01_원본에서 재집계 후 대조')
    parser.add_argument('--train',action='store_true',help='모델 재학습과 결과 검증')
    args=parser.parse_args()
    if not __debug__:
        raise RuntimeError('검증을 위해 python -O 옵션을 해제하세요.')
    if args.subway:
        run('prep/station218.py')
    run('prep/rebuild.py' if args.kbo else 'prep/run.py')
    run('analysis/features.py')
    if args.train:
        for name in ['experiment','verify_saved','extend','audit','confirm','report_metrics','validate']:
            run('analysis/'+name+'.py')
