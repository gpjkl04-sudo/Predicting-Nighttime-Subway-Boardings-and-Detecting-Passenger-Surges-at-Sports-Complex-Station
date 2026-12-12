from pathlib import Path
import pandas as pd
import reconstruct_schedule as rs
import reconstruct_game_context as rc
import team_features as tm
R=Path(__file__).resolve().parent
D=R/'data'
result,events=rs.reconstruct()
rs.write_csv(R/'sources/schedule_event_log.csv',events)
rs.write_csv(D/'kbo_schedule_asof_prev22.csv',result)
tm.build_teams()
ctx=rc.reconstruct(rc.ledger())
ctx.to_csv(D/'kbo_game_context_asof_prev22.csv',index=False)
def half():
    games=pd.read_csv(R/'sources/games_2026.csv')
    expected=pd.date_range('2026-01-01','2026-06-30')
    assert len(games)==81 and games['추가편성'].sum()==0
    assert games['최초편성'].eq(1).all()
    assert not games.duplicated(['날짜','홈팀','원정팀']).any()
    schedule=[]
    holidays={'05-01','05-05','05-24','05-25','06-03','06-06'}
    for day in expected:
        key=day.strftime('%Y-%m-%d'); g=games.loc[games['날짜'].eq(key)]
        n=len(g); assert n in [0,1]
        row=dict(date=day,games_asof_prev22=n,home='경기 없음',away='경기 없음',regular_start_times='',time_basis='경기 없음',rule_day=0,rule_evening=0,rule_night=0,rule_time_uncertainty=0,time_source='')
        for c in tm.TEAM_COLUMNS: row[c]=0
        if n:
            home=g.iloc[0]['홈팀'];away=g.iloc[0]['원정팀'];row.update(home=home,away=away)
            assert home in tm.TEAMS and away in tm.TEAMS
            row[f'home_{home}_games']=1;row[f'away_{away}_games']=1
            weekend=day.dayofweek>=5 or day.strftime('%m-%d') in holidays
            clock='18:30' if not weekend else ('17:00' if day.dayofweek==5 or day.month==6 else '14:00')
            if key in ['2026-03-28','2026-03-29','2026-05-05']:clock='14:00'
            basis='규정 기반 추정·개별 공지 미검증';uncertain=1
            if key=='2026-05-01':
                clock='17:00';basis='KBO 4월9일 사전 공지';uncertain=0;row['time_source']='https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11906'
            # Announced change confirmed by KBO metadata and contemporaneous report.
            if key=='2026-04-04':
                clock='14:00';basis='KBO 3월20일 변경 공지·3월21일 보도 교차확인';uncertain=0;row['time_source']='https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11866;https://www.xportsnews.com/article/2125698'
            row.update(regular_start_times=clock,time_basis=basis,rule_time_uncertainty=uncertain)
            row['rule_'+('day' if clock<'17:00' else 'evening' if clock<'18:00' else 'night')]=1
        schedule.append(row)
    schedule=pd.DataFrame(schedule)
    for day,notice in [('2026-04-25','11910'),('2026-05-23','11943')]:
        mask=schedule.date.eq(day)
        assert schedule.loc[mask,'regular_start_times'].item()=='17:00'
        schedule.loc[mask,['regular_start_times','rule_day','rule_evening','rule_night','rule_time_uncertainty','time_basis','time_source']]=['14:00',1,0,0,0,'KBO 사전 변경 공지·동시기 보도 확인',rc.K+notice]
    return schedule
half().to_csv(D/'corrected_schedule_features_2026_h1.csv',index=False)
def read(name):
    return pd.read_csv(D/(name+'.csv')).set_index('date',verify_integrity=True)
cols=['games_asof_prev22']+tm.TEAM_COLUMNS
times=['rule_day','rule_evening','rule_night','rule_time_uncertainty']
old=read('kbo_schedule_teams_asof_prev22')[cols].join(read('kbo_game_context_asof_prev22')[times])
x=pd.concat([old,read('corrected_schedule_features_2026_h1')[cols+times]]).astype(int)
y=pd.concat([read('jonghap_daily_2023_2025'),read('actuals_2026_h1')])['night_boardings']
assert list(x.index)==list(y.index)==list(pd.date_range('2023-01-01','2026-06-30').strftime('%Y-%m-%d'))
out=y.to_frame().join(x)
out.to_csv(R/'merged.csv',encoding='utf-8-sig')
import hashlib
digest=hashlib.sha256(out.to_csv(lineterminator='\n').encode()).hexdigest()
assert digest==(R/'expected.sha256').read_text().strip(),digest
print('검증 통과',len(out),'일')
files=list(R.glob('승차_전처리_*/야간승차_통합.csv'))
if files:
    raw=pd.read_csv(max(files,key=lambda f:f.stat().st_mtime),index_col=0).iloc[:,-5:]
    baseline=pd.concat([read(name).iloc[:,:5].set_axis(raw.columns,axis=1) for name in ['jonghap_daily_2023_2025','actuals_2026_h1']])
    pd.testing.assert_frame_equal(raw,baseline,check_names=False,check_dtype=False,check_exact=True)
    print('승차 원본 네 시간대 및 합계 일치')
