"""Fixed controlled ablation: remove recent count only vs remove all 9 history features.
2024/2025 are previously inspected; this is retrospective, no tuning.
Run: python compare.py --source /path/to/research/multi_horizon --out /path/to/output
"""
import os
os.environ['OMP_NUM_THREADS']='2'
from pathlib import Path
import sys,argparse,json,hashlib,platform
import numpy as np,pandas as pd,sklearn,joblib
from sklearn.ensemble import HistGradientBoostingRegressor
p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--out',required=True);a=p.parse_args()
R=Path(a.source).resolve();O=Path(a.out).resolve();O.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(R));import train as t;import compare_history as hist
HC=[c for c in hist.HC if c!='recent_complete']
assert len(HC)==8
protocol={'question':'Remove direct recent-count input only, retaining 8 time-aligned history features (A,54 inputs), versus remove all 9 history inputs (B,46 inputs, deployed web model).','not_same_as_old_D1_ablation':'This is a controlled ablation on the current 46-feature multi-horizon base, not a comparison to the old D+1 model. The old target-relative lag2 is absent from both models. No replacement direct recent count is supplied to A.','horizons':t.HORIZONS,'target':'2호선 종합운동장역 승차 20~24시 합계','config':t.CONFIG,'history_features_A':HC,'history_features_B':[],'history_definition':'lag7=T-7; lag14=T-14; same-weekday mean4/max4/mean8 from T-7n; rolling mean7/mean28/std28 end at T-h-1=origin-1. Periods 7/28 calendar days; warmup min periods 7/14/14; train-only median imputation.','availability_assumption':'At origin 22:00 KST, night counts for origin-1 and earlier are supplied. This is a research assumption; historical API release timestamps are unverified. Origin day total ends at 24:00 and is unavailable at 22:00.','folds':t.FOLDS+[('2025_followup','2025-01-01','2025-12-31')],'train_end':'first target minus (h+2) calendar days, same for A/B','threshold':'same training-only weekday q90; actual surge y>threshold; warning prediction>threshold*multiplier; primary multiplier0.9, sensitivity1.0, no selection','selection':'Config, features, split, multipliers fixed before fitting. Prior 2024/2025 inspected; descriptive retrospective, not an untouched independent final test. No tuning on results.','checks':['A/B use identical train/evaluation dates, thresholds and schedule information','Recomputed B predictions must match deployed experiment archives','All history source full-night end timestamps <= forecast cutoff under availability assumption','Schedule/event available timestamps <= cutoff','Perturbing future target values must not affect history features before their availability'],'versions':{'python':platform.python_version(),'sklearn':sklearn.__version__,'pandas':pd.__version__,'numpy':np.__version__},'source_sha256':{str(q.relative_to(R)):t.sha(q) for q in [R/'train.py',R/'compare_history.py',R/'results/asof_inputs.csv',R/'results/predictions.csv',R/'data/jonghap_daily_2023_2025.csv']}}
if (O/'report.json').exists():raise RuntimeError('Preserve completed results; no retuning')
t.dump(O/'protocol_before_training.json',protocol);protocol_sha=t.sha(O/'protocol_before_training.json')
data=pd.read_csv(R/'results/asof_inputs.csv',keep_default_na=False)
old=pd.read_csv(R/'results/predictions.csv',keep_default_na=False)
metrics=[];predictions=[];audits=[];grouped=[];max_parity=0.;cutoff_audits=[]
# Reproduce feature construction and verify future observations cannot enter retained history.
y=pd.read_csv(R/'data/jonghap_daily_2023_2025.csv',parse_dates=['date']).sort_values('date').reset_index(drop=True)
def from_series(values,h):
 shifted=values.shift(h+1);same=pd.concat([values.shift(n*7) for n in range(1,9)],axis=1)
 return pd.DataFrame({'lag_7':values.shift(7),'lag_14':values.shift(14),'mean_7':shifted.rolling(7,min_periods=7).mean(),'mean_28':shifted.rolling(28,min_periods=14).mean(),'std_28':shifted.rolling(28,min_periods=14).std(ddof=0),'same_weekday_mean_4':same.iloc[:,:4].mean(axis=1),'same_weekday_max_4':same.iloc[:,:4].max(axis=1),'same_weekday_mean_8':same.mean(axis=1)})[HC]
for h in t.HORIZONS:
 d=data.loc[data.horizon.eq(h)].merge(hist.history(h)[['date']+HC],on='date',validate='one_to_one')
 hf=from_series(y.night_boardings,h)
 np.testing.assert_allclose(hf.to_numpy(),d[HC].to_numpy(),equal_nan=True,atol=1e-9)
 for idx in np.linspace(70,len(y)-1,30).astype(int):
  changed=y.night_boardings.copy();changed.iloc[idx-h:]=changed.iloc[idx-h:]*3+99999
  np.testing.assert_allclose(hf.iloc[idx],from_series(changed,h).iloc[idx],equal_nan=True,atol=1e-7)
 latest_offsets={'lag_7':7,'lag_14':14,'mean_7':h+1,'mean_28':h+1,'std_28':h+1,'same_weekday_mean_4':7,'same_weekday_max_4':7,'same_weekday_mean_8':7}
 dates=pd.to_datetime(d.date);cutoff=pd.to_datetime(d.cutoff_kst)
 for feature,offset in latest_offsets.items():
  # A complete 20~24h total becomes complete at 00:00 on the following day.
  source=dates-pd.to_timedelta(offset,unit='D');end=source+pd.Timedelta(days=1)
  violation=int((end>cutoff).sum());assert violation==0
  audits.append({'horizon':h,'feature':feature,'latest_source_relative_target':f'T-{offset}','earliest_full_night_completion_before_cutoff_hours':float((cutoff-end).dt.total_seconds().min()/3600),'future_or_incomplete_count':violation,'actual_publication_time_verified':False})
 for kind,field in [('schedule','schedule_available_at_kst'),('start_time_notice','time_available_at_kst')]:
  mask=d[field].ne('');available=pd.to_datetime(d.loc[mask,field],format='mixed');n=int((available>cutoff.loc[mask]).sum());assert n==0
  cutoff_audits.append({'horizon':h,'kind':kind,'known_timestamp_rows':int(mask.sum()),'after_cutoff':n,'rows_with_unknown_schedule':int(d.schedule_known.eq(0).sum())})
 vals=[]
 for period,start,end in protocol['folds']:
  tr_end=(pd.Timestamp(start)-pd.Timedelta(days=h+2)).strftime('%Y-%m-%d')
  tr=d.loc[d.date.le(tr_end)];va=d.loc[d.date.between(start,end)]
  assert pd.Timestamp(tr.date.max())<=pd.Timestamp(va.forecast_origin.min())-pd.Timedelta(days=2)
  b=t.fit(tr);xb=t.transform(b,va);pb=np.maximum(b['model'].predict(xb),0)
  threshold=pd.to_datetime(va.date).dt.dayofweek.map(b['weekday_threshold']).to_numpy(float)
  archived=old.loc[(old.horizon.eq(h))&(old.period.eq(period))].set_index('date').loc[va.date]
  max_parity=max(max_parity,float(np.max(abs(pb-archived.prediction.to_numpy()))))
  np.testing.assert_allclose(pb,archived.prediction,rtol=0,atol=1e-8);np.testing.assert_allclose(threshold,archived.threshold,rtol=0,atol=1e-8)
  ht=tr[HC].to_numpy(float);fill=np.nanmedian(ht,axis=0);ht=np.where(np.isnan(ht),fill,ht);mean=ht.mean(axis=0);std=np.where(ht.std(axis=0)>0,ht.std(axis=0),1.)
  hv=va[HC].to_numpy(float);hv=np.where(np.isnan(hv),fill,hv)
  xt=np.column_stack([t.transform(b,tr),(ht-mean)/std]);xv=np.column_stack([xb,(hv-mean)/std]);assert xt.shape[1]==54
  model=HistGradientBoostingRegressor(**t.CONFIG).fit(xt,tr.night_boardings,sample_weight=np.ones(len(tr)))
  pa=np.maximum(model.predict(xv),0)
  for name,pred in [('A_remove_recent_only',pa),('B_remove_all_history',pb)]:
   z=va[['date','forecast_origin','horizon','games_asof_prev22','schedule_known','cutoff_kst']].copy();z['actual']=va.night_boardings.to_numpy();z['prediction']=pred;z['threshold']=threshold;z['period']=period;z['model']=name;predictions.append(z)
   for m in [.9,1.]:metrics.append({'horizon':h,'period':period,'model':name,**t.stats(z.actual,pred,threshold,m)})
   if period.startswith('2024'):vals.append(z)
  if period=='2025_followup':joblib.dump({'base_state':{k:v for k,v in b.items() if k!='model'},'model':model,'history_columns':HC,'history_fill':fill,'history_mean':mean,'history_std':std,'feature_count':54},O/f'only_recent_removed_h{h}.joblib',compress=3)
  print(f'h{h} {period} complete',flush=True)
 for name,z in pd.concat(vals,ignore_index=True).groupby('model'):
  for m in [.9,1.]:metrics.append({'horizon':h,'period':'2024_pooled','model':name,**t.stats(z.actual,z.prediction,z.threshold,m)})
 print(f'horizon {h} done',flush=True)
P=pd.concat(predictions,ignore_index=True);pd.DataFrame(metrics).to_csv(O/'metrics.csv',index=False,encoding='utf-8-sig');P.to_csv(O/'predictions.csv',index=False,encoding='utf-8-sig');pd.DataFrame(audits).to_csv(O/'history_leakage_audit.csv',index=False,encoding='utf-8-sig');pd.DataFrame(cutoff_audits).to_csv(O/'schedule_cutoff_audit.csv',index=False,encoding='utf-8-sig')
for (h,period,name),z in P.groupby(['horizon','period','model']):
 for group,mask in [('Monday',pd.to_datetime(z.date).dt.dayofweek.eq(0)),('Other_weekdays',pd.to_datetime(z.date).dt.dayofweek.ne(0)),('No_scheduled_game',z.games_asof_prev22.eq(0)&z.schedule_known.eq(1)),('Scheduled_game',z.games_asof_prev22.gt(0)&z.schedule_known.eq(1))]:
  s=z.loc[mask]
  if len(s):grouped.append({'horizon':h,'period':period,'model':name,'group':group,**t.stats(s.actual,s.prediction,s.threshold,.9)})
pd.DataFrame(grouped).to_csv(O/'subgroup_metrics.csv',index=False,encoding='utf-8-sig')
assert t.sha(O/'protocol_before_training.json')==protocol_sha
naive=[{'horizon':h,'unshifted_mean_window_latest_source':'T-2','latest_night_end_minus_origin_cutoff_hours':24*h-46,'unavailable':24*h-46>0,'note':'Even D+2 uses origin-day 20~24 total incomplete at origin22.'} for h in t.HORIZONS]
t.dump(O/'report.json',{'protocol_sha256':protocol_sha,'versions':protocol['versions'],'max_difference_recomputed_B_vs_archive':max_parity,'future_perturbation_checks':150,'future_or_incomplete_history_violations':sum(x['future_or_incomplete_count'] for x in audits),'schedule_after_cutoff':sum(x['after_cutoff'] for x in cutoff_audits),'actual_history_publication_verified':False,'naive_original_shift2_rolling_audit':naive,'metrics':metrics,'independent_test':False})
print('COMPLETE. archived B parity max difference:',max_parity,flush=True)
