"""Reconstruct announced Jamsil game context, never actual game-day outcomes.

Date-only notices become usable at 00:00 the following day. Annual start-time
rules are explicitly estimates: individual revisions have not been exhausted.
"""
from pathlib import Path
import json
import pandas as pd
R=Path(__file__).resolve().parent
K='https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe='
Y='https://www.yna.co.kr/view/'

def ledger():
    events=[]
    def add(date,available,kind,time='',status='',stage='',url='',note=''):
        events.append(dict(date=date,available_at_kst=available,kind=kind,start_time=time,status=status,stage=stage,source_url=url,note=note))
    # Explicit notices override estimated annual rules only after publication.
    exceptions=[('2023-06-06','2023-05-25',K+'8702'),('2023-09-02','2023-08-11',K+'8789'),
        ('2024-04-27','2024-04-16',K+'10024'),('2024-05-04','2024-04-22',K+'10034'),
        ('2024-06-02','2024-05-17',K+'10055'),('2024-09-07','2024-08-30',K+'10185'),('2024-09-21','2024-09-12',K+'10200'),
        ('2025-04-05','2025-03-22',K+'11428'),('2025-04-12','2025-03-29 12:41',Y+'AKR20250329029600007'),
        ('2025-04-19','2025-04-07',K+'11454'),('2025-05-17','2025-05-03',K+'11488')]
    for day,av,url in exceptions:add(day,av,'regular_time','14:00',url=url,note='First game only on a doubleheader date; date-only publication delayed to next midnight.')
    for day in [11,15,18,25]:add(f'2024-08-{day:02}','2024-08-07','regular_time','18:00',url=K+'10166')
    for day in [7,14]:add(f'2025-09-{day:02}','2025-07-09','regular_time','17:00',url=K+'11593')
    # Announced series fixtures: conditional games are NOT confirmed games.
    def post(day,av,time,status,stage,url,note=''):
        add(day,av,'postseason',time,status,stage,url,note)
    for day in [7,8,13,14,15]:post(f'2023-11-{day:02}','2023-11-06','18:30','confirmed' if day in [7,8] else 'conditional','KS',K+'9865','Schedule cross-check: KBO BreakingNews bdSe=55947, published Nov 5.')
    post('2023-11-13','2023-11-12','18:30','confirmed','KS',Y+'AKR20231111041900007','Game 4 result settles need for game 5; no target-day result is used.')
    for day in [14,15]:post(f'2023-11-{day}','2023-11-13 21:32','18:30','canceled','KS',Y+'AKR20231113160500007')
    post('2024-10-02','2024-10-01','18:30','confirmed','WC',K+'10225')
    post('2024-10-03','2024-10-01','14:00','conditional','WC',K+'10225')
    post('2024-10-03','2024-10-02 21:45','14:00','confirmed','WC',Y+'AKR20241002172700007')
    for day in [5,6,11]:post(f'2024-10-{day:02}','2024-10-04 06:15','18:30' if day==11 else '14:00','conditional' if day==11 else 'confirmed','JPO',Y+'AKR20241003010400007','Master fixture notice KBO 10215; JPO ticket notice 10236.')
    post('2024-10-11','2024-10-10','18:30','confirmed','JPO','https://news.imbc.com/news/2024/sports/article/6644492_36466.html')
    for day in [16,17]:post(f'2024-10-{day}','2024-10-12','18:30','confirmed' if day==16 else 'conditional','PO',K+'10247','Jamsil branch becomes applicable after LG advances on Oct 11.')
    post('2024-10-16','2024-10-15','18:30','canceled','PO',K+'10252')
    post('2024-10-17','2024-10-15','18:30','confirmed','PO',K+'10252')
    post('2024-10-18','2024-10-15','18:30','conditional','PO',K+'10252')
    post('2024-10-18','2024-10-17 21:19','18:30','confirmed','PO',Y+'AKR20241017157800007')
    # Oct 18 cancellation is AFTER Oct 17 22:00. Keep Oct 18 planned.
    post('2024-10-18','2024-10-18 16:12','18:30','canceled','PO',Y+'AKR20241018066600007')
    post('2024-10-19','2024-10-18 16:12','14:00','confirmed','PO',K+'10259')
    for day,time,status in [('2025-10-26','14:00','confirmed'),('2025-10-27','18:30','confirmed'),('2025-11-02','14:00','conditional'),('2025-11-03','18:30','conditional')]:post(day,'2025-10-25',time,status,'KS',K+'11735','October 22 rain shift incorporated by October 24 ticket schedule; weekend/weekday start rule.')
    for day in ['2025-11-02','2025-11-03']:post(day,'2025-11-01','14:00' if day.endswith('02') else '18:30','canceled','KS',Y+'AKR20251031176652007')
    base=pd.DataFrame(events)
    extra=R/'sources/game_context_additional_time_updates.csv'
    if extra.exists():base=pd.concat([base,pd.read_csv(extra,keep_default_na=False)],ignore_index=True)
    return base.sort_values(['date','available_at_kst'])

HOLIDAYS={2023:'05-05 05-27 05-29 06-06 08-15 09-28 09-29 09-30 10-02 10-03 10-09',2024:'04-10 05-05 05-06 05-15 06-06 08-15 09-16 09-17 09-18 10-01 10-03 10-09',2025:'05-05 05-06 06-03 06-06 08-15 10-03 10-05 10-06 10-07 10-08 10-09'}
def estimated_time(day,n):
    # Annual handbook rules; exact source publication times are unverified.
    holiday=day.strftime('%m-%d') in HOLIDAYS[day.year].split()
    weekend=day.dayofweek>=5 or holiday
    if n==2:return ['14:00','17:00'] if weekend else ['15:00','18:30']
    if day.strftime('%Y-%m-%d') in ['2023-04-01','2023-04-02','2024-03-23','2024-03-24','2025-03-22','2025-03-23'] or day.strftime('%m-%d')=='05-05':return ['14:00']
    if not weekend:return ['18:30']
    sunday=day.dayofweek==6 or holiday
    if day.month in [7,8]:return ['18:00' if not sunday or day.year==2025 else '17:00']
    return ['17:00' if not sunday or day.month==6 else '14:00']

def reconstruct(events):
    d=pd.read_csv(R/'data/kbo_schedule_teams_asof_prev22.csv',parse_dates=['date']);rows=[]
    e=events.copy();e['available']=pd.to_datetime(e.available_at_kst,format='mixed')
    for _,r in d.iterrows():
        day=r.date;cut=day-pd.Timedelta(hours=2);n=int(r.games_asof_prev22)
        eligible=e.loc[e.date.eq(day.strftime('%Y-%m-%d'))&e.available.le(cut)]
        er=eligible.loc[eligible.kind.eq('regular_time')];ep=eligible.loc[eligible.kind.eq('postseason')]
        times=estimated_time(day,n) if n else [];verified=[];basis='rule_estimate_not_individually_verified' if n else 'no_regular_game'
        sources=[];av=[]
        if n and len(er):
            z=er.sort_values('available').iloc[-1];times[0]=z.start_time;verified=[z.start_time];sources.append(z.source_url);av.append(str(z.available));basis='notice_first_game'+('_plus_rule_estimate_second_game' if n==2 else '')
        status='none';stage='none';posttime='';pconfirmed=0;pconditional=0
        if len(ep):
            z=ep.sort_values('available').iloc[-1];status=z.status;stage=z.stage;posttime=z.start_time;sources.append(z.source_url);av.append(str(z.available))
            pconfirmed=int(status=='confirmed');pconditional=int(status=='conditional')
        row=dict(date=day.strftime('%Y-%m-%d'),cutoff_kst=str(cut),regular_games=n,regular_start_times=';'.join(times),time_basis=basis,postseason_status=status,postseason_stage=stage,postseason_start_time=posttime,post_confirmed=pconfirmed,post_conditional=pconditional,total_confirmed_games=n+pconfirmed,source_urls=';'.join(sources),latest_context_available_kst=max(av) if av else '',rule_time_uncertainty=int(n>len(verified)))
        for prefix,tt in [('rule',times),('notice',verified)]:
            for band in ['day','evening','night']:row[prefix+'_'+band]=sum(('day' if t<'17:00' else 'evening' if t<'18:00' else 'night')==band for t in tt)
        for band in ['day','evening','night']:row['post_'+band]=int(pconfirmed and ('day' if posttime<'17:00' else 'evening' if posttime<'18:00' else 'night')==band)
        for st in ['WC','JPO','PO','KS']:row['post_stage_'+st]=int(pconfirmed and stage==st)
        rows.append(row)
    return pd.DataFrame(rows)

def main():
    events=ledger();events.to_csv(R/'sources/game_context_event_log.csv',index=False,encoding='utf-8-sig')
    out=reconstruct(events);out.to_csv(R/'data/kbo_game_context_asof_prev22.csv',index=False,encoding='utf-8-sig')
    x=out.set_index('date')
    assert x.loc['2024-10-18','postseason_status']=='confirmed'
    assert x.loc['2024-10-19','postseason_status']=='confirmed'
    assert x.loc['2023-11-14','postseason_status']=='canceled'
    assert x.loc['2025-10-27','post_confirmed']==1
    assert x.loc['2025-11-02','postseason_status']=='canceled'
    # Dropping all announcements after the cutoff must not alter the selected row.
    for day in ['2024-10-03','2024-10-18','2025-10-27']:
        cut=pd.Timestamp(day)-pd.Timedelta(hours=2)
        alt=reconstruct(events.loc[pd.to_datetime(events.available_at_kst,format='mixed').le(cut)])
        pd.testing.assert_series_equal(out.loc[out.date.eq(day)].iloc[0],alt.loc[alt.date.eq(day)].iloc[0])
    (R/'sources/game_context_methodology.json').write_text(json.dumps(dict(verified_event_rows=len(events),rows=len(out),cutoff='previous day 22:00 KST',timezone='Asia/Seoul',date_only_notices='next midnight; exact timestamps used only when available',rule_estimates='Annual weekday/weekend/month rules + holiday list; incomplete exception notice search. Not verified actual start times. Handbook publication timestamps not recovered. Do not claim 95% confirmed time coverage.',annual_rule_sources=['https://lgcxydabfbch3774324.cdn.ntruss.com/KBO_FILE/ebook/pdf/2023_리그규정.pdf','https://lgcxydabfbch3774324.cdn.ntruss.com/KBO_FILE/ebook/pdf/2024_리그규정.pdf','https://6ptotvmi5753.edge.naverncp.com/KBO_FILE/ebook/pdf/2025_리그규정.pdf'],postseason='Only Jamsil fixtures. Confirmed vs conditional vs canceled are separate. Prior game results used solely for future-fixture status; no actual target-day result, delay, attendance, or ending time used.',limitations=['Not exhaustive individual start-time notices; annual-rule availability is an assumption in rule candidates.','Postseason sample small; series stage coefficient does not establish causal effects.','Postseason home/away identities are not inserted into pre-existing regular team columns.','2025 already seen; all comparisons are follow-up experiments.'],causal_context_checks=True),ensure_ascii=False,indent=2),encoding='utf-8')
    print(out.groupby(out.date.str[:4])[['post_confirmed','post_conditional','rule_time_uncertainty']].sum().to_string())
if __name__=='__main__':main()
