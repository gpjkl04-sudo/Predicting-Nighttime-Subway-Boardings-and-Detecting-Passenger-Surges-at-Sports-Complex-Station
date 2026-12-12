from train import *
import os
os.chdir(ROOT)
d=lib.add_history(lib.load());lib.history_check(d)
cases={k:v+lib.H for k,v in cases.items() if k not in ('전체','KBO 전체 제외')}
cases['D']=[]
splits[:0]=[('2023-07-01','2023-09-30'),('2023-10-01','2023-12-31')]
cases.update({'C':[G]+lib.TEAM+lib.CTX,'A':[G]+lib.TEAM+lib.CTX+lib.H,'B':lib.H})
cases['M0']=lib.H+['rule_time_uncertainty']
groups={'KBO': [G]+lib.TEAM+lib.CTX[:3],'팀':lib.TEAM,'시각':lib.CTX[:3],'요일':lib.features[:7]+['weekend'],'월':lib.features[7:19]}
def calc(z,p):
 a=z.actual.values>z.threshold.values;b=p>z.threshold.values*.9
 t=(a&b).sum();f=(~a&b).sum();n=(a&~b).sum()
 return dict(days=len(a),TP=t,FP=f,FN=n,R=t/(t+n) if t+n else np.nan,P=t/(t+f) if t+f else np.nan,F1=2*t/(2*t+f+n) if t+f+n else np.nan,MAE=np.abs(z.actual.values-p).mean())
def one(pair):
 start,end=pair
 tr=d[d.date<=pd.Timestamp(start)-pd.Timedelta(days=2)]
 te=d[d.date.between(start,end)].copy().reset_index(drop=True)
 x,st=lib.transform(tr);v,_=lib.transform(te,st);y=tr[lib.Y].values.astype(float)
 z=te[['date',G,lib.Y]+lib.CTX].rename(columns={G:'games',lib.Y:'actual'}).copy()
 z['threshold']=te.date.dt.dayofweek.map(tr.groupby(tr.date.dt.dayofweek)[lib.Y].quantile(.90))
 z['시작']=np.select([z.games==0,z.games>1,z.rule_day>0,z.rule_evening>0],['없음','복수','17시 전','17시대'],'18시 이후')
 z['전주']=te.lag_7;z['4주']=te.same_weekday_mean_4
 z['Ridge']=np.maximum(lib.Ridge(alpha=1.).fit(x[:,:20],y).predict(v[:,:20]),0)
 for name,omit in cases.items():
  ix=[i for i,f in enumerate(lib.features) if f not in omit]
  params=dict(lib.C['HGB'])
  if name=='M0':
   params.update(max_iter=100,max_leaf_nodes=7,min_samples_leaf=20)
  model=HistGradientBoostingRegressor(**params).fit(x[:,ix],y,sample_weight=np.ones(len(y)))
  z[name]=np.maximum(model.predict(v[:,ix]),0)
  if name=='B':
   z['B_RF']=lib.RandomForestRegressor(**lib.C['RF']).fit(x[:,ix],y,sample_weight=np.ones(len(y))).predict(v[:,ix])
  if name=='M0':
   m=model;vx=v[:,ix];cols=[lib.features[i] for i in ix]
   assert len(cols)==44 and cols==lib.features[:41]+lib.CTX[:3]
   if start=='2025-01-01':
    import joblib
    joblib.dump(dict(model=m,features=cols,threshold=tr.groupby(tr.date.dt.dayofweek)[lib.Y].quantile(.9).tolist(),transform={k:st[k] for k in ('calendar','teams','start')}),ROOT/'M0.joblib')
 z.rename(columns={'전체':'D','KBO 전체 제외':'C'},inplace=True)
 ref=lib.read('daily_rolling' if start<'2025' else 'daily_fixed','output').set_index('date').loc[z.date]
 for col,k in [('D','HGB'),('threshold','threshold'),('Ridge','Calendar')]:np.testing.assert_allclose(z[col],ref[k],atol=1e-6,rtol=0)
 z['RF']=ref.RF.values
 for yr,t in z.groupby(z.date.dt.year):
  w=vx[t.index];rng=np.random.default_rng(42+int(start.replace('-',''))+yr)
  for g,names in groups.items():
   ix=[cols.index(f) for f in names]
   for mode in ['무작위','순환','조건부']:
    if mode=='조건부' and g not in ['KBO','팀','시각','이력']:continue
    keys=[t.date.dt.month]+([t.games] if g in ['팀','시각'] else [t.date.dt.dayofweek] if g=='이력' else [])
    blocks=list(t.groupby(keys).indices.values());arr=[]
    for j in range(30):
     idx=np.arange(len(t))
     if mode=='무작위':rng.shuffle(idx)
     elif mode=='순환':idx=np.roll(idx,rng.integers(1,len(t)))
     else:
      for block in blocks:idx[block]=rng.permutation(block)
     u=w.copy();u[:,ix]=w[idx][:,ix];arr.append(u)
    z.loc[t.index,[f'{mode}_{g}_{j}' for j in range(30)]]=np.maximum(0,m.predict(np.vstack(arr))).reshape(30,-1).T
 return z
if __name__=='__main__':
 import warnings
 warnings.simplefilter('ignore',pd.errors.PerformanceWarning)
 with ProcessPoolExecutor(3) as pool:z=pd.concat(pool.map(one,splits),ignore_index=True)
 names=list(z.columns[z.columns.get_loc('전주'):z.columns.get_loc('RF')+1]);ms=[];ps=[];ss=[]
 for yr,t in z.groupby(z.date.dt.year):
  for n in names:ms.append(dict(year=yr,model=n,**calc(t,t[n].values)))
  base=calc(t,t.M0.values)
  for k in t.columns[t.columns.get_loc('RF')+1:]:
   mode,g,j=k.split('_');r=calc(t,t[k].values)
   ps.append([yr,mode,g,j,r['MAE']-base['MAE'],base['F1']-r['F1']])
  for n,a in t.groupby('시작'):ss.append(dict(year=yr,group=n,**calc(a,a.M0.values)))
 p=pd.DataFrame(ps,columns=['year','mode','group','repeat','MAE_inc','F1_drop'])
 for name,df in [('metrics',pd.DataFrame(ms)),('time',pd.DataFrame(ss)),('perm_raw',p),('perm',p.groupby(['year','mode','group']).agg(avg=('MAE_inc','mean'),sd=('MAE_inc','std'),drop=('F1_drop','mean'),fsd=('F1_drop','std'),n=('repeat','size')).reset_index()),('daily',z.loc[:,:'RF'])]:lib.save(df,ROOT/'out'/(name+'.csv'))
