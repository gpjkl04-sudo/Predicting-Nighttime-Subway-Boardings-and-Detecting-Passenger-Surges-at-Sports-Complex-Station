"""압축을 푼 01_원본 폴더 옆에 이 파일을 놓고 Python 3으로 실행하세요.
외부 패키지 없이 실행됩니다. 결과는 새 폴더에 저장합니다.
"""
import csv
from datetime import date, timedelta
from pathlib import Path
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parent
PERIODS = ['2023', '2024', '2025', '2026_상반기_승객유형별']


def extract(path):
    with path.open(encoding='cp949', newline='') as stream:
        reader = csv.reader(stream)
        header = next(reader)
        col = {name.strip(): i for i, name in enumerate(header)}
        line = col['호선'] if '호선' in col else col['호선명']
        kind = col['구분'] if '구분' in col else col['승하차구분']
        selected = []
        for row in reader:
            if not row:
                continue
            # 1. 2호선 종합운동장역(218)만 선택
            if row[line].strip() != '2호선' or row[col['역명']].strip() != '종합운동장':
                continue
            if int(row[col['역번호']]) != 218:
                continue
            # 2. 하차 행을 제외하고 승차 행만 저장
            if row[kind].strip() == '승차':
                selected.append(row)
        return header, selected


def save(path, header, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    daily = {}
    tables = {}
    # 2025년 하반기 참고용 파일은 연간 자료와 겹쳐 제외한다.
    for period in PERIODS:
        folder = ROOT / '01_원본' / period
        files = list(folder.glob('*.csv'))
        if len(files) != 1:
            raise ValueError(f'{folder} 안에 원본 CSV 한 개가 필요합니다.')
        header, rows = extract(files[0])
        tables[period] = (header, rows)
        day_col = header.index('날짜' if '날짜' in header else '수송일자')
        hours = [header.index(f'{h}시-{h+1}시' if period == '2024'
                              else f'{h}-{h+1}시간대') for h in range(20, 24)]
        category = header.index('승객유형') if '승객유형' in header else None
        seen = set()
        for row in rows:
            day = row[day_col].strip()
            key = (day, row[category].strip() if category is not None else '')
            if key in seen or not day.startswith(period[:4] + '-'):
                raise ValueError(f'중복 또는 기간 오류 {key}')
            seen.add(key)
            # 2026년 상반기는 승객유형별 행을 날짜별로 합산한다.
            counts = daily.setdefault(day, [0] * 4)
            for i, index in enumerate(hours):
                value = int(row[index].replace(',', ''))
                if value < 0:
                    raise ValueError(f'음수 승차 인원 {day}')
                counts[i] += value

    start, end = date(2023, 1, 1), date(2026, 6, 30)
    expected = [str(start + timedelta(days=i)) for i in range((end-start).days+1)]
    if sorted(daily) != expected:
        raise ValueError('대상 날짜가 누락되었거나 범위를 벗어났습니다.')
    result = Path(mkdtemp(prefix='승차_전처리_', dir=ROOT))
    for period, (header, rows) in tables.items():
        save(result / f'{period}_전시간대.csv', header, rows)
    save(result / '야간승차_통합.csv',
         ['날짜','호선','역번호','역명','구분','20~21시','21~22시','22~23시','23~24시','야간승차합계'],
         ([day,'2호선',218,'종합운동장','승차',*daily[day],sum(daily[day])] for day in expected))
    print(f'{len(daily)}일 저장 완료 {result}')


if __name__ == '__main__':
    main()
