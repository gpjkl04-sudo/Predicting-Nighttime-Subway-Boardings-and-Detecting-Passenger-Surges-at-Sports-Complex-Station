"""2026년 최초 편성표의 잠실 대진을 검증하고 상반기 입력을 생성한다."""
from datetime import date, timedelta
from pathlib import Path
from docx import Document
import pandas as pd
from prepare_initial_schedule import MATCH

root = Path(__file__).resolve().parent
source = root / 'sources'
expected = date(2026, 3, 28)
games = []
for table in Document(root / 'raw/kbo_initial_2026.docx').tables:
    header = [cell.text.strip() for cell in table.rows[0].cells]
    if header[:3] != ['월', '일', '요일']:
        continue
    stadium = header.index('잠실')
    for row in table.rows[1:]:
        if expected.month > 6:
            break
        cells = [cell.text.strip() for cell in row.cells]
        day = date(2026, int(cells[0]), int(cells[1]))
        if day != expected or cells[2] != '월화수목금토일'[day.weekday()]:
            raise ValueError(day)
        expected += timedelta(days=1)
        pair = cells[stadium]
        if not pair:
            continue
        match = MATCH.fullmatch(pair)
        if not match or match[2] not in ('LG','두산'):
            raise ValueError((day, pair))
        games.append([day.isoformat(),match[2],match[1],1,0])
if expected != date(2026,7,1) or len(games) != 81:
    raise ValueError((expected,len(games)))
df = pd.DataFrame(games,columns=['날짜','홈팀','원정팀','최초편성','추가편성'])
pd.testing.assert_frame_equal(df,pd.read_csv(source/'reference_h1.csv'))
df.to_csv(source/'games_2026.csv',index=False)
print('잠실 최초 편성 81경기 일치',df.groupby(df.날짜.str[:7]).size().to_dict())
