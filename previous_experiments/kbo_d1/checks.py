"""Audit outputs with date-level comparisons. Cancellation flags used only after prediction."""
import sys
from pathlib import Path
import pandas as pd, numpy as np
R=Path(__file__).resolve().parent
o=Path(sys.argv[1]) if len(sys.argv)>1 else R/'output'
z=pd.read_csv(o/'predictions.csv',parse_dates=['date'])
t=pd.read_csv(o/'KBO_변수실험.csv')
labels=['2024','2025','2026 상반기']
c=pd.read_csv(R/'posthoc_only.csv')
a=pd.read_csv(R/'base/input/corrected_schedule_features_2026_h1.csv')
cid=set(c.loc[c.cancellation_stage.isin(['before_start_on_game_day','started_then_no_game']),'date']) | set(a.loc[a.actual_cancellations_analysis_only>0,'date'])
z['취소기록']=z.date.dt.strftime('%Y-%m-%d').isin(cid)
z['시간대']=np.select([z.games==0,z.rule_day==z.games,z.rule_evening==z.games,z.rule_night==z.games],['경기 없음','17시 이전','17시대','18시 이후'],default='여러 시간대')
z['기존경보']=z['전체']>.90*z.threshold
z['주말안경보']=z['전체']>np.where(z.date.dt.weekday>=5,z.threshold,z.threshold*.90)
z['급증']=z.actual>z.threshold
z['기존오경보']=z.기존경보&~z.급증
z['주말안오경보']=z.주말안경보&~z.급증
z['해제']=z.기존경보&~z.주말안경보
z['추가놓침']=z.해제&z.급증
z['해소오경보']=z.해제&~z.급증
z['취소동반오경보']=z.기존오경보&z.취소기록
z['취소동반해소']=z.해소오경보&z.취소기록
z['주말']=z.date.dt.weekday>=5
z['기간']=z.date.dt.year.map(dict(zip([2024,2025,2026],labels)))
z['새경보기준']=np.where(z.주말,z.threshold,z.threshold*.9)
z['기존경보기준']=z.threshold*.9
z['일수']=1
cols=['일수','급증','기존경보','기존오경보','취소동반오경보','주말안오경보','해소오경보','취소동반해소','추가놓침']
for key in ['시간대','주말']:
    tab=z.groupby(['기간',key])[cols].sum()
    print(tab.to_string())
    tab.to_csv(o/('오류점검_'+key+'.csv'),encoding='utf-8-sig')
print(z[z.해제][['date','actual','전체','취소기록','급증']])
z.loc[z.해제,['date','home','away','시간대','actual','전체','threshold','기존경보기준','새경보기준','취소기록','추가놓침','해소오경보']].to_csv(o/'주말안_변경사례.csv',index=False,encoding='utf-8-sig')
assert not (z.주말안경보&~z.기존경보).any()
for i,r in t.iterrows():
    d=z[z.기간==r.기간] if r.기간 in labels else z[z.date.between('2025-01-01','2025-06-30')]
    pred=d[r.변수구성]
    flag=pred>0.9*d.threshold
    assert int((flag&d.급증).sum())==r.포착 and int((flag&~d.급증).sum())==r.오경보
    assert int((~flag&d.급증).sum())==r.놓침 and int((~flag&~d.급증).sum())==r.정상판정
    assert abs(np.mean(abs(d.actual-pred))-r.MAE)<1e-5
print('Verified',len(t),'feature-set results')
