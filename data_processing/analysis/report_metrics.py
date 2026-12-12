from experiment import *
D=base.add_history(base.load())
O=R/'extension'
tr=D.iloc[:730].copy()
h=base.read('jonghap_daily_2023_2025').iloc[:730]
tr=tr.merge(h[['date']+list(h.columns[1:5])],validate='1:1')
tr['time']=np.select([tr[base.G]==0,tr[base.G]>1,tr.rule_day==1,tr.rule_evening==1],['none','double','early','evening'],'night')
for name,key in [('game',tr[base.G]>0),('time','time'),('month',tr.date.dt.month),('weekday',tr.date.dt.dayofweek)]:
 z=tr.groupby(key)[base.Y].agg(['size','mean','median']);print(name,z.round(1));z.to_csv(O/(name+'.csv'))
hr=tr.groupby(tr[base.G]>0)[list(h.columns[1:5])].mean();print(hr);hr.to_csv(O/'hour.csv')
z=pd.read_csv(O/'controlled_daily.csv',parse_dates=['date']).merge(D,on='date',validate='1:1')
z['type']=np.select([z[base.G]==0,z[base.G]>1,z.rule_day==1,z.rule_evening==1],['none','double','early','evening'],'night')
z['games']=z[base.G]
m=joblib.load(O/'M0.joblib');x,_=base.transform(z,m['transform']);X=x[:,m['feature_indices']]
pred=lambda a:np.maximum(0,m['model'].predict(a))
np.testing.assert_allclose(pred(X),z.M0,atol=1e-6)
z['prediction']=z.M0
z['result']=np.where(z.actual>z.threshold,np.where(z.M0>.9*z.threshold,'TP','FN'),np.where(z.M0>.9*z.threshold,'FP','TN'))
z[['date','actual','games','threshold','type','B0','B1','K0','M0','result']].to_csv(O/'report_daily.csv',index=False)
rows=[]
for (y,key),g in z.groupby([z.date.dt.year,'type']):
 rows.append(dict(year=y,category=key,**score(g)))
print(pd.DataFrame(rows)[['year','category','days','TP','FP','FN','MAE']]);pd.DataFrame(rows).to_csv(O/'errors_M0.csv',index=False)
rng=np.random.default_rng(42);perm=[]
for year,a in z.groupby(z.date.dt.year):
 X1=X[a.index];a=a.reset_index(drop=True);ref=score(a)
 for label,cols in [('KBO',range(20,44)),('Teams',range(21,41)),('Time',range(41,44))]:
  groups=a.groupby([a.date.dt.month]+([] if label=='KBO' else [a.games])).indices
  for i in range(30):
   xp=X1.copy()
   for ids in groups.values():xp[np.ix_(ids,cols)]=X1[np.ix_(rng.permutation(ids),cols)]
   sc=score(a.assign(prediction=pred(xp)))
   perm.append([year,label,i,sc['MAE']-ref['MAE'],ref['F1']-sc['F1']])
p=pd.DataFrame(perm,columns=['year','group','iteration','MAE_delta','F1_drop']);p.to_csv(O/'permutation_M0.csv',index=False);print(p.groupby(['year','group'])[['MAE_delta','F1_drop']].mean())
print(m['features'])
print(base.read('kbo_schedule_teams_asof_prev22').groupby(lambda i:i//366).evidence_url.first().to_list())
