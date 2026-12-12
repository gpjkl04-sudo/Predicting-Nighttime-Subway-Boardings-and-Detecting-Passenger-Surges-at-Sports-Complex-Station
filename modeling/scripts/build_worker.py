"""Bundle the dependency-free Worker and existing static assets; preserve Site identity."""
from pathlib import Path
import base64,json,mimetypes
R=Path(__file__).resolve().parents[1];D=R/'dist';assets={}
for p in D.rglob('*'):
    if not p.is_file() or 'server' in p.relative_to(D).parts or '.openai' in p.relative_to(D).parts:continue
    binary=p.suffix in ['.zip','.png','.jpg','.ico'];typ=mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
    if p.suffix=='.js':typ='application/javascript'
    if not binary:typ+='; charset=utf-8'
    assets['/'+p.relative_to(D).as_posix()]=dict(binary=binary,type=typ,body=base64.b64encode(p.read_bytes()).decode() if binary else p.read_text(encoding='utf-8'))
adapter=(R/'worker/schedule.mjs').read_text().replace('export ','')
source=(R/'worker/index.mjs').read_text().replace("import {loadSchedule,tomorrowKst,loadSchedules,forecastDates,originKst,SOURCE_URL} from './schedule.mjs';",adapter)
(D/'server').mkdir(exist_ok=True);(D/'server/index.js').write_text('const ASSETS='+json.dumps(assets,ensure_ascii=False)+';\n'+source)
(D/'.openai').mkdir(exist_ok=True);manifest=R/'.openai/hosting.json'
(D/'.openai/hosting.json').write_text(manifest.read_text() if manifest.exists() else '{}')
print('Built Worker:',len(assets),'assets')
