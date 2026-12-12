"""Add pre-forecast home/away identities and compare on unchanged 2024 folds."""
from pathlib import Path
import json,csv,re
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
TEAMS=["LG","두산","KIA","KT","NC","SSG","롯데","삼성","키움","한화"]
TEAM_COLUMNS=[f"{role}_{t}_games" for role in ["home","away"] for t in TEAMS]
# Away-home orientation, from the already audited contemporaneous reassignment
# sources. The three reserve activations are documented separately below.
UPDATES={"2023-09-27":"KT-LG","2024-04-21":"키움-두산",
"2024-05-12":"KT-두산","2024-06-23":"KT-LG","2024-09-21":"두산-LG",
"2024-09-24":"NC-두산","2024-09-26":"키움-LG","2025-04-01":"",
"2025-05-10":"NC-두산","2025-05-11":"NC-두산","2025-05-17":"KT-LG",
"2025-09-10":"LG-두산"}
def build_teams(root=ROOT):
    schedule=pd.read_csv(root/"data/kbo_schedule_asof_prev22.csv")
    initial=pd.read_csv(root/"data/kbo_initial_dated_rows.csv").set_index("date")
    remaining=pd.read_csv(root/"sources/remaining_schedule_cells.csv")
    events=pd.read_csv(root/"sources/schedule_event_log.csv").set_index("event_id")
    rows=[]
    for r in schedule.to_dict("records"):
        d=r["date"];games=int(r["games_asof_prev22"])
        pair="";basis="no_announced_regular_season_game"
        if games:
            e=events.loc[int(r["selected_event_id"])]
            if e.evidence_kind=="initial_schedule_carried_forward":
                pair=initial.loc[d,"initial_matchup"];basis="published_initial_matchup"
            elif str(e.evidence_kind).startswith("remaining"):
                found=remaining.loc[remaining.date.eq(d)&remaining.source_id.eq(e.evidence_kind)]
                assert len(found)==1
                pair=str(found.iloc[0].jamsil_cell).replace("(DH)","").strip()
                basis="published_remaining_matchup"
            elif e.evidence_kind=="verified_individual_update":
                pair=UPDATES[d];basis="verified_reassignment_same_matchup"
            else:raise ValueError((d,e.evidence_kind))
            away,home=pair.split("-")
            assert away in TEAMS and home in ["LG","두산"] and away!=home,(d,pair)
        else:away=home=""
        row=dict(r,away_team_asof_prev22=away or "NO_GAME",
                 home_team_asof_prev22=home or "NO_GAME",team_evidence_basis=basis)
        for role in ["home","away"]:
            for t in TEAMS:row[f"{role}_{t}_games"]=games*int((home if role=="home" else away)==t)
        assert sum(row[f"home_{t}_games"] for t in TEAMS)==games
        assert sum(row[f"away_{t}_games"] for t in TEAMS)==games
        rows.append(row)
    data=pd.DataFrame(rows)
    data.to_csv(root/"data/kbo_schedule_teams_asof_prev22.csv",index=False,encoding="utf-8-sig")
    evidence=pd.read_csv(root/"sources/asof_verified_updates.csv")
    evidence["away_home_matchup"]=[UPDATES[d] or "NO_GAME" for d in evidence.target_date]
    evidence["basis"]="동시대 재편성 공지의 동일 대진 유지. 과거 공식 성립 기록으로 채우지 않음."
    evidence.to_csv(root/"sources/team_reassignment_evidence.csv",index=False,encoding="utf-8-sig")
    return data
