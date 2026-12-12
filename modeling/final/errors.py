from train import *
import os
os.chdir(ROOT)
d=pd.read_csv('out/daily.csv');d=d[d.date>='2025'].copy()
a=d.actual>d.threshold
for k in ('M0','D'):
 b=d[k]>.9*d.threshold
 d[k+'판정']=np.select([a&b,~a&b,a&~b],['포착','오경보','놓침'],'정상')
d['경보선']=d.threshold*.9
d['실제-기준']=d.actual-d.threshold
d['예측-경보선']=d.M0-d.경보선
d['절대오차']=abs(d.M0-d.actual)
d['요일']=pd.to_datetime(d.date).dt.weekday.map(dict(enumerate('월화수목금토일')))
d['1배판정']=np.where(d.M0>d.threshold,'경보','미경보')
d=d.merge(pd.read_csv('posthoc_only.csv')[['date','cancellation_stage']],how='left',on='date')
d['취소기록']=d.cancellation_stage.map({'before_start_on_game_day':'당일 취소 기록','no_cancellation_record':'취소 기록 없음','cancelled_before_forecast_cutoff':'사전 취소'}).fillna('미확인')
d=d[['date','요일','시작','games','actual','M0','threshold','경보선','실제-기준','예측-경보선','절대오차','M0판정','D','D판정','1배판정','취소기록']].rename(columns={'date':'날짜','games':'예정경기수','actual':'실제','threshold':'급증기준'})
lib.save(d,ROOT/'out/전체판정.csv')
e=d[d.M0판정.isin(['오경보','놓침'])]
assert len(e)==54
lib.save(e,ROOT/'out/오경보와_놓침_54일.csv')
