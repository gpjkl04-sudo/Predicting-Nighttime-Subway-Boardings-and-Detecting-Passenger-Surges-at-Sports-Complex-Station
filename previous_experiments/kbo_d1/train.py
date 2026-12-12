from base import compare as lib
import sys,json,hashlib
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parent
G=lib.G
cases={
'전체':[], 'KBO 전체 제외':[G]+lib.TEAM+lib.CTX,
'경기 수만':lib.TEAM+lib.CTX,
'경기 수와 시간대':lib.TEAM+[lib.CTX[3]],
'팀 전체 제외':lib.TEAM,
'시각 관련 전체 제외':lib.CTX,
'시간대 3개 제외':lib.CTX[:3],
'시각 추정 표시 제외':[lib.CTX[3]],
'홈팀 제외':lib.TEAM[:10],
'원정팀 제외':lib.TEAM[10:],
'경기 수 제외':[G],
'경기 수와 홈팀':lib.TEAM[10:]+lib.CTX,
'경기 수와 원정팀':lib.TEAM[:10]+lib.CTX,
}
splits=[('2024-01-01','2024-06-30'),('2024-07-01','2024-12-30'),('2025-01-01','2026-06-30')]
def build(task):
    start,end=task
    d=lib.add_history(lib.load())
    tr=d[d.date<=pd.Timestamp(start)-pd.Timedelta(days=2)]
    te=d[d.date.between(start,end)].copy()
    assert tr.date.max()==te.date.min()-pd.Timedelta(days=2)
    assert te[lib.H].notna().all().all()
    xt,st=lib.transform(tr)
    xv,_=lib.transform(te,st)
    y=tr[lib.Y].to_numpy(float)
    z=te[['date',G,lib.Y]+lib.CTX].rename(columns={G:'games',lib.Y:'actual'}).copy()
    z['threshold']=te.date.dt.dayofweek.map(tr.groupby(tr.date.dt.dayofweek)[lib.Y].quantile(.90))
    z['train_end']=tr.date.max()
    z['home']=te[lib.TEAM[:10]].idxmax(axis=1).str.split('_').str[1].where(te[G]>0,'없음')
    z['away']=te[lib.TEAM[10:]].idxmax(axis=1).str.split('_').str[1].where(te[G]>0,'없음')
    for case,omit in cases.items():
        keep=[i for i,f in enumerate(lib.features) if f not in omit]
        assert len(keep)==54-len(omit)
        model=HistGradientBoostingRegressor(**lib.C['HGB'])
        model.fit(xt[:,keep],y,sample_weight=np.ones(len(y)))
        z[case]=np.maximum(model.predict(xv[:,keep]),0.)
    return z
def main(out):
    out.mkdir(parents=True,exist_ok=True)
    for fn in [ROOT/'plan.sha256',lib.R/'inputs.sha256']:
        for line in fn.read_text().splitlines():
            h,n=line.split()
            assert lib.sha(fn.parent/n)==h
    history_checks=lib.history_check(lib.add_history(lib.load()))
    with ProcessPoolExecutor(max_workers=3) as pool:
        z=pd.concat(pool.map(build,splits)).reset_index(drop=True)
    ref=pd.concat([lib.read('daily_rolling','output').query("date>='2024-01-01'"),lib.read('daily_fixed','output').query("date>='2025-01-01'")],ignore_index=True)
    assert len(z)==len(ref)==911
    for c in ['date','train_end','actual','games']:
        np.testing.assert_array_equal(z[c].astype(str), ref[c].astype(str))
    np.testing.assert_allclose(z.threshold,ref.threshold,atol=1e-6,rtol=0)
    np.testing.assert_allclose(z['전체'],ref.HGB,atol=1e-6,rtol=0)
    assert np.array_equal(z['전체']>z.threshold*.9,ref.HGB_result.isin(['TP','FP']))
    z.to_csv(out/'predictions.csv',index=False,encoding='utf-8-sig')
    lib.jsonout(out/'audit.json',dict(history_days_checked=history_checks,forecast_rows=len(z),num_fits=len(cases)*len(splits),baseline_parity_max_abs=float(abs(z['전체']-ref.HGB).max()),omitted_columns=cases,plan_sha256=lib.sha(ROOT/'plan.json'),scikit_learn=lib.sklearn.__version__,release_timing_verified=False))
    print('Verified',len(z),'predictions')
if __name__=='__main__':main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'output')
