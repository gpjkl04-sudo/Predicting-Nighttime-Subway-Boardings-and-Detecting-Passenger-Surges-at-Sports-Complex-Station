from experiment import *
O=R/'extension';O.mkdir(exist_ok=True)
def dump(x,n):x.to_csv(O/(n+'.csv'),index=False,encoding='utf-8-sig',float_format='%.12g')
for g,drop in [('K',base.TEAM[:10]),('L',[base.G]),('M',[base.CTX[-1]])]:
 GROUPS[g]=[f for f in GROUPS['B'] if f not in drop]
 INDICES[g]=[base.features.index(f) for f in GROUPS[g]]
df=base.add_history(base.load())
splits=[prepare_split(df,*f) for f in FOLDS]
val=prepare_split(df,'2025-01-01','2025-12-31')
s=pd.read_csv(OUT/'stage2_validation_2025.csv')
rows=[];cv=[];allpred=[];models={}
for name in s.model.unique():
 for g in 'KLM':
  opts=[]
  for cfg in [0,1]:
   z=pd.concat([fit_predict(a,name,g,cfg)[1] for a in splits])
   opts.append(dict(model=name,group=g,cfg=cfg,**score(z)))
  cv+=opts;top=ordered(pd.DataFrame(opts)).iloc[0];cfg=int(top.cfg)
  m,z,_=fit_predict(val,name,g,cfg);models[name,g]=m;allpred.append(z)
  rows.append(dict(model=name,group=g,cfg=cfg,feature_count=len(GROUPS[g]),cv_F1=top.F1,cv_MAE=top.MAE,**score(z)))
  print(name,g,cfg,round(top.F1,4),round(rows[-1]['F1'],4),flush=True)
dump(pd.DataFrame(cv),'cv');dump(pd.concat(allpred),'extra_daily')
tab=ordered(pd.concat([s,pd.DataFrame(rows)],ignore_index=True))
tab['MAE_gain_vs_calendar']=1-tab.MAE/pd.read_csv(OUT/'final_period_metrics.csv').iloc[4].MAE
tab['eligible']=(tab.recall>=.6)&(tab.MAE_gain_vs_calendar>=.05)
dump(tab,'comparison78')
print(tab.head(7).round(4).to_string())
fixed=[];pred=[]
for g in 'ABCDKLM':
 for cfg in [0,1]:
  m,z,_=fit_predict(val,'HGB_Q75',g,cfg)
  fixed.append(dict(group=g,cfg=cfg,**score(z)));pred.append(z)
dump(pd.DataFrame(fixed),'fixed');dump(pd.concat(pred),'fixed_daily')
print(pd.DataFrame(fixed).round(4).to_string())
assert len(tab)==78
joblib.dump(dict(models=models,st=val['st'],q=val['q'],indices=INDICES),O/'extra.joblib',compress=3)
