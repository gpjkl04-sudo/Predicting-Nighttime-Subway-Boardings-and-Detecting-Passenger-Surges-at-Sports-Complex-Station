from experiment import *
O=R/'extension'
a=pd.read_csv(O/'comparison78.csv')
b=joblib.load(O/'extra.joblib')
d=base.add_history(base.load())
v=prepare_split(d,'2025-01-01','2025-12-31')
ex=pd.read_csv(O/'extra_daily.csv')
for (n,g),m in b['models'].items():
 z=ex[(ex.model==n)&(ex.group==g)]
 np.testing.assert_allclose(np.maximum(0,m.predict(v['v'][:,b['indices'][g]])),z.prediction,rtol=0,atol=1e-6)
assert len(a.drop_duplicates(['model','group']))==78
print(a[a.eligible].head(6).round(4).to_string())
winner=a[a.eligible].iloc[0]
(O/'choice.json').write_text(winner.to_json())
old=joblib.load(OUT/'final_model.joblib')
assert winner.group=='M' and winner.model=='HGB_Q75'
t=d[d.date.dt.year==2026]
x,_=base.transform(t,b['st'])
rows=[];daily=[];boot=[]
for yr,X,z in [('2025',v['v'],v['frame'].copy()),('2026H1',x,pd.DataFrame({'date':t.date,'games':t[base.G],'actual':t[base.Y],'threshold':t.date.dt.dayofweek.map(b['q'])}).reset_index(drop=True))]:
 rng=np.random.default_rng(42);N=len(z);ix=(rng.integers(0,N-6,(5000,(N+6)//7,1))+np.arange(7)).reshape(5000,-1)[:,:N]
 for g in 'BMKL':
  m=old['model'] if g=='B' else b['models']['HGB_Q75',g]
  z[g]=np.maximum(0,m.predict(X[:,b['indices'][g]]))
  z['prediction']=z[g]
  rows.append(dict(period=yr,group=g,**score(z)))
  A=(z.actual>z.threshold).values[ix];P=(z[g]>.9*z.threshold).values[ix]
  F=2*(A&P).sum(1)/np.maximum(1,A.sum(1)+P.sum(1))
  E=abs(z[g]-z.actual).values[ix].mean(1)
  if g=='B':
   f,e=F,E
   np.testing.assert_allclose(z.B,pd.read_csv(OUT/('final_daily_'+yr[:4]+'.csv')).prediction,atol=1e-6)
  else: boot.append([yr,g,*np.quantile(F-f,[.025,.975]),*np.quantile(E-e,[.025,.975])])
 daily.append(z.drop(columns='prediction'))
for nm,frame in [('periods',pd.DataFrame(rows)),('daily',pd.concat(daily)),('bootstrap',pd.DataFrame(boot,columns=['period','vs_B','f_low','f_high','mae_low','mae_high']))]:
 print(frame.round(4).to_string(index=False) if nm!='daily' else len(frame));frame.to_csv(O/(nm+'.csv'),index=False)
