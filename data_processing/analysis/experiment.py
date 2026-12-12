"""Two-stage model/feature selection; 2026 is read for scoring only after selection.
Run: python experiment.py. All fitting uses 2023-2024 only.
"""
from pathlib import Path
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[key]='1'
import json, hashlib, time, warnings
import numpy as np
import pandas as pd
import joblib, sklearn
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import Ridge, ElasticNet
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import RandomForestRegressor, ExtraTreesRegressor, GradientBoostingRegressor, HistGradientBoostingRegressor
from sklearn.svm import SVR
from sklearn.compose import TransformedTargetRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits
import original_preprocessing as base

R=Path(__file__).resolve().parent
OUT=R/'results'
OUT.mkdir(exist_ok=True)
SEED=42
ALARM=.9
NAMES=['DummyMean','Ridge','ElasticNet','DecisionTree','RandomForest','ExtraTrees','SVR','GBR_MSE','GBR_Q75','HGB_MSE','HGB_Q25','HGB_Q50','HGB_Q75']
CAL=base.features[:20]
KBO=[base.G]+base.TEAM+base.CTX
GROUPS={
 'A':CAL,
 'B':CAL+KBO,
 'C':CAL+base.H,
 'D':CAL+KBO+base.H,
 'E':CAL+[base.G],
 'F':CAL+KBO+['lag_2'],
 'G':CAL+KBO+['same_weekday_mean_4'],
 'H':CAL+KBO+['lag_2','same_weekday_mean_4'],
 'I':CAL+KBO+[h for h in base.H if h!='lag_2'],
 'J':CAL+[base.G]+base.TEAM,
}
LABELS={'A':'달력','B':'달력+KBO','C':'달력+과거 승차 9개','D':'전체: 달력+KBO+과거 9개',
 'E':'달력+경기 수','F':'B+전전날 승차','G':'B+최근 같은 요일 4회 평균','H':'B+과거 핵심 2개','I':'전체에서 전전날만 제외','J':'B에서 시작 시간대 제외'}
# Preserve the original column order, including tie-breaking in tree splits.
GROUPS={g:[f for f in base.features if f in cols] for g,cols in GROUPS.items()}
INDICES={g:[base.features.index(f) for f in fs] for g,fs in GROUPS.items()}
FOLDS=[('2024-01-01','2024-03-31'),('2024-04-01','2024-06-30'),('2024-07-01','2024-09-30'),('2024-10-01','2024-12-30')]

def writejson(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf8')

def save(df,name):
    df.to_csv(OUT/name,index=False,encoding='utf-8-sig',float_format='%.12g')

def make_model(name,cfg):
    if name=='DummyMean': return DummyRegressor(strategy='mean')
    if name=='Ridge': return Ridge(alpha=[1.,100.][cfg])
    if name=='ElasticNet': return ElasticNet(alpha=[10.,100.][cfg],l1_ratio=.5,max_iter=20000,random_state=SEED)
    if name=='DecisionTree': return DecisionTreeRegressor(max_depth=[3,6][cfg],min_samples_leaf=[15,10][cfg],random_state=SEED)
    if name in ['RandomForest','ExtraTrees']:
        cls=RandomForestRegressor if name=='RandomForest' else ExtraTreesRegressor
        return cls(n_estimators=300,max_depth=[6,10][cfg],min_samples_leaf=[5,10][cfg],n_jobs=1,random_state=SEED)
    if name=='SVR':
        return TransformedTargetRegressor(regressor=SVR(C=[1.,10.][cfg],epsilon=.1,kernel='rbf',gamma='scale'),transformer=StandardScaler())
    if name.startswith('GBR'):
        return GradientBoostingRegressor(loss='quantile' if name.endswith('Q75') else 'squared_error',alpha=.75,
            n_estimators=[100,200][cfg],learning_rate=.05,max_depth=[2,3][cfg],min_samples_leaf=15,random_state=SEED)
    quantiles={'HGB_Q25':.25,'HGB_Q50':.5,'HGB_Q75':.75}
    return HistGradientBoostingRegressor(loss='quantile' if name in quantiles else 'squared_error',quantile=quantiles.get(name),
        max_iter=[100,200][cfg],max_leaf_nodes=[7,15][cfg],min_samples_leaf=[20,15][cfg],
        l2_regularization=10,learning_rate=.05,early_stopping=False,random_state=SEED)

def configs(name): return [0] if name=='DummyMean' else [0,1]

def score(z):
    y=z.actual.to_numpy(float);p=z.prediction.to_numpy(float);q=z.threshold.to_numpy(float)
    a=y>q;b=p>ALARM*q
    tp,fp,fn,tn=[int(k.sum()) for k in [a&b,~a&b,a&~b,~a&~b]]
    return dict(days=len(z),surges=tp+fn,TP=tp,FP=fp,FN=fn,TN=tn,
        recall=tp/(tp+fn) if tp+fn else np.nan,precision=tp/(tp+fp) if tp+fp else np.nan,
        F1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,
        MAE=float(np.abs(p-y).mean()),RMSE=float(np.sqrt(((p-y)**2).mean())),
        AP=float(average_precision_score(a,p/q)) if a.any() else np.nan,bias=float((p-y).mean()))

def ordered(df): return df.sort_values(['F1','MAE','model','group','cfg'],ascending=[False,True,True,True,True]).reset_index(drop=True)

def prepare_split(d,start,end):
    tr=d[d.date<=pd.Timestamp(start)-pd.Timedelta(days=2)]
    va=d[d.date.between(start,end)]
    x,st=base.transform(tr);v,_=base.transform(va,st)
    q=tr.groupby(tr.date.dt.dayofweek)[base.Y].quantile(.9).to_dict()
    frame=pd.DataFrame({'date':va.date.to_numpy(),'actual':va[base.Y].to_numpy(),
        'threshold':va.date.dt.dayofweek.map(q).to_numpy(),'games':va[base.G].to_numpy()})
    assert tr.date.max()<=va.date.min()-pd.Timedelta(days=2)
    return dict(x=x,v=v,y=tr[base.Y].to_numpy(),frame=frame,st=st,q=q,train_end=str(tr.date.max().date()),train_days=len(tr))

def fit_predict(split,name,g,cfg):
    m=make_model(name,cfg)
    t=time.perf_counter()
    m.fit(split['x'][:,INDICES[g]],split['y'],sample_weight=np.ones(len(split['y'])))
    z=split['frame'].copy()
    z['prediction']=np.maximum(m.predict(split['v'][:,INDICES[g]]),0.)
    z['alarm']=(z.prediction>ALARM*z.threshold).astype(int)
    z['surge']=(z.actual>z.threshold).astype(int)
    z['model']=name;z['group']=g;z['cfg']=cfg
    return m,z,time.perf_counter()-t

def main():
    started=time.perf_counter()
    # Source merge and transformations use the original, reviewed data preparation.
    raw=base.load();d=base.add_history(raw)
    assert len(d)==1277
    hist_count=base.history_check(d)
    attached=pd.read_csv(R/'attached_03.csv',parse_dates=['날짜'])
    overlap=attached.merge(d,left_on='날짜',right_on='date',validate='1:1')
    np.testing.assert_array_equal(overlap['실제승차인원'],overlap[base.Y])
    np.testing.assert_array_equal(overlap['전날예정경기수'],overlap[base.G])
    for original,new in [('전전날승차인원','lag_2'),('최근같은요일4회평균','same_weekday_mean_4')]:
        mask=overlap[original].notna()
        np.testing.assert_allclose(overlap.loc[mask,original],overlap.loc[mask,new],atol=.01)
    # Alter current/future labels: features on and before that date must be unchanged.
    tampered=raw.copy();tampered.loc[tampered.date>='2025-04-01',base.Y]+=1000000
    alt=base.add_history(tampered)
    pd.testing.assert_frame_equal(d.loc[d.date<='2025-04-02',base.H],alt.loc[alt.date<='2025-04-02',base.H])
    protocol=dict(created_before_fitting=True,seed=SEED,sklearn=sklearn.__version__,target=base.C['target'],
        train_end='2024-12-30',validation='2025-01-01..2025-12-31',evaluation='2026-01-01..2026-06-30',
        folds=FOLDS,groups=GROUPS,group_labels=LABELS,alarm_multiplier=ALARM,surge_quantile=.9,
        stage1='Full group D; tune 2 preset settings per model on four forward 2024 folds. Rank pooled F1 then MAE.',
        shortlist='Top 3 non-dummy variants by F1, best MAE non-dummy, and RF/HGB_MSE/HGB_Q75 comparison controls; deduplicate.',
        stage2='Each shortlisted variant x each of 10 groups; select its setting using 2024 only; train 730 days then compare 2025.',
        final_selection='2025 recall >= .60 and MAE <= .95 * tuned calendar Ridge MAE; maximum F1 then minimum MAE. If none, provisional unconstrained winner.',
        evaluation_policy='Only selected final and predefined baselines scored after final selection. No refit on 2025. No 2026-based selection.',
        model_parameters={n:{str(c):make_model(n,c).get_params(deep=True) for c in configs(n)} for n in NAMES},
        data_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((R/'../prep/data').glob('*.csv'))},
        limitations=['2025 and 2026 have previously been inspected; retrospective follow-up, not fresh independent testing.',
            'Schedule publication and source consistency are inherited assumptions, not reverified online.',
            'Rule-derived start-time bins are estimates; retrospective cancellation column excluded.',
            'Past ridership inputs assume availability by previous day 22:00 and update daily; this is one-day-ahead evaluation.'])
    writejson('protocol_before_fit.json',protocol)
    splits=[prepare_split(d,a,b) for a,b in FOLDS]
    cache={};cvrows=[];foldrows=[];predcv=[]
    def cv(name,g,cfg):
        key=(name,g,cfg)
        if key in cache:return cache[key]
        parts=[];duration=0
        for i,s in enumerate(splits):
            _,z,t=fit_predict(s,name,g,cfg);duration+=t;z['fold']=i+1
            parts.append(z)
            foldrows.append(dict(model=name,group=g,cfg=cfg,fold=i+1,train_end=s['train_end'],train_days=s['train_days'],**score(z)))
        allz=pd.concat(parts,ignore_index=True)
        row=dict(model=name,group=g,cfg=cfg,fit_seconds=duration,**score(allz))
        cache[key]=(row,allz);cvrows.append(row);predcv.append(allz)
        return row,allz
    stage1=[]
    for name in NAMES:
        rows=[cv(name,'D',cfg)[0] for cfg in configs(name)]
        best=ordered(pd.DataFrame(rows)).iloc[0].to_dict();stage1.append(best)
        print('STAGE1',name,'cfg',best['cfg'],'F1',round(best['F1'],4),'MAE',round(best['MAE'],1),flush=True)
    s1=ordered(pd.DataFrame(stage1));non=s1[s1.model!='DummyMean']
    top3=non.head(3).model.tolist();bestmae=non.sort_values('MAE').iloc[0]['model']
    candidates=list(dict.fromkeys(top3+[bestmae,'RandomForest','HGB_MSE','HGB_Q75']))
    reasons={n:[] for n in candidates}
    for n in top3:reasons[n].append('1차 F1 상위 3개')
    reasons[bestmae].append('1차 MAE 최저')
    for n in ['RandomForest','HGB_MSE','HGB_Q75']:reasons[n].append('기존 모델·손실함수 통제 비교')
    s1['selected']=s1.model.isin(candidates);s1['selection_reason']=s1.model.map(lambda n:'; '.join(reasons.get(n,[])) or '이번 설정에서 후순위')
    save(s1,'stage1_screening.csv');writejson('shortlist_before_stage2.json',dict(candidates=candidates,reasons=reasons))
    print('SHORTLIST',candidates,flush=True)
    fixed=prepare_split(d,'2025-01-01','2025-12-31')
    fixedmodels={};s2=[];daily=[]
    for name in candidates:
        for g in GROUPS:
            tab=ordered(pd.DataFrame([cv(name,g,cfg)[0] for cfg in configs(name)]))
            cfg=int(tab.iloc[0]['cfg'])
            m,z,t=fit_predict(fixed,name,g,cfg)
            fixedmodels[(name,g)]=m;daily.append(z)
            row=dict(model=name,group=g,cfg=cfg,feature_count=len(GROUPS[g]),cv_F1=tab.iloc[0]['F1'],cv_MAE=tab.iloc[0]['MAE'],**score(z))
            s2.append(row)
            print('STAGE2',name,g,'cfg',cfg,'F1',round(row['F1'],4),'MAE',round(row['MAE'],1),flush=True)
    # Baseline is selected using training-period CV, not the 2025 or 2026 outcomes.
    ridgecv=ordered(pd.DataFrame([cv('Ridge','A',cfg)[0] for cfg in configs('Ridge')]))
    ridgecfg=int(ridgecv.iloc[0]['cfg']);ridgem,ridgepred,_=fit_predict(fixed,'Ridge','A',ridgecfg)
    ridgemetric=score(ridgepred)
    s2=ordered(pd.DataFrame(s2));s2['MAE_gain_vs_calendar']=1-s2.MAE/ridgemetric['MAE']
    s2['eligible']=(s2.recall>=.6)&(s2.MAE_gain_vs_calendar>=.05)
    eligible=s2[s2.eligible];final=eligible.iloc[0] if len(eligible) else s2.iloc[0]
    name=final['model'];g=final['group'];cfg=int(final['cfg'])
    selected=dict(model=name,group=g,group_label=LABELS[g],cfg=cfg,eligible=bool(final['eligible']),
        features=GROUPS[g],parameters=make_model(name,cfg).get_params(),validation=final.to_dict(),
        training_end=fixed['train_end'],training_days=fixed['train_days'],thresholds=fixed['q'],alarm_multiplier=ALARM,
        selected_before_2026_scoring=True,refitted_with_2025=False)
    save(s2,'stage2_validation_2025.csv');writejson('final_selection_before_2026.json',selected)
    bundle={'model':fixedmodels[(name,g)],'transform':fixed['st'],'feature_indices':INDICES[g],
        'features':GROUPS[g],'thresholds':fixed['q'],'selection':selected}
    joblib.dump(bundle,OUT/'final_model.joblib',compress=3)
    joblib.dump({'models':fixedmodels,'transform':fixed['st'],'feature_indices':INDICES,
        'thresholds':fixed['q'],'settings':s2[['model','group','cfg']].to_dict('records')},
        OUT/'all_candidate_models.joblib',compress=3)
    digest=hashlib.sha256((OUT/'final_selection_before_2026.json').read_bytes()).hexdigest()
    print('FROZEN_FINAL',name,g,cfg,flush=True)
    # Only now score 2026. No candidate ranking on the follow-up data.
    test=d[d.date.dt.year==2026];xt,_=base.transform(test,fixed['st'])
    testframe=pd.DataFrame({'date':test.date.to_numpy(),'actual':test[base.Y].to_numpy(),
        'threshold':test.date.dt.dayofweek.map(fixed['q']).to_numpy(),'games':test[base.G].to_numpy()})
    testframe['prediction']=np.maximum(bundle['model'].predict(xt[:,INDICES[g]]),0)
    testframe['model']=name;testframe['group']=g;testframe['cfg']=cfg
    save(testframe,'final_daily_2026.csv')
    finalval=pd.concat(daily,ignore_index=True).query('model == @name and group == @g').copy()
    save(finalval,'final_daily_2025.csv')
    # Fixed reference: original B-HGB Q75 (200 iterations / 15 leaves / leaf minimum 15).
    refm,refv,_=fit_predict(fixed,'HGB_Q75','B',1)
    reft=testframe.copy();reft['prediction']=np.maximum(refm.predict(xt[:,INDICES['B']]),0)
    reft['model']='Original_HGB_Q75';reft['group']='B';reft['cfg']=1
    rt=testframe.copy();rt['prediction']=np.maximum(ridgem.predict(xt[:,INDICES['A']]),0)
    rt['model']='Calendar_Ridge';rt['group']='A';rt['cfg']=ridgecfg
    historyval=fixed['frame'].copy();historyval['prediction']=d.loc[d.date.dt.year==2025,'same_weekday_mean_4'].to_numpy()
    historytest=testframe.copy();historytest['prediction']=test.same_weekday_mean_4.to_numpy()
    summary=[]
    for period,z in [('2025',finalval),('2026H1',testframe)]:summary.append(dict(period=period,model='Selected_'+name,group=g,**score(z)))
    for lab,v,t in [('Original_B_HGB_Q75',refv,reft),('Calendar_Ridge',ridgepred,rt),('SameWeekday4',historyval,historytest)]:
        for period,z in [('2025',v),('2026H1',t)]:summary.append(dict(period=period,model=lab,group='baseline',**score(z)))
    # Train scores are explicitly diagnostic, not historical forecasts.
    train=d[d.date<='2024-12-30'];xtrain,_=base.transform(train,fixed['st'])
    trp=pd.DataFrame({'date':train.date,'actual':train[base.Y],'threshold':train.date.dt.dayofweek.map(fixed['q']),
        'prediction':np.maximum(bundle['model'].predict(xtrain[:,INDICES[g]]),0)})
    for year,z in trp.groupby(trp.date.dt.year):summary.append(dict(period=str(year)+'_train_only',model='Selected_'+name,group=g,**score(z)))
    # Same-season comparison avoids presenting full-year vs half-year as a time trend.
    summary.append(dict(period='2025H1',model='Selected_'+name,group=g,**score(finalval[finalval.date.dt.month<=6])))
    save(pd.DataFrame(summary),'final_period_metrics.csv')
    save(pd.concat(daily,ignore_index=True),'stage2_daily_2025.csv')
    save(pd.DataFrame(cvrows),'all_cv_configs_2024.csv');save(pd.DataFrame(foldrows),'cv_fold_metrics.csv')
    save(pd.concat(predcv,ignore_index=True),'cv_daily_predictions.csv')
    save(d[['date',base.Y]+[base.G]+base.TEAM+base.CTX+base.H],'merged_daily_features.csv')
    save(pd.DataFrame([{'group':k,'label':LABELS[k],'count':len(v),'features':', '.join(v)} for k,v in GROUPS.items()]),'feature_groups.csv')
    # Paired moving-block bootstrap, descriptive after selection, not a corrected significance test.
    boot=[];rng=np.random.default_rng(SEED)
    for period,a,b in [('2025',finalval,refv),('2026H1',testframe,reft)]:
        n=len(a);deltas=[]
        for rep in range(1000):
            starts=rng.integers(0,n-7+1,size=int(np.ceil(n/7)))
            idx=np.concatenate([np.arange(s,s+7) for s in starts])[:n]
            sa=score(a.iloc[idx]);sb=score(b.iloc[idx]);deltas.append([sa['F1']-sb['F1'],sa['MAE']-sb['MAE']])
        arr=np.array(deltas)
        for j,key in enumerate(['F1','MAE']):
            lo,hi=np.quantile(arr[:,j],[.025,.975]);boot.append(dict(period=period,metric=key,delta=score(a)[key]-score(b)[key],low=lo,high=hi))
    save(pd.DataFrame(boot),'paired_bootstrap_vs_original.csv')
    restored=joblib.load(OUT/'final_model.joblib')
    np.testing.assert_allclose(restored['model'].predict(xt[:,INDICES[g]]),bundle['model'].predict(xt[:,INDICES[g]]),atol=1e-9)
    assert digest==hashlib.sha256((OUT/'final_selection_before_2026.json').read_bytes()).hexdigest()
    assert fixed['train_days']==730 and len(finalval)==365 and len(testframe)==181
    for _,z in pd.concat(daily).groupby(['model','group']):
        np.testing.assert_array_equal(z.date.to_numpy(),fixed['frame'].date.to_numpy())
        np.testing.assert_array_equal(z.actual,fixed['frame'].actual)
        np.testing.assert_array_equal(z.threshold,fixed['frame'].threshold)
    writejson('verification.json',dict(status='passed',source_overlap_days=len(overlap),target_and_schedule_exact_match=True,
        source_history_columns_match=True,history_independently_checked_rows=hist_count,future_target_mutation_invariant=True,
        all_candidate_dates_targets_thresholds_identical=True,model_reload_prediction_match=True,selection_file_unchanged_after_test=True,
        train_days=730,validation_days=365,evaluation_days=181,stage1_variants=len(NAMES),stage1_settings=sum(len(configs(n)) for n in NAMES),
        shortlisted_variants=len(candidates),stage2_combinations=len(s2),cv_configuration_count=len(cvrows),
        training_fits=len(cvrows)*4+len(s2)+2,elapsed_seconds=time.perf_counter()-started))
    print(pd.DataFrame(summary).round(4).to_string(index=False),flush=True)
    print('COMPLETE',round(time.perf_counter()-started,1),'seconds',flush=True)

if __name__=='__main__':
    with threadpool_limits(limits=1):main()
