from experiment import *
O=R/'extension'
b=joblib.load(O/'extra.joblib')
z=pd.read_csv(O/'daily.csv')
d=base.add_history(base.load())
v=prepare_split(d,'2025-01-01','2025-12-31')
x,_=base.transform(d[d.date>= '2025-01-01'],b['st'])
for g in 'BKM':
 for cfg in [0,1]:
  m=make_model('HGB_Q75',cfg)
  m.fit(v['x'][:,b['indices'][g]],v['y'],sample_weight=np.ones(730))
  p=np.maximum(0,m.predict(x[:,b['indices'][g]]))
  z[g+str(cfg)]=p
  if g=='M' and cfg==0:
   joblib.dump(dict(model=m,features=[base.features[i] for i in b['indices'][g]],feature_indices=b['indices'][g],transform=b['st'],thresholds=b['q'],alarm_multiplier=.9),O/'M0.joblib',compress=3)
  if (g=='B')==bool(cfg):np.testing.assert_allclose(z[g],p,atol=1e-6)
print('B0 M0 diff',abs(z.B0-z.M0).groupby(z.date.str[:4]).max())
print('changes',z.assign(result=np.select([z.actual>z.threshold],['surge'],'normal')).groupby([z.date.str[:4],'result',z.B>.9*z.threshold,z.M>.9*z.threshold]).size())
z.to_csv(O/'controlled_daily.csv',index=False)
