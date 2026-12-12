"""D+1 RF and HGB retrospective experiment. Run python compare.py [output_dir]."""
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
def read(name,folder='input'):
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
def metrics(z,m,k):
    a=z.surge.to_numpy(bool)
    b=(z[m]>z.threshold*k).to_numpy()
    tp,fp,fn,tn=[int(v.sum()) for v in [a&b,~a&b,a&~b,~a&~b]]
    assert tp+fp+fn+tn==len(z)
    e=z[m]-z.actual
    return dict(model=m,multiplier=k,days=len(z),surges=tp+fn,alerts=tp+fp,TP=tp,FP=fp,FN=fn,TN=tn,
        recall_pct=100*tp/(tp+fn),precision_pct=100*tp/(tp+fp) if tp+fp else np.nan,F1_pct=200*tp/(2*tp+fp+fn),
        FP_per_100_days=100*fp/len(z),MAE=abs(e).mean(),RMSE=np.sqrt((e**2).mean()),bias=e.mean(),
        MAE_gain_vs_calendar_pct=100*(1-abs(e).mean()/abs(z.Calendar-z.actual).mean()))
def summarize(z,period):
    return [dict(period=period,**metrics(z,m,k)) for k in (C['alarm_multiplier'],C['sensitivity_multiplier']) for m in ('RF','HGB','Calendar')]
def main(out):
    out.mkdir(exist_ok=True,parents=True)
    for line in (R/'inputs.sha256').read_text().splitlines():
        digest,name=line.split()
        assert sha(R/name)==digest
    d=add_history(load())
    checks=history_check(d)
    train=d[d.date<=C['train_end']]
    assert len(train)==730
    b=fit(train)
    path=out/'models.joblib'
    joblib.dump(b,path,compress=3)
    digest=sha(path)
    restored=joblib.load(path)
    trainpred=predict(restored,train,'학습')
    val=predict(restored,d[d.date.dt.year==2025],'검증')
    pd.testing.assert_frame_equal(val,predict(b,d[d.date.dt.year==2025],'검증'))
    rows=summarize(val,'2025 검증')
    eligible=[a for a in rows if a['model']!='Calendar' and a['multiplier']==C['alarm_multiplier'] and a['recall_pct']>=60 and a['MAE_gain_vs_calendar_pct']>=5]
    best=sorted(eligible,key=lambda r:(-r['F1_pct'],r['MAE']))[0]['model'] if eligible else '보류'
    jsonout(out/'selection_2025.json',dict(rule=C['selection'],selected=best,model_sha256=digest,eligible=eligible))
    test=predict(restored,d[d.date.dt.year==2026],'잠정 평가')
    assert sha(path)==digest
    assert len(val)==365 and len(test)==181
    core=pd.concat([trainpred,val,test])
    save(core,out/'daily_fixed.csv')
    rows+=summarize(test,'2026 상반기 잠정')
    rows+=summarize(val[val.date.dt.month<=6],'2025 상반기 비교')
    rows+=summarize(trainpred,'2023~24 학습 전체')
    for yr,df in trainpred.groupby(trainpred.date.dt.year):
        rows+=summarize(df,f'{yr} 학습')
    folds=[]
    for start,end in [('2023-07-01','2023-09-30'),('2023-10-01','2023-12-31'),('2024-01-01','2024-06-30'),('2024-07-01','2024-12-30')]:
        tr=d[d.date<=pd.Timestamp(start)-pd.Timedelta(days=2)]
        va=d[d.date.between(start,end)]
        folds.append(predict(fit(tr),va,'시계열 검증'))
    cv=pd.concat(folds)
    save(cv,out/'daily_rolling.csv')
    for year,df in cv.groupby(cv.date.dt.year):
        rows+=summarize(df,'2023 하반기 시계열 검증' if year==2023 else '2024 시계열 검증')
    parity={}
    for z,ref in [(cv[cv.date.dt.year==2024],'validation_predictions_2024'),(val,'followup_predictions_2025'),(test,'corrected_predictions_2026_h1')]:
        old=read(ref,'reference')
        for c in ('date','actual','threshold'):
            np.testing.assert_array_equal(old[c].to_numpy(),z[c].to_numpy()) if c!='threshold' else np.testing.assert_allclose(old[c],z[c])
        parity[ref]=float(abs(z.HGB.to_numpy()-old.prediction.to_numpy()).max())
        np.testing.assert_allclose(z.HGB,old.prediction,rtol=0,atol=1e-6)
    tab=pd.DataFrame(rows)
    save(tab,out/'metrics.csv')
    main=tab[tab.multiplier==C['alarm_multiplier']].copy()
    print(main.round(3).to_string(index=False))
    print('selected',best,'parity',parity)
    jsonout(out/'checks.json',dict(days=len(d),training_days=len(train),first_forecast_gap_days=2,
        weekday_threshold=b['threshold'],verified_history_rows=checks,history_columns=len(H),
        calendar_and_team_history_context_features=len(features),refit_in_2025_or_2026=False,
        sklearn=sklearn.__version__,reload_parity=True,hgb_max_abs_difference=parity,
        alarm_multiplier=C['alarm_multiplier'],availability_proven=False,independent_test=False))
    main.columns=['구간','모델','경보배율','일수','실제급증','경보','포착','오경보','놓침','정상판단','재현율(%)','정밀도(%)','F1(%)','100일당 오경보','MAE(명)','RMSE(명)','평균 예측-실측(명)','달력 대비 MAE 개선(%)']
    main['모델']=main['모델'].replace({'Calendar':'달력 기준선','RF':'랜덤포레스트','HGB':'부스팅(75분위)'})
    save(main.round(2),out/'연도별_모델비교.csv')
if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else R/'output')
