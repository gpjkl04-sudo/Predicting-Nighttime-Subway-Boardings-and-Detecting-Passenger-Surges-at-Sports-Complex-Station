from train import *
import joblib,shutil
D=ROOT.parent/'dist'
b=joblib.load(ROOT/'B.joblib');m=b['model'];st=b['transform']
assert m.n_features_in_==45 and not set(b['features'])&set(lib.H)
z=dict(calendar_state=st['calendar'],team_mean=st['teams'][0],team_std=st['teams'][1],
 context_mean=st['start'][0],context_std=st['start'][1],training_start='2023-01-01',training_end='2024-12-30',training_days=730,
 weekday_threshold=b['threshold'],quantile=m.quantile,feature_count=45,model_id='B_HGB_q75',horizon=1,source_sha256=lib.sha(ROOT/'B.joblib'),base=float(m._baseline_prediction[0,0]),trees=[])
for stage in m._predictors:
    nodes=stage[0].nodes
    assert not any(nodes['is_categorical'])
    z['trees'].append([[float(r['value']),int(r['feature_idx']),float(r['num_threshold']),int(r['left']),int(r['right']),int(r['is_leaf'])] for r in nodes])
def compact(obj):
    return json.dumps(obj,default=lambda x:x.tolist(),ensure_ascii=False,separators=(',',':'),allow_nan=False)
(D/'model-day1.js').write_text('globalThis.DAY1_MODEL = '+compact(z)+';\n',encoding='utf8')
data=pd.read_csv(ROOT/'out/daily.csv')
r=json.loads((ROOT/'schedules.js').read_text().split('=',1)[1].strip().rstrip(';'))
r['counts']={k:v for k,v in r['counts'].items() if k in r['games']}
assert len(r['counts'])==546
(D/'replay.js').write_text('globalThis.D1_REPLAY = '+compact(r)+';')
t=data[data.date>='2025-01-01']
np.testing.assert_array_equal(t.actual,[r['counts'][k] for k in t.date])
(ROOT.parent/'tests/expected.json').write_text(compact(t[['date','B','threshold']].values.tolist()))
(D/'data').mkdir(exist_ok=True)
for name in ['전체판정','metrics','perm','오경보와_놓침_60일']:
 shutil.copy(ROOT/'out'/(name+'.csv'),D/'data')
js=data[['date','games','actual','threshold','B','D','B_RF','A','C','Ridge']].values.tolist()
(D/'study.js').write_text('globalThis.STUDY='+compact(js)+';')
