"""Reconstruct regular-season planned Jamsil game counts at previous-day 22:00 KST.
Only dated published schedules and verified updates produce features.
Post-event completed counts are read by audit(), never by reconstruct().
"""
from pathlib import Path
from datetime import date,datetime,timedelta
import csv,json,hashlib
BASE=Path(__file__).resolve().parent
def read_csv(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def write_csv(path,rows,fields=None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)
CLOSURES=[
    (2023,"2023-10-18","9846","2023-10-17"),
    (2024,"2024-10-02","10231","2024-10-01"),
    (2025,"2025-10-05","11708","2025-10-04"),
]
def reconstruct():
    events=[];event_id=0
    def add(d,g,available,url,kind,notes,priority=0):
        nonlocal event_id
        event_id+=1
        events.append(dict(event_id=event_id,date=d,games=int(g),available_at_kst=available,
            evidence_url=url,evidence_kind=kind,notes=notes,priority=priority))
    for r in read_csv(BASE/"data/kbo_initial_snapshot_daily.csv"):
        if int(r["initial_snapshot_known"])==1:
            add(r["date"],int(float(r["initial_games_snapshot"])),
                r["conservative_available_at_kst"][:10]+" 00:00",r["source_url"],
                "initial_schedule_carried_forward",
                "최초 공지의 해당 날짜 편성을 유지. 이후 확인된 공지로 덮어쓰며 사후 성립 수는 사용하지 않음.")
    for r in read_csv(BASE/"sources/remaining_schedule_cells.csv"):
        add(r["date"],r["games"],r["conservative_available_at_kst"],r["evidence_url"],
            r["source_id"],"공식 잔여 일정 잠실 열. 예비일만 적힌 칸은 확정 경기 0이며 활성화 공지는 별도 반영. "+r["jamsil_cell"])
    for r in read_csv(BASE/"sources/asof_verified_updates.csv"):
        add(r["target_date"],r["games"],r["available_at_kst"],r["evidence_url"],
            "verified_individual_update",r["notes"],1)
    # The opening date was already official before 2024 began; a detailed fixture
    # list was not needed to establish zero regular-season games on Jan 1-4.
    d=date(2024,1,1)
    while d<date(2024,3,23):
        add(d.isoformat(),0,"2023-10-30 00:00",
            "https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=9859",
            "official_opening_date_bound",
            "2023-10-29 공식 개막일 공지로 2024-03-23 이전 정규시즌 경기 수 0을 추론. 최초 상세 일정 공개 전에도 알 수 있는 범위.")
        d+=timedelta(days=1)
    # Unlike the initial partial fixture, the final remaining notice assigns ALL
    # then-outstanding games. After its last date no regular-season Jamsil game
    # is announced. This is a carried-forward planned-zero, not knowledge that
    # no future rainout could occur. Subsequent verified reassignments override it.
    for year,pub,notice,lastday in [
        (2023,"2023-10-06","9837","2023-10-17"),
        (2024,"2024-09-24","10212","2024-10-01"),
        (2025,"2025-09-26","11688","2025-10-03")]:
        available=(date.fromisoformat(pub)+timedelta(days=1)).isoformat()+" 00:00"
        d=date.fromisoformat(lastday)+timedelta(days=1)
        while d.year==year:
            add(d.isoformat(),0,available,
                "https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe="+notice,
                "final_remaining_schedule_bound_inference",
                "모든 당시 미편성 잔여 경기를 배정한 최종 공지의 마지막 날짜 이후에는 발표된 잠실 정규시즌 경기 0으로 유지한다는 추론. 새 편성 공지는 덮어씀. 실제 성립 수를 복사한 값이 아님.")
            d+=timedelta(days=1)
    for year,pub,notice,lastday in CLOSURES:
        available=(date.fromisoformat(pub)+timedelta(days=1)).isoformat()+" 00:00"
        d=date.fromisoformat(lastday)+timedelta(days=1)
        while d.year==year:
            add(d.isoformat(),0,available,
                "https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe="+notice,
                "official_regular_season_closed",
                "공식 정규시즌 종료 공지 이후의 정규시즌 경기 수 0. 포스트시즌/시범경기/공연은 이 변수에 포함되지 않음.")
            d+=timedelta(days=1)
    events.sort(key=lambda x:(x["date"],x["available_at_kst"],x["priority"],x["event_id"]))
    daily=read_csv(BASE/"data/jonghap_daily_2023_2025.csv")
    result=[]
    for r in daily:
        d=date.fromisoformat(r["date"])
        cutoff=datetime.combine(d-timedelta(days=1),datetime.min.time())+timedelta(hours=22)
        candidates=[e for e in events if e["date"]==r["date"] and datetime.fromisoformat(e["available_at_kst"])<=cutoff]
        e=candidates[-1] if candidates else None
        result.append(dict(date=r["date"],games_asof_prev22=e["games"] if e else "",
            schedule_confirmed=int(e is not None),
            evidence_published_at_kst=datetime.fromisoformat(e["available_at_kst"]).strftime("%Y-%m-%d %H:%M:%S") if e else "",
            evidence_url=e["evidence_url"] if e else "",evidence_kind=e["evidence_kind"] if e else "unconfirmed",
            selected_event_id=e["event_id"] if e else "",forecast_cutoff_kst=cutoff.isoformat(" "),
            notes=e["notes"] if e else "예측 시점 이전의 충분한 근거가 없어 결측 유지. 0경기로 대체하지 않음."))
    return result,events
def audit(result):
    actual={r["date"]:int(r["actual_games_analysis_only"]) for r in read_csv(BASE/"data/kbo_actual_games_daily.csv")}
    cancels=read_csv(BASE/"cancellation_audit/cancellation_cases_verified.csv")
    # Cancellation case dates may have a completed second game (2025-05-10).
    cancellation_dates={r["date"] for r in cancels}
    comparison=[];errors=[]
    for r in result:
        d=r["date"];a=actual[d]; c=int(d in cancellation_dates and d!="2025-04-01")
        expected=a+c
        match=(r["schedule_confirmed"]==1 and r["games_asof_prev22"]==expected)
        comparison.append(dict(date=d,reconstructed_games=r["games_asof_prev22"],
            schedule_confirmed=r["schedule_confirmed"],
            official_completed_games_analysis_only=a,
            same_day_cancelled_or_no_game_count_analysis_only=c,
            retrospective_expected_planned_count_analysis_only=expected,
            matches_retrospective_check=int(match) if r["schedule_confirmed"] else "",
            note="전체 취소 49건과 공식 성립 기록은 사후 일치성 검사에만 사용. 전날 입력 생성 근거로 사용하지 않음."))
        if r["schedule_confirmed"] and not match:errors.append(comparison[-1])
    coverage=[]
    for year in (2023,2024,2025):
        rows=[r for r in result if r["date"].startswith(str(year))]
        confirmed=sum(r["schedule_confirmed"] for r in rows)
        coverage.append(dict(year=year,days=len(rows),confirmed_days=confirmed,
            unconfirmed_days=len(rows)-confirmed,confirmation_rate=confirmed/len(rows),
            meets_95pct=confirmed/len(rows)>=.95))
    return comparison,errors,coverage
def main():
    result,events=reconstruct()
    write_csv(BASE/"sources/schedule_event_log.csv",events)
    write_csv(BASE/"data/kbo_schedule_asof_prev22.csv",result)
    comparison,errors,coverage=audit(result)
    write_csv(BASE/"schedule_audit/reconstruction_vs_outcomes.csv",comparison)
    write_csv(BASE/"schedule_audit/schedule_coverage.csv",coverage)
    write_csv(BASE/"schedule_audit/unconfirmed_dates.csv",[r for r in result if not r["schedule_confirmed"]],list(result[0]))
    if errors:write_csv(BASE/"schedule_audit/unresolved_mismatches.csv",errors)
    summary=dict(status="pending_unresolved_mismatch_review" if errors else "reconstructed_with_explicit_gaps" if any(not x["schedule_confirmed"] for x in result) else "full_period_reconstructed_from_published_schedules",
        dates=len(result),coverage=coverage,unresolved_mismatches=len(errors),
        model_training_executed=False,year_2025_evaluated=False,
        limitations=["정규시즌 잠실만 포함. 시범/포스트시즌 및 다른 행사는 미포함.",
            "공식 최초/잔여 공지의 날짜별 편성과 확인된 변경을 순차 적용한 복원. 공개 시각 불명은 다음날 00시부터 사용.",
            "공식 성립/취소 기록은 일치성 사후 검사에만 사용하며 전날 예정값 생성에는 사용하지 않음.",
            "개막일 이전과 모든 미편성 경기를 배정한 최종 잔여 공지의 마지막 날짜 이후 0은 공지 범위에 따른 명시적 추론. 미래 취소가 없다는 보장이 아니며 확인된 새 편성으로 갱신함."])
    (BASE/"schedule_audit/reconstruction_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    print("MISMATCHES",json.dumps(errors,ensure_ascii=False,indent=2))
if __name__=="__main__":main()

