"""Direct D+2..D+6 forecasts with horizon-specific as-of schedules and purged splits.
No model/threshold tuning on 2025. Inputs and original results remain unchanged.
"""
from pathlib import Path
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
import argparse,hashlib,json,platform
import numpy as np
import pandas as pd
import joblib,sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from reference_rules import estimated_time
R=Path(__file__).resolve().parent
TEAMS=['LG','두산','KIA','KT','NC','SSG','롯데','삼성','키움','한화']
TC=[f'{role}_{t}_games' for role in ['home','away'] for t in TEAMS]
CTX=['rule_day','rule_evening','rule_night','rule_time_uncertainty']
COLS=['games_asof_prev22']+TC+CTX+['schedule_known']
HORIZONS=[2,3,4,5,6]
FOLDS=[('2024_H1','2024-01-01','2024-06-30'),('2024_H2','2024-07-01','2024-12-30')]
CONFIG=dict(loss='quantile',quantile=.75,max_iter=200,max_leaf_nodes=15,min_samples_leaf=15,l2_regularization=10,learning_rate=.05,early_stopping=False,random_state=42)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,z):
 def conv(v):
  if isinstance(v,np.ndarray):return v.tolist()
  if isinstance(v,np.generic):return v.item()
  if isinstance(v,(pd.Timestamp,Path)):return str(v)
  raise TypeError(type(v).__name__)
 Path(p).write_text(json.dumps(z,ensure_ascii=False,indent=2,default=conv,allow_nan=False))
def prepare():
 daily=pd.read_csv(R/'data/jonghap_daily_2023_2025.csv',parse_dates=['date'])
 assert len(daily)==1096 and daily.date.is_unique
 events=pd.read_csv(R/'data/schedule_event_log.csv',keep_default_na=False)
 events['available']=pd.to_datetime(events.available_at_kst,format='mixed')
 events=events.sort_values(['date','available','priority','event_id'])
 ev={k:g for k,g in events.groupby('date')}
 initial=pd.read_csv(R/'data/kbo_initial_dated_rows.csv',keep_default_na=False).set_index('date')
 remaining=pd.read_csv(R/'data/remaining_schedule_cells.csv',keep_default_na=False)
 updates=json.loads((R/'data/team_updates.json').read_text())
 times=pd.read_csv(R/'data/game_context_event_log.csv',keep_default_na=False)
 times=times.loc[times.kind.eq('regular_time')].copy();times['available']=pd.to_datetime(times.available_at_kst,format='mixed')
 allrows=[]
 for h in HORIZONS:
  for day,y in zip(daily.date,daily.night_boardings):
   key=day.strftime('%Y-%m-%d');origin=day-pd.Timedelta(days=h);cut=origin+pd.Timedelta(hours=22)
   candidates=ev.get(key,events.iloc[:0]);candidates=candidates.loc[candidates.available.le(cut)]
   e=candidates.iloc[-1] if len(candidates) else None
   known=int(e is not None);n=int(e.games) if known else 0
   pair='';source='';av='';kind='unconfirmed';eid=''
   if known:
    source=e.evidence_url;av=str(e.available);kind=e.evidence_kind;eid=int(e.event_id)
    if n:
     if kind=='initial_schedule_carried_forward':pair=initial.loc[key,'initial_matchup'] if key in initial.index else ''
     elif kind.startswith('remaining'):
      rr=remaining.loc[remaining.date.eq(key)&remaining.source_id.eq(kind)]
      if len(rr)==1:pair=str(rr.iloc[0].jamsil_cell).replace('(DH)','').strip()
     elif kind=='verified_individual_update':pair=updates.get(key,'')
   away=home=''
   if n:
    parts=pair.split('-')
    if len(parts)!=2 or parts[0] not in TEAMS or parts[1] not in ['LG','두산'] or parts[0]==parts[1]:
     raise ValueError(f'Unresolved announced matchup: {key}, horizon {h}, {pair}, {kind}')
    away,home=parts
   tt=estimated_time(day,n) if n else [];verified=0;tav='';tsrc=''
   eligible=times.loc[times.date.eq(key)&times.available.le(cut)].sort_values('available')
   if n and len(eligible):
    t=eligible.iloc[-1];tt[0]=t.start_time;verified=1;tav=str(t.available);tsrc=t.source_url
   row=dict(date=key,forecast_origin=origin.strftime('%Y-%m-%d'),horizon=h,cutoff_kst=str(cut),night_boardings=float(y),schedule_known=known,games_asof_prev22=n,source_event_id=eid,schedule_available_at_kst=av,schedule_source=source,schedule_kind=kind,time_available_at_kst=tav,time_source=tsrc,time_basis='notice_first_game_plus_rule_estimates' if verified else 'annual_rule_estimate_unverified_publication' if n else 'not_applicable',start_times=';'.join(tt),home=home,away=away)
   for role,team in [('home',home),('away',away)]:
    for t in TEAMS:row[f'{role}_{t}_games']=n*int(t==team)
   for b in ['day','evening','night']:row['rule_'+b]=sum(('day' if t<'17:00' else 'evening' if t<'18:00' else 'night')==b for t in tt)
   row['rule_time_uncertainty']=n-verified
   assert not av or pd.Timestamp(av)<=cut
   assert not tav or pd.Timestamp(tav)<=cut
   allrows.append(row)
 return pd.DataFrame(allrows)
def calendar(d,schedule=False,state=None):
 date=pd.to_datetime(d.date);dow=date.dt.dayofweek.to_numpy();month=date.dt.month.to_numpy()
 cat=np.column_stack([np.eye(7)[dow],np.eye(12)[month-1]])
 n=np.column_stack([dow>=5]).astype(float)
 if schedule:n=np.column_stack([n,d.games_asof_prev22.to_numpy(float)])
 if state is None:state=(n.mean(axis=0),np.where(n.std(axis=0)>0,n.std(axis=0),1.))
 return np.column_stack([cat,(n-state[0])/state[1]]),state
def transform(b,d):
 cal,_=calendar(d,True,b['calendar_state'])
 return np.column_stack([cal,(d[TC].to_numpy(float)-b['team_mean'])/b['team_std'],(d[CTX].to_numpy(float)-b['context_mean'])/b['context_std'],d.schedule_known.to_numpy(float)])
def fit(tr):
 scale=lambda a:np.where(a>0,a,1.)
 b=dict(calendar_state=calendar(tr,True)[1],team_mean=tr[TC].mean().to_numpy(),team_std=scale(tr[TC].std(ddof=0).to_numpy()),context_mean=tr[CTX].mean().to_numpy(),context_std=scale(tr[CTX].std(ddof=0).to_numpy()),team_columns=TC,context_columns=CTX,training_end=str(tr.date.max()),weekday_threshold=tr.groupby(pd.to_datetime(tr.date).dt.dayofweek).night_boardings.quantile(.9).to_dict(),schedule_known_feature=True,feature_count=46)
 x=transform(b,tr);assert x.shape[1]==46 and np.isfinite(x).all()
 b['model']=HistGradientBoostingRegressor(**CONFIG).fit(x,tr.night_boardings,sample_weight=np.ones(len(tr)))
 return b
def stats(y,p,t,m):
 y=np.asarray(y,float);p=np.asarray(p,float);t=np.asarray(t,float);a=y>t;b=p>t*m
 tp=int((a&b).sum());fp=int((~a&b).sum());fn=int((a&~b).sum());tn=int((~a&~b).sum())
 return dict(days=len(y),MAE=float(np.mean(abs(y-p))),RMSE=float(np.sqrt(np.mean((y-p)**2))),recall=tp/(tp+fn) if tp+fn else None,precision=tp/(tp+fp) if tp+fp else None,TP=tp,FP=fp,FN=fn,TN=tn,alarm_multiplier=m)
def export(b,h,out):
 model=b['model'];trees=[]
 for stage in model._predictors:
  nodes=stage[0].nodes;assert not any(nodes['is_categorical'])
  trees.append([[float(r['value']),int(r['feature_idx']),float(r['num_threshold']),int(r['left']),int(r['right']),int(r['is_leaf'])] for r in nodes])
 z={k:v for k,v in b.items() if k!='model'}
 z.update(base=float(model._baseline_prediction[0,0]),trees=trees,model_id=f'direct-h{h}-asof-q075-v1',horizon=h,source_sha256=sha(out/f'model_h{h}.joblib'),quantile=.75,description=f'{h}일 뒤 직접 예측 · as-of 일정 복원')
 return z

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',default=str(R/'results'));a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 if (out/'report.json').exists():raise RuntimeError('Experiment complete. Preserve results; do not retune on 2025.')
 sources={q.name:sha(q) for q in (R/'data').iterdir() if q.is_file()}
 protocol=dict(horizons=HORIZONS,issue_time='origin date 22:00 KST',target='origin date + h days, 20:00~24:00; 2호선 종합운동장 승차 합계',method='five direct models, no ridership-history inputs',features='calendar21 + teams20 + time4 + schedule_known1 =46',split='2024 H1/H2 chronological; train_end = first target date - horizon - 2 days',label_availability='Conservative two-day label publication buffer for fitting. Historical provider release times remain unverified.',config=CONFIG,threshold='training same-weekday q90',alarms=[.9,1.],baseline='weekday mean and calendar Ridge(alpha=1), refit on same train dates per horizon',selection='fixed config, no hyperparameter or alarm tuning; 2025 descriptive follow-up only',source_hashes=sources,limitations=['Individual start-time notices are not exhaustive; annual rules have unverified publication times.','No target-day results, cancellations or ridership are used as predictors. Only archived events available <= issue cutoff are selected.','Unknown schedule is explicitly flagged, not asserted as zero games. Live unknown schedules withhold forecasts.','2024/2025 were inspected previously; this experiment is not an untouched independent test.','Live page uses collection-time schedules; it is not an archived fixed-22:00 issuance system.'])
 dump(out/'protocol_before_training.json',protocol);protocol_sha=sha(out/'protocol_before_training.json')
 data=prepare();data.to_csv(out/'asof_inputs.csv',index=False,encoding='utf-8-sig')
 metrics=[];predictions=[];exports={};checks=[];splits=[]
 for h in HORIZONS:
  d=data.loc[data.horizon.eq(h)].copy()
  periods=FOLDS+[('2025_followup','2025-01-01','2025-12-31')]
  valparts=[]
  for period,start,end in periods:
   tr_end=(pd.Timestamp(start)-pd.Timedelta(days=h+2)).strftime('%Y-%m-%d')
   tr=d.loc[d.date.le(tr_end)];va=d.loc[d.date.between(start,end)].copy()
   assert pd.Timestamp(tr.date.max())<=pd.Timestamp(va.forecast_origin.min())-pd.Timedelta(days=2)
   b=fit(tr);x=transform(b,va);pr=np.maximum(b['model'].predict(x),0)
   threshold=pd.to_datetime(va.date).dt.dayofweek.map(b['weekday_threshold']).to_numpy(float)
   means=tr.groupby(pd.to_datetime(tr.date).dt.dayofweek).night_boardings.mean()
   weekday=pd.to_datetime(va.date).dt.dayofweek.map(means).to_numpy(float)
   xc,cs=calendar(tr);xv,_=calendar(va,False,cs)
   ridge=Ridge(alpha=1.).fit(xc,tr.night_boardings);baseline=np.maximum(ridge.predict(xv),0)
   z=va[['date','forecast_origin','horizon','cutoff_kst','schedule_known','games_asof_prev22','start_times','home','away']].copy()
   z['actual']=va.night_boardings.to_numpy();z['prediction']=pr;z['threshold']=threshold;z['weekday_prediction']=weekday;z['calendar_prediction']=baseline;z['period']=period;predictions.append(z)
   for name,pred in [('direct_quantile',pr),('weekday_mean',weekday),('calendar_ridge',baseline)]:
    for m in [.9,1.]:metrics.append(dict(horizon=h,period=period,model=name,**stats(z.actual,pred,threshold,m)))
   if period.startswith('2024'):valparts.append(z)
   splits.append(dict(horizon=h,period=period,training_start=str(tr.date.min()),training_end=tr_end,first_forecast_origin=va.forecast_origin.min(),target_start=start,target_end=end,train_days=len(tr),valid_days=len(va)))
   if period=='2025_followup':
    joblib.dump(b,out/f'model_h{h}.joblib',compress=3);rb=joblib.load(out/f'model_h{h}.joblib');np.testing.assert_allclose(pr,np.maximum(rb['model'].predict(transform(rb,va)),0),rtol=0,atol=1e-9)
    exports[str(h)]=export(rb,h,out)
    for idx in [0,len(va)//2,len(va)-1]:checks.append(dict(horizon=h,input=dict(date=z.iloc[idx].date,games=[dict(home=va.iloc[idx].home,away=va.iloc[idx].away,time=t,estimated=i>=int(va.iloc[idx].games_asof_prev22-va.iloc[idx].rule_time_uncertainty)) for i,t in enumerate(str(va.iloc[idx].start_times).split(';')) if t],schedule_known=int(va.iloc[idx].schedule_known)),expected=float(pr[idx]),threshold=float(threshold[idx])))
  pooled=pd.concat(valparts,ignore_index=True)
  for name,col in [('direct_quantile','prediction'),('weekday_mean','weekday_prediction'),('calendar_ridge','calendar_prediction')]:
   for m in [.9,1.]:metrics.append(dict(horizon=h,period='2024_pooled',model=name,**stats(pooled.actual,pooled[col],pooled.threshold,m)))
  print(f'horizon {h} complete',flush=True)
 pd.DataFrame(metrics).to_csv(out/'metrics.csv',index=False,encoding='utf-8-sig');pd.concat(predictions,ignore_index=True).to_csv(out/'predictions.csv',index=False,encoding='utf-8-sig');pd.DataFrame(splits).to_csv(out/'time_splits.csv',index=False,encoding='utf-8-sig')
 dump(out/'models.json',exports);dump(out/'parity_examples.json',checks)
 assert sha(out/'protocol_before_training.json')==protocol_sha
 known=data.groupby('horizon').schedule_known.agg(['count','sum']).reset_index().to_dict('records')
 report=dict(protocol_sha256=protocol_sha,versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__),coverage=known,validation_2024=[m for m in metrics if m['period']=='2024_pooled' and m['model']=='direct_quantile'],followup_2025=[m for m in metrics if m['period']=='2025_followup' and m['model']=='direct_quantile'],checks=dict(asof_schedule_cutoffs_passed=True,asof_time_notice_cutoffs_passed=True,purged_train_boundaries_passed=True,saved_model_reload_equal=True,features=46,models=5,untouched_test=False),limitations=protocol['limitations'])
 dump(out/'report.json',report)
 print(json.dumps({'2024':report['validation_2024'],'2025':report['followup_2025']},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
