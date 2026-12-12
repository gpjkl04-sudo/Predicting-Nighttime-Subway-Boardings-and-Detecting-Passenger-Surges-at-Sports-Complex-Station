"""Create offline single HTML and a GitHub-ready source archive."""
from pathlib import Path
import zipfile
import re
R=Path(__file__).resolve().parents[1];D=R/'dist'
s=(D/'index.html').read_text(encoding='utf-8')
for name in ['model-day1.js','replay.js','engine.js','day1-app.js']:
    code=(D/name).read_text(encoding='utf-8').replace('</script','<\\/script')
    s=re.sub(r'<script src="'+re.escape(name)+r'(?:\?[^" ]*)?"></script>',lambda _: f'<script>\n{code}\n</script>',s)
s=s.replace('href="results.html"','href="https://jonghap-night-boarding-results.gpjkl04.chatgpt.site/results.html"').replace('href="source.zip"','href="https://jonghap-night-boarding-results.gpjkl04.chatgpt.site/source.zip"')
s=s.replace('<a href="next_night_standalone.html" download>HTML 저장</a>','').replace('href="./"','href="#forecast"').replace('href="multi-results.html"','href="https://jonghap-night-boarding-results.gpjkl04.chatgpt.site/multi-results.html"')
(D/'next_night_standalone.html').write_text(s,encoding='utf-8')
files=[R/'README.md',R/'package.json',R/'.gitignore']
for folder in ['dist','scripts','tests','.github','worker','final']:
    files.extend(p for p in (R/folder).rglob('*') if p.is_file() and p.suffix not in ['.pyc','.joblib'] and p.name!='source.zip' and '__pycache__' not in p.parts and 'server' not in p.relative_to(R).parts and '.openai' not in p.relative_to(R).parts)
with zipfile.ZipFile(D/'source.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(set(files)):z.write(p,p.relative_to(R).as_posix())
with zipfile.ZipFile(D/'source.zip') as z:assert z.testzip() is None
print('Created standalone HTML and source.zip:',len(files),'files')
