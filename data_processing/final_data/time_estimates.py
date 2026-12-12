"""경기 예정일 중 하나 이상의 추정 시각이 포함된 날의 비율 (보고서 2쪽)."""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'prep' / 'data'

def summarize():
    columns = ['date', 'rule_time_uncertainty']
    old = pd.read_csv(DATA / 'kbo_game_context_asof_prev22.csv',
                      usecols=columns + ['regular_games']).rename(columns={'regular_games':'games'})
    new = pd.read_csv(DATA / 'corrected_schedule_features_2026_h1.csv',
                      usecols=columns + ['games_asof_prev22']).rename(columns={'games_asof_prev22':'games'})
    df = pd.concat([old,new], ignore_index=True)
    df['date'] = pd.to_datetime(df.date)
    df = df.sort_values('date')
    if not pd.DatetimeIndex(df.date).equals(pd.date_range('2023-01-01','2026-06-30')):
        raise ValueError('날짜 누락 또는 중복')
    if not df.games.isin([0,1,2]).all() or not df.rule_time_uncertainty.isin([0,1]).all():
        raise ValueError('경기 수 또는 추정 표시 입력 오류')
    # 두 경기인 날도 하루로 센다. 추정이 틀린 날의 비율이 아니다.
    days = df[df.games > 0]
    table = days.groupby(days.date.dt.year).rule_time_uncertainty.agg(['size','sum'])
    table.columns = ['scheduled_days','estimated_days']
    table = table.rename(index={2026:'2026H1'})
    table.loc['total'] = table.sum()
    table['percent'] = (100 * table.estimated_days / table.scheduled_days).round(2)
    return table.rename_axis('period')

if __name__ == '__main__':
    result = summarize()
    result.to_csv(HERE / 'time_estimates.csv', encoding='utf-8-sig')
    print(result)
