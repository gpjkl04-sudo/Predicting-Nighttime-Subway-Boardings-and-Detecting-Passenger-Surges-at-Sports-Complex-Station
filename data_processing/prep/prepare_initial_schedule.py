"""공식 최초 일정에서 잠실 날짜를 추출한다. 전날 최신 일정과 혼동하지 않는다.

python prepare_initial_schedule.py --source-dir sources --out data
필요 원본: 2023/2024 PDF, 2025 DOCX (KBO 공식 최초 발표 첨부).
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
from datetime import date, timedelta

import pandas as pd
from pypdf import PdfReader
from docx import Document

META = {
    2023: dict(start="2023-04-01", end="2023-09-10", published="2022-12-20",
               notice="https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=8590",
               expected_games=670),
    2024: dict(start="2024-03-23", end="2024-08-29", published="2024-01-03",
               notice="https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=9926",
               expected_games=670),
    2025: dict(start="2025-03-22", end="2025-08-31", published="2024-12-20",
               notice="https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=10341",
               expected_games=675),
}
TEAMS = r"(?:두산|LG|롯데|한화|키움|KIA|SSG|KT|NC|삼성)"
MATCH = re.compile(rf"({TEAMS})-({TEAMS})")
ROW = re.compile(r"^\s*(?:(\d{1,2})\s+)?(\d{1,2})\s+([월화수목금토일])(?:\s|$)")
STADIUMS = ["잠실", "고척", "문학", "수원", "대전", "대구", "광주", "사직", "창원"]


def pdf_rows(path, year):
    rows = []
    current = date.fromisoformat(META[year]["start"])
    for page_no, page in enumerate(PdfReader(path).pages, 1):
        lines = page.extract_text(extraction_mode="layout").splitlines()
        header = next(line for line in lines if "잠실" in line and "고척" in line)
        centers = [header.index(s) + len(s)/2 for s in STADIUMS]
        left = centers[0] - (centers[1] - centers[0])/2
        right = (centers[0] + centers[1])/2
        for line in lines:
            m = ROW.match(line)
            if not m:
                continue
            if int(m[2]) != current.day or m[3] != "월화수목금토일"[current.weekday()]:
                raise ValueError(f"{year} page {page_no}: 날짜 순서 불일치 {current}: {line}")
            matches = list(MATCH.finditer(line))
            jamsil = [g for g in matches if left <= (g.start()+g.end())/2 < right]
            if len(jamsil) > 1 or (jamsil and jamsil[0][2] not in ("LG", "두산")):
                raise ValueError(f"잠실 열 추출 실패: {line}")
            rows.append(dict(date=current, initial_matchup=jamsil[0][0] if jamsil else "",
                             initial_games=int(bool(jamsil)), league_games=len(matches),
                             source_page=page_no, source_row_text=line.strip()))
            current += timedelta(days=1)
    if current != date.fromisoformat(META[year]["end"]) + timedelta(days=1):
        raise ValueError(f"{year}: 끝 날짜 {current} 불일치")
    return rows


def docx_rows(path, year):
    rows = []
    current = date.fromisoformat(META[year]["start"])
    for table_no, table in enumerate(Document(path).tables, 1):
        if table.rows[0].cells[0].text.strip() != "월":
            continue  # 날짜가 정해지지 않은 미편성 대진 표 제외
        for row_no, row in enumerate(table.rows[1:], 2):
            values = [c.text.strip() for c in row.cells]
            d = date(year, int(values[0]), int(values[1]))
            if d != current or values[2] != "월화수목금토일"[d.weekday()]:
                raise ValueError(f"{year} 표 {table_no} 행 {row_no}: 날짜 불일치 {d} / {current}")
            matches = [MATCH.fullmatch(v) for v in values[3:]]
            jamsil = matches[0]
            if jamsil and jamsil[2] not in ("LG", "두산"):
                raise ValueError("잠실 홈팀 불일치")
            rows.append(dict(date=d, initial_matchup=jamsil[0] if jamsil else "",
                             initial_games=int(bool(jamsil)), league_games=sum(bool(m) for m in matches),
                             source_page=table_no, source_row_text=" | ".join(values)))
            current += timedelta(days=1)
    if current != date.fromisoformat(META[year]["end"]) + timedelta(days=1):
        raise ValueError("2025 마지막 날짜 불일치")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", default="sources")
    parser.add_argument("--out", default="data")
    args = parser.parse_args()
    source_dir, out = Path(args.source_dir), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    all_rows, daily_rows, audits = [], [], []
    for year, meta in META.items():
        extension = "docx" if year == 2025 else "pdf"
        path = source_dir / f"kbo_initial_{year}.{extension}"
        rows = docx_rows(path, year) if year == 2025 else pdf_rows(path, year)
        data = pd.DataFrame(rows)
        if data["date"].duplicated().any() or data["league_games"].sum() != meta["expected_games"]:
            raise ValueError(f"{year}: 일자 중복 또는 리그 전체 초기 경기수 불일치")
        jamsil_count = int(data["initial_games"].sum())
        expected_jamsil = 135 if year == 2025 else 134
        if jamsil_count != expected_jamsil:
            raise ValueError(f"{year}: 잠실 초기 경기수 {jamsil_count} != {expected_jamsil}")
        data["year"] = year
        data["source_url"] = meta["notice"]
        data["source_filename"] = path.name
        data["source_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        all_rows.append(data)
        indexed = data.set_index("date")
        # 정확한 발표 시각은 확인되지 않아 다음 날 00:00부터 사용 가능으로 보수적으로 처리.
        available_after = pd.Timestamp(meta["published"]) + pd.Timedelta(days=1)
        for d in pd.date_range(f"{year}-01-01", f"{year}-12-31"):
            known = d - pd.Timedelta(days=1) + pd.Timedelta(hours=22) >= available_after
            within = d <= pd.Timestamp(meta["end"])
            if known and within:
                game = int(indexed.loc[d.date(), "initial_games"]) if d.date() in indexed.index else 0
                reason = "published_initial_snapshot_only"
            else:
                game = None
                reason = "after_initial_schedule_horizon" if not within else "publication_not_yet_available"
            daily_rows.append(dict(
                date=d, initial_games_snapshot=game, initial_snapshot_known=int(game is not None),
                source_publication_date=meta["published"],
                conservative_available_at_kst=available_after, source_url=meta["notice"],
                snapshot_status=reason,
                # 전날 최신 일정의 복원 여부와 최초 일정값을 분리한다.
                games_asof_prev22=None, schedule_confirmed=0,
                notes="최초 발표 일정. 재편성·변경 이력은 미반영."))
        audits.append(dict(year=year, dated_rows=len(data), initial_jamsil_games=jamsil_count,
                           league_initial_games=int(data["league_games"].sum()),
                           first_date=str(data["date"].min()), last_date=str(data["date"].max()),
                           source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                           latest_schedule_reconstructed=False))
    pd.concat(all_rows).to_csv(out / "kbo_initial_dated_rows.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(daily_rows).to_csv(out / "kbo_initial_snapshot_daily.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(audits).to_csv(out / "kbo_initial_extraction_audit.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(audits, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
