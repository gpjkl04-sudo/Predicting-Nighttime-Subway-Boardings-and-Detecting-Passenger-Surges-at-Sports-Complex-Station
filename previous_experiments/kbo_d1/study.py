from train import cases, ROOT, lib
import sys,json
from pathlib import Path
import pandas as pd,numpy as np
from sklearn.metrics import confusion_matrix
P=json.loads((ROOT/'plan.json').read_text())
base='기존 0.90'
def stats(d,flag,p=None):
    a=(d.actual>d.threshold).to_numpy()
    b=np.asarray(flag,dtype=bool)
    tp,fp,fn,tn=[int(t.sum()) for t in [a&b,~a&b,a&~b,~a&~b]]
    assert len(a)==tp+fp+fn+tn
    r=dict(일수=len(d),급증=tp+fn,경보=tp+fp,포착=tp,오경보=fp,놓침=fn,정상판정=tn,재현율=100*tp/(tp+fn) if tp+fn else np.nan,정밀도=100*tp/(tp+fp) if tp+fp else np.nan,F1=200*tp/(2*tp+fp+fn) if tp+fp+fn else np.nan)
    if p is not None:r['MAE']=abs(d.actual-p).mean()
    return r
def flags(d):
    p=d['전체']; t=d.threshold
    weekend=d.date.dt.dayofweek>=5
    masks=[np.ones(len(d),dtype=bool),d.games==0,d.games>0,(d.games>0)&(d.rule_night==0),d.rule_night>0,weekend,~weekend]
    b=p>t*.9
    yield base,b,0,90
    for i,(g,mask) in enumerate(zip(P['changes'],masks)):
        for n in P['grid_percent']:
            yield f'{g} {n/100:.2f}',b&(~mask|(p>t*(n/100))),1 if not i else 2,n
    for n in (95,100):
        yield f'보조 확인 {n/100:.2f}',b&((p>t*(n/100))|(d['팀 전체 제외']>t*.9)),3,n
def select(dev,limit):
    pool=[]
    for k,(a,b) in dev.items():
        if not all(r['추가놓침']<=limit and r['재현율']>=60 and r['오경보감소']>=0 for r in (a,b)):continue
        if b['오경보감소']<=0:continue
        pool.append((b['오경보'],a['오경보'],a['추가놓침']+b['추가놓침'],a['복잡도'],a['배율퍼센트'],k))
    return min(pool)[-1] if pool else base
def evaluate(d,name):
    result={}
    start=stats(d,d['전체']>d.threshold*.9)
    for key,flag,complexity,k in flags(d):
        r=stats(d,flag)
        assert r['놓침']>=start['놓침'] and r['오경보']<=start['오경보']
        result[key]=dict(기간=name,규칙=key,**r,추가놓침=r['놓침']-start['놓침'],오경보감소=start['오경보']-r['오경보'],복잡도=complexity,배율퍼센트=k)
    return result
def save(rows,name):
    pd.DataFrame(rows).round(5).to_csv(out/(name+'.csv'),encoding='utf-8-sig',index=False)
def paired(d,period):
    rng=np.random.default_rng(42)
    n=len(d)
    ids=((rng.integers(n,size=(3000,(n+6)//7,1))+np.arange(7))%n).reshape(3000,-1)[:,:n]
    baseline=stats(d,d['전체']>.9*d.threshold,d['전체'])
    for k,excl in cases.items():
        r=stats(d,d[k]>.9*d.threshold,d[k])
        gap=(abs(d.actual-d[k])-abs(d.actual-d['전체'])).to_numpy()
        low,high=np.quantile(gap[ids].mean(axis=1),[.025,.975])
        yield dict(기간=period,변수구성=k,변수개수=54-len(excl),**r,전체대비_MAE증가=gap.mean(),하한=low,상한=high,전체대비_재현율하락=baseline['재현율']-r['재현율'],전체대비_오경보증가=r['오경보']-baseline['오경보'])
def match(d,name):
    rows=[]
    for (month,dow),v in d.groupby([d.date.dt.month,d.date.dt.dayofweek]):
        g=v[v.games>0];no=v[v.games==0]
        if len(g)*len(no)==0:continue
        rows.append(dict(기간=name,월=month,요일='월화수목금토일'[dow],경기일=len(g),비경기일=len(no),경기일평균=g.actual.mean(),비경기일평균=no.actual.mean(),차이=g.actual.mean()-no.actual.mean(),급증률차이=100*((g.actual>g.threshold).mean()-(no.actual>no.threshold).mean())))
    m=pd.DataFrame(rows)
    summary=dict(기간=name,비교그룹=len(m),경기일=m.경기일.sum(),비경기일=m.비경기일.sum(),그룹별평균차이=m.차이.mean(),중앙값=m.차이.median(),차이양수=(m.차이>0).sum(),평균급증률차이=m.급증률차이.mean())
    return rows,summary
def main():
    audit=json.loads((out/'audit.json').read_text())
    assert lib.sha(ROOT/'plan.json')==audit['plan_sha256']
    z=pd.read_csv(out/'predictions.csv',parse_dates=['date'])
    groups={k:v for k,v in z.groupby(z.date.dt.year)}
    assert list(map(len,groups.values()))==[365,365,181]
    evals={k:evaluate(groups[k],str(k)) for k in (2024,2025)}
    dev={key:(r,evals[2025][key]) for key,r in evals[2024].items()}
    chosen={'추가 놓침 0건':select(dev,0),'추가 놓침 1건 이내':select(dev,1)}
    lib.jsonout(out/'selection.json',dict(기존=base,**chosen,후보수=len(dev)-1,사용연도=[2024,2025],계획=audit['plan_sha256']))
    digest=lib.sha(out/'selection.json')
    print(chosen)
    evals[2026]=evaluate(groups[2026],'2026 상반기')
    evals['2025 상반기']=evaluate(groups[2025][groups[2025].date.dt.month<=6],'2025 상반기')
    save([r for v in evals.values() for r in v.values()],'경보_전체후보')
    chosen_rules=list(dict.fromkeys([base,*chosen.values(),'전체 0.95','전체 1.00']))
    mainrows=[v[key] for v in evals.values() for key in chosen_rules]
    save(mainrows,'경보_주요결과')
    print(pd.DataFrame(mainrows).round(2).to_string(index=False))
    detail=[]; ab=[]; changes=[]; counts=[]; matched=[]; summary=[]
    for k,d in groups.items():
        label='2026 상반기' if k==2026 else str(k)
        ab.extend(paired(d,label))
        m,ms=match(d,label)
        matched+=m;summary.append(ms)
        for key,flag,_,_ in flags(d):
            if key not in chosen_rules:continue
            a=d.actual>d.threshold
            tn,fp,fn,tp=confusion_matrix(a,flag,labels=[False,True]).ravel()
            r=evals[k][key]
            assert [tn,fp,fn,tp]==[r[t] for t in ['정상판정','오경보','놓침','포착']]
            q=d[['date','games','home','away','actual','전체','threshold','rule_day','rule_evening','rule_night']].copy()
            q['규칙']=key
            q['판정']=np.select([a&flag,~a&flag,a&~flag],['포착','오경보','놓침'],default='정상')
            q['기존경보해제']=(d['전체']>d.threshold*.9)&~flag
            detail.append(q)
            if key in chosen.values():changes.append(q[q['기존경보해제']])
        for name,mask in [('경기 없음',d.games==0),('경기 있음',d.games>0),('17시 전만',(d.games>0)&(d.rule_day==d.games)),('17시대만',(d.games>0)&(d.rule_evening==d.games)),('18시 이후만',(d.games>0)&(d.rule_night==d.games)),('여러 시간대',(d.games>1)&(d[lib.CTX[:3]].gt(0).sum(axis=1)>1))]:
            v=d[mask]
            if len(v):counts.append(dict(기간=label,구분=name,평균승차=v.actual.mean(),**stats(v,v['전체']>v.threshold*.9,v['전체'])))
    ab.extend(paired(groups[2025][groups[2025].date.dt.month<=6],'2025 상반기'))
    save(ab,'KBO_변수실험')
    save(counts,'시간대_오류')
    save(summary,'같은달_같은요일_비교요약')
    save(matched,'같은달_같은요일_상세')
    save(pd.concat(detail),'경보_날짜별')
    save(pd.concat(changes),'경보_변경일')
    assert lib.sha(out/'selection.json')==digest
    print(pd.DataFrame(ab).query("기간 in ['2025','2026 상반기']").round(2).to_string(index=False))
    print(pd.DataFrame(summary).round(2))
if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'output'
    main()
