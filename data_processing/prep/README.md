# 종합운동장역 야간 승차인원과 잠실 KBO 일정 결합

2023~2025년 원본 9개의 해시는 이전 기록과 일치했다. 2026년 별첨 DOCX의 해시는 이번에 등록했다. 2026년 상반기 잠실 최초 편성 81경기(3월 3, 4월 26, 5월 27, 6월 25)의 날짜와 홈·원정팀은 기존 reference_h1.csv와 모두 일치했다. 결합 결과 1,277일의 승차 합계 및 일정 변수 25개가 기존 연구 입력과 일치했다.

## 원본 재추출 및 결합 검증

~~~bash
python -m pip install -r requirements.txt
python rebuild.py
~~~

manifest.csv에 업로드 파일명, 실행 파일명, 해시를 기록했다. raw 폴더는 개인 검증용으로 제공하며 Git 추적에서 제외했다. 별도 다운로드 시 실행 파일명에 맞춰 저장한다. 기본 실행은 지하철 집계 CSV를 사용한다.

## 서울교통공사 원본 다운로드

| 기간 | 제공 페이지 | 선택할 파일 |
|---|---|---|
| 2023~2025 | [서울 열린데이터광장 OA-12921](https://data.seoul.go.kr/dataList/OA-12921/F/1/datasetView.do) · [공공데이터포털](https://www.data.go.kr/data/15048032/fileData.do) | 23.1~23.12, 24.1~24.12, 20251231 연간 CSV 각 1개 |
| 2026년 상반기 | [공공데이터포털 15099330](https://www.data.go.kr/data/15099330/fileData.do) · [서울 열린데이터광장 OA-22470](https://data.seoul.go.kr/dataList/OA-22470/F/1/datasetView.do) | 승객유형별 20260630 CSV. 공공데이터포털에서 해당 버전 확인 |

자료 제공 페이지와 프로젝트 보관본을 기준으로 작성했다. 과거 실제 다운로드 경로는 별도로 확인되지 않았다. 최신 파일이 변경되면 연도와 자료 기준일을 확인한다.

station218.py는 2호선 종합운동장역 218번 승차 행만 사용한다. 20시부터 24시 전까지 4개 열을 더하고 24시 이후는 제외한다. 2026년은 모든 승객유형을 합산한다. 2025년 하반기 유형별 파일은 연간 자료와 중복되므로 제외한다. 보관 원본에서 네 시간대와 합계를 대조해 모두 일치했다. 연도별 집계 정책의 동일성은 별도 확인이 필요하다.

## KBO 정규시즌 최초 편성표

| 시즌 | 공식 공지 | 원본 첨부 | 재추출용 파일명 |
|---|---|---|---|
| 2023 | [발표문](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=8590) | [PDF 다운로드](https://www.koreabaseball.com/Common/FileDownload.ashx?file=notice%2Ffiles%2F2022%2F12%2F2023+KBO+%EC%A0%95%EA%B7%9C%EC%8B%9C%EC%A6%8C+%EA%B2%BD%EA%B8%B0+%EC%9D%BC%EC%A0%95.pdf) | kbo_initial_2023.pdf |
| 2024 | [발표문](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=9926) | [PDF 다운로드](https://www.koreabaseball.com/Common/FileDownload.ashx?file=notice%2Ffiles%2F2024%2F1%2F2024+KBO+%EC%A0%95%EA%B7%9C%EC%8B%9C%EC%A6%8C+%EA%B2%BD%EA%B8%B0+%EC%9D%BC%EC%A0%95.pdf) | kbo_initial_2024.pdf |
| 2025 | [발표문](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=10341) | [DOCX 다운로드](https://www.koreabaseball.com/Common/FileDownload.ashx?file=notice%2Ffiles%2F2024%2F12%2F2025+KBO+%EC%A0%95%EA%B7%9C%EC%8B%9C%EC%A6%8C+%EA%B2%BD%EA%B8%B0+%EC%9D%BC%EC%A0%95.docx) | kbo_initial_2025.docx |
| 2026 | [발표문](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11794) | [DOCX 다운로드](https://www.koreabaseball.com/Common/FileDownload.ashx?file=notice%2Ffiles%2F2025%2F12%2F%EB%B3%84%EC%B2%A8.+2026+KBO+%EC%A0%95%EA%B7%9C%EC%8B%9C%EC%A6%8C+%EA%B2%BD%EA%B8%B0+%EC%9D%BC%EC%A0%95.docx) | kbo_initial_2026.docx |

첨부 주소는 공식 발표문에서 확인했다. 직접 링크가 열리지 않으면 발표문 상단의 경기 일정 첨부를 선택한다. 2025년은 표 추출을 위해 DOCX를 사용한다.

### 잔여 일정과 변경 근거

- 2023년 [잔여 일정](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=8800) · [추가 재편성](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=9837)
- 2024년 [잔여 일정](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=10175) · [추가 재편성](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=10212)
- 2025년 [잔여 일정](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11647) · [추가 재편성](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11688)
- 2026년 시작 시각 변경 근거 [4월 4일](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11866) · [4월 25일](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11910) · [5월 1일](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11906) · [5월 23일](https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe=11943)

잔여 일정 공지 번호는 기존 추출 코드에 기록된 값이다. sources/asof_verified_updates.csv에는 개별 변경의 근거 URL과 정보 가용 시각이 있다. 일정 복원 시 전날 22시(KST)까지 알려진 정보를 적용한다. 날짜만 확인한 공지는 다음 날 0시부터 반영한다. 규정에서 추정한 시작 시각과 일부 경기 없는 날의 추론이 포함되므로 모든 날짜의 당시 공지 상태를 확정할 수 없다.

## 실행 방법

Python 3.12 환경에서 압축을 풀고 README가 있는 폴더에서 실행한다.

~~~bash
python -m pip install pandas numpy
python run.py
~~~

1. 2023~2025년 최초 편성 추출표와 잔여 일정, 변경 기록을 순서대로 적용한다. 경기 수, 홈·원정 각 10개 열, 시간대 3개 열과 추정 여부를 생성한다.
2. 2026년 상반기는 별첨에서 재생성한 games_2026.csv의 최초 편성 81경기를 사용한다. 4개 날짜의 시간 변경을 적용한다. 실제 취소 여부나 관중 수는 입력에 쓰지 않는다.
3. data 폴더의 기존 야간 승차 집계와 결합해 merged.csv를 만든다. 날짜, 승차 합계, KBO 25개 열을 기존 연구 입력에서 계산한 SHA-256과 비교한다. 달력 변수와 모델 학습은 후속 단계다.

### 원본부터 다시 확인할 때

- 지하철 원본은 별도 제공된 Jonghap_2023_2026H1.zip의 01_원본 폴더를 station218.py 옆에 놓고 아래 명령을 실행한다. 새로 받은 경우 01_원본 아래 2023, 2024, 2025, 2026_상반기_승객유형별 폴더에 각각 원본 CSV 하나씩 둔다.
- KBO 원본 10개는 raw 폴더에 있다. 아래는 단계별 실행 명령이다. 지하철 원본이 없으면 첫 줄은 생략한다.

~~~bash
python station218.py
python -m pip install pypdf python-docx
python prepare_initial_schedule.py --source-dir raw --out data
python extract_remaining_schedule.py --source-dir raw
python extract_2026.py
python run.py
~~~

run.py는 새로 생성된 승차 집계가 있으면 기존 입력과 대조한다. 보관된 원본 해시는 data/kbo_initial_extraction_audit.csv와 sources/remaining_extraction_audit.json에 있다. 재추출 전에 보관본을 따로 복사해 해시를 대조한다.

**재현 한계** 개별 변경 공지 수집과 판독은 수작업이며 보관된 변경 기록과 시각 추정 규칙을 사용한다. 최초 편성 건수는 실제 개최 건수와 다를 수 있다.
