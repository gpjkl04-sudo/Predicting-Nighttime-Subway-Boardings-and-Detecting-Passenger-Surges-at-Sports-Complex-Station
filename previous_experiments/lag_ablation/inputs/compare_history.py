"""Faculty-aligned comparison retaining historical-ridership inputs under explicit availability assumptions.
Fixed settings; no tuning. This adds a comparison after the no-history follow-up was inspected.
"""
from pathlib import Path
import json,os
os.environ.setdefault('OMP_NUM_THREADS','2')
import numpy as np,pandas as pd,joblib
from sklearn.ensemble import HistGradientBoostingRegressor
import train as t
R=Path(__file__).resolve().parent;O=R/'history_comparison'
HC=['recent_complete','lag_7','lag_14','mean_7','mean_28','std_28','same_weekday_mean_4','same_weekday_max_4','same_weekday_mean_8']
def history(h):
 d=pd.read_csv(R/'data/jonghap_daily_2023_2025.csv',parse_dates=['date']).sort_values('date');y=d.night_boardings
 d['recent_complete']=y.shift(h+1)
 for n in [7,14]:d[f'lag_{n}']=y.shift(n)
 d['mean_7']=y.shift(h+1).rolling(7,min_periods=7).mean()
 d['mean_28']=y.shift(h+1).rolling(28,min_periods=14).mean()
 d['std_28']=y.shift(h+1).rolling(28,min_periods=14).std(ddof=0)
 same=pd.concat([y.shift(n*7) for n in range(1,9)],axis=1)
 d['same_weekday_mean_4']=same.iloc[:,:4].mean(axis=1);d['same_weekday_max_4']=same.iloc[:,:4].max(axis=1);d['same_weekday_mean_8']=same.mean(axis=1)
 d['date']=d.date.dt.strftime('%Y-%m-%d')
 return d[['date']+HC]
def add_x(b,d):
 a=d[HC].to_numpy(float);a=np.where(np.isnan(a),b['history_fill'],a)
 return np.column_stack([t.transform(b,d),(a-b['history_mean'])/b['history_std']])
def main():
 O.mkdir(exist_ok=True)
 if (O/'report.json').exists():raise RuntimeError('Comparison already complete; do not retune')
 protocol={'reason':'Faculty guidance: operational API latency may be assumed; analyze related variables rather than overfocus on live sync.','config':t.CONFIG,'horizons':t.HORIZONS,'history_features':HC,'availability_assumption':'At origin date 22:00 KST, night totals through origin-1 are complete and supplied. Actual historical publication times are not proven. No target/target-1 full-night counts are used for h>=2.','training_label_buffer':'As in no-history experiment: train through first target - h - 2 days','selection':'No tuning; compare same fixed settings and splits. 2025 already inspected and this is a descriptive follow-up.','permutation':'2024 validation only; 3 repeats, groups permuted together, MAE increase. Predictive dependence, not causal identification.'}
 t.dump(O/'protocol_before_training.json',protocol);ps=t.sha(O/'protocol_before_training.json')
 data=pd.read_csv(R/'results/asof_inputs.csv',keep_default_na=False);metrics=[];predictions=[];importance=[]
 for h in t.HORIZONS:
  assert h+1<=7
  d=data.loc[data.horizon.eq(h)].merge(history(h),on='date',validate='one_to_one')
  vals=[]
  for period,start,end in t.FOLDS+[('2025_followup','2025-01-01','2025-12-31')]:
   tr_end=(pd.Timestamp(start)-pd.Timedelta(days=h+2)).strftime('%Y-%m-%d')
   tr=d.loc[d.date.le(tr_end)];va=d.loc[d.date.between(start,end)]
   b=t.fit(tr)
   hist=tr[HC].to_numpy(float);fill=np.nanmedian(hist,axis=0);hist=np.where(np.isnan(hist),fill,hist)
   b.update(history_fill=fill,history_mean=hist.mean(axis=0),history_std=np.where(hist.std(axis=0)>0,hist.std(axis=0),1.),history_columns=HC,feature_count=55)
   model=HistGradientBoostingRegressor(**t.CONFIG).fit(add_x(b,tr),tr.night_boardings,sample_weight=np.ones(len(tr)));b['model']=model
   xv=add_x(b,va);pr=np.maximum(model.predict(xv),0);threshold=pd.to_datetime(va.date).dt.dayofweek.map(b['weekday_threshold']).to_numpy(float)
   z=va[['date','forecast_origin','horizon']].copy();z['actual']=va.night_boardings.to_numpy();z['prediction']=pr;z['threshold']=threshold;z['period']=period;predictions.append(z)
   if period.startswith('2024'):
    vals.append(z);base=np.mean(abs(z.actual.to_numpy()-pr))
    groups={'달력':list(range(20)),'경기수·팀·일정확인':[20]+list(range(21,41))+[45],'예정시작시각':list(range(41,45)),'과거승차실적':list(range(46,55))}
    for group,ix in groups.items():
     for repeat in range(3):
      rng=np.random.default_rng(42+100*h+repeat);order=rng.permutation(len(xv));alt=xv.copy();alt[:,ix]=xv[order][:,ix]
      pred=np.maximum(model.predict(alt),0);importance.append(dict(horizon=h,fold=period,group=group,repeat=repeat,days=len(va),base_MAE=float(base),permuted_MAE=float(np.mean(abs(z.actual.to_numpy()-pred))),MAE_increase=float(np.mean(abs(z.actual.to_numpy()-pred))-base)))
   for mult in [.9,1.]:metrics.append(dict(horizon=h,period=period,model='history_quantile',**t.stats(z.actual,pr,threshold,mult)))
   if period=='2025_followup':joblib.dump(b,O/f'history_model_h{h}.joblib',compress=3)
  pool=pd.concat(vals,ignore_index=True)
  for mult in [.9,1.]:metrics.append(dict(horizon=h,period='2024_pooled',model='history_quantile',**t.stats(pool.actual,pool.prediction,pool.threshold,mult)))
  print('history horizon',h,'complete',flush=True)
 pd.DataFrame(metrics).to_csv(O/'metrics.csv',index=False,encoding='utf-8-sig');pd.concat(predictions,ignore_index=True).to_csv(O/'predictions.csv',index=False,encoding='utf-8-sig')
 imp=pd.DataFrame(importance);imp.to_csv(O/'permutation_repeats_2024.csv',index=False,encoding='utf-8-sig')
 agg=[]
 for (h,g),z in imp.groupby(['horizon','group']):agg.append(dict(horizon=h,group=g,MAE_increase=float(np.average(z.MAE_increase,weights=z.days)),std_over_folds_and_repeats=float(z.MAE_increase.std(ddof=0))))
 pd.DataFrame(agg).to_csv(O/'group_importance_2024.csv',index=False,encoding='utf-8-sig')
 assert t.sha(O/'protocol_before_training.json')==ps
 t.dump(O/'report.json',{'protocol_sha256':ps,'availability_assumption':protocol['availability_assumption'],'metrics':metrics,'importance':agg,'causality_established':False,'independent_test':False})
 print('History comparison and variable-group importance complete',flush=True)
if __name__=='__main__':main()
