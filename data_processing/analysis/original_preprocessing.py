"""Daily join, lagged features and train-only transformations."""
from pathlib import Path
import os, json, hashlib, sys
os.environ["OMP_NUM_THREADS"]="1"
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
import pandas as pd
import joblib, sklearn
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
R=Path(__file__).resolve().parent
C=json.loads((R/'protocol.json').read_text(encoding='utf8'))
TEAM=[f'{side}_{team}_games' for side in ('home','away') for team in 'LG 두산 KIA KT NC SSG 롯데 삼성 키움 한화'.split()]
CTX=['rule_day','rule_evening','rule_night','rule_time_uncertainty']
H=['lag_2','lag_7','lag_14','mean_7','mean_28','std_28','same_weekday_mean_4','same_weekday_max_4','same_weekday_mean_8']
G='games_asof_prev22'
Y='night_boardings'
features=[f'weekday_{i}' for i in range(7)]+[f'month_{i}' for i in range(1,13)]+['weekend',G]+TEAM+H+CTX
def read(name,folder='../prep/data'):
    return pd.read_csv(R/folder/(name+'.csv'),parse_dates=['date'])
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def jsonout(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def save(df,path):
    df.to_csv(path,index=False,encoding='utf-8-sig',float_format='%.12g')
def load():
    s=read('kbo_schedule_teams_asof_prev22')
    c=read('kbo_game_context_asof_prev22')
    for frame,key in [(s,'evidence_published_at_kst'),(c,'latest_context_available_kst')]:
        ts=pd.to_datetime(frame[key],format='mixed')
        assert (ts.dropna() <= (frame.date-pd.Timedelta(hours=2))[ts.notna()]).all()
    assert s.schedule_confirmed.eq(1).all() and s.evidence_published_at_kst.notna().all()
    daily=read('jonghap_daily_2023_2025')
    ext=read('actuals_2026_h1')
    for df,cols in [(daily,[f'board_{i}_{i+1}' for i in range(20,24)]),(ext,[f'{i}-{i+1}시간대' for i in range(20,24)])]:
        assert df[cols].notna().all().all() and (df[cols]>=0).all().all()
        np.testing.assert_array_equal(df[cols].sum(axis=1),df[Y])
    base=daily[['date',Y]].merge(s[['date',G]+TEAM],validate='1:1',on='date').merge(c[['date']+CTX],validate='1:1',on='date')
    new=ext[['date',Y]].merge(read('corrected_schedule_features_2026_h1')[['date',G]+TEAM+CTX],validate='1:1',on='date')
    d=pd.concat([base,new],ignore_index=True).sort_values('date').reset_index(drop=True)
    assert d.date.tolist()==list(pd.date_range('2023-01-01','2026-06-30'))
    assert d.notna().all().all()
    for cols in [TEAM[:10],TEAM[10:],CTX[:3]]:
        np.testing.assert_array_equal(d[cols].sum(axis=1),d[G])
    return d
def add_history(d):
    z=d.copy()
    y=z[Y]
    for k in [2,7,14]:
        z[f'lag_{k}']=y.shift(k)
    z['mean_7']=y.shift(2).rolling(7,min_periods=7).mean()
    z['mean_28']=y.shift(2).rolling(28,min_periods=14).mean()
    z['std_28']=y.shift(2).rolling(28,min_periods=14).std(ddof=0)
    same=pd.concat([y.shift(7*k) for k in range(1,9)],axis=1)
    z[H[6]]=same.iloc[:,:4].mean(axis=1)
    z[H[7]]=same.iloc[:,:4].max(axis=1)
    z[H[8]]=same.mean(axis=1)
    return z
def history_check(z):
    # Independent day-by-day recalculation, access through T-2 only.
    y=z[Y].to_numpy(float)
    for i in range(181,len(z)):
        past=y[:i-1]
        w=past[-6::-7][:8]
        expected=[past[-1],past[-6],past[-13],past[-7:].mean(),past[-28:].mean(),past[-28:].std(),w[:4].mean(),w[:4].max(),w.mean()]
        np.testing.assert_allclose(z.loc[i,H].to_numpy(float),expected,atol=1e-6)
    return len(z)-181
def transform(z,st=None):
    train=st is None
    if train:
        st={'fill':np.nanmedian(z[H].to_numpy(float),axis=0)}
    w=z.date.dt.dayofweek.to_numpy()
    arr=[np.eye(7)[w],np.eye(12)[z.date.dt.month.to_numpy()-1]]
    for name,x in [('calendar',np.column_stack([w>=5,z[G].to_numpy(float)])),('teams',z[TEAM].to_numpy(float)),('history',z[H].to_numpy(float)),('start',z[CTX].to_numpy(float))]:
        if name=='history':
            x=np.where(np.isnan(x),st['fill'],x)
        if train:
            sd=x.std(axis=0)
            st[name]=(x.mean(axis=0),np.where(sd>0,sd,1.))
        mu,sd=st[name]
        arr.append((x-mu)/sd)
    x=np.column_stack(arr)
    assert x.shape==(len(z),54) and np.isfinite(x).all()
    return x,st
def fit(tr):
    x,st=transform(tr)
    y=tr[Y].to_numpy(float)
    models={'RF':RandomForestRegressor(**C['RF']),'HGB':HistGradientBoostingRegressor(**C['HGB'])}
    for mod in models.values():
        mod.fit(x,y,sample_weight=np.ones(len(y)))
    models['Calendar']=Ridge(alpha=1.).fit(x[:,:20],y)
    q=tr.groupby(tr.date.dt.dayofweek)[Y].quantile(C['weekday_quantile']).to_dict()
    return dict(models=models,transform=st,threshold=q,train_end=tr.date.max(),features=features,protocol=C)
def predict(bundle,d,role):
    x,_=transform(d,bundle['transform'])
    if role!='학습':
        assert bundle['train_end']<=d.date.min()-pd.Timedelta(days=2)
        assert d[H].notna().all().all()
    a=pd.DataFrame(dict(date=d.date,role=role,train_end=bundle['train_end'],games=d[G],actual=d[Y],threshold=d.date.dt.dayofweek.map(bundle['threshold'])))
    a['surge']=(a.actual>a.threshold).astype(int)
    a['alarm_threshold']=a.threshold*C['alarm_multiplier']
    for name,m in bundle['models'].items():
        a[name]=np.maximum(m.predict(x[:,:20] if name=='Calendar' else x),0)
        alarm=a[name]>a.alarm_threshold
        a[name+'_result']=np.where(alarm,np.where(a.surge,'TP','FP'),np.where(a.surge,'FN','TN'))
    return a
