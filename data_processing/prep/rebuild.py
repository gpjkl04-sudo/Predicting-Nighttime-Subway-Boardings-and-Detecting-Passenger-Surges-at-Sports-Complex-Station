"""Verify official files, extract Jamsil schedules and validate the final join."""
from pathlib import Path
import csv, hashlib, subprocess, sys
root = Path(__file__).resolve().parent
with (root/'manifest.csv').open(encoding='utf-8-sig') as f:
    rows = list(csv.reader(f))[1:]
if len(rows) != 10:
    raise ValueError('원본 목록을 확인하세요.')
for original, filename, expected in rows:
    if hashlib.sha256((root/'raw'/filename).read_bytes()).hexdigest() != expected:
        raise ValueError(original)
for args in [['prepare_initial_schedule.py','--source-dir','raw','--out','data'],
             ['extract_remaining_schedule.py','--source-dir','raw'],['extract_2026.py'],['run.py']]:
    subprocess.run([sys.executable,*args],cwd=root,check=True)
