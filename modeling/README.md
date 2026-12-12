# 2호선 종합운동장역 야간 승차 예측

전날 22시를 기준으로 다음 날 20~24시 승차 합계를 예측한다. 서울교통공사 승차 집계와 KBO 잠실 정규시즌 일정을 사용한다. 학습 구간 요일별 90분위를 실제 급증 기준으로 두고 예측이 기준의 0.9배를 초과하면 경보를 낸다. 일부 경기 시각은 규정 추정이며 당시 일정 공개 시각 전체는 확인되지 않았다.

## 재현 순서

이 폴더에서 Python 3.12, Node.js 22 환경으로 실행한다. 학습과 결과 생성은 로컬 결과 파일을 갱신하므로 실험은 별도 복사본에서 진행한다.

```sh
python -m pip install -r final/base/requirements.txt
python final/base/compare.py
python final/run.py
python final/errors.py
python final/check_research.py
python final/export.py
npm test
python scripts/package_release.py
python scripts/build_worker.py
npm run dev
```

- base/compare.py는 54개 입력의 RF·HGB 및 달력 기준선을 비교한다. input은 가공된 입력이고 reference는 과거 결과 대조용이다. output의 두 CSV는 run.py가 사용하는 참조값이다.
- run.py는 2023년 하반기 분기별, 2024년 반기별 순차 검증을 수행한다. 이후 2023년 1월 1일~2024년 12월 30일 730일로 학습해 2025년과 2026년 상반기를 평가한다. 2025년은 모델 선택에 사용했고 2026년 상반기는 이미 본 잠정 평가 기간이다. 하반기 야간 실측치 부족으로 독립 검증은 미실시했다.
- final/out/metrics.csv의 B는 기존 웹 B1이며 B_RF는 같은 입력의 랜덤포레스트다. A·B·C·D는 HGB 설정 1의 달력, 달력+일정, 달력+실적, 달력+일정+실적이다. C와 D에 전전날 승차량이 포함된다. M0의 순열 중요도는 각 조건별 30회 반복했다. errors.py의 오경보와 놓침 54일은 M0 기준이다.
- check_research.py는 팀 최종 보고서 9~11쪽을 바탕으로 이번에 별도로 작성한 재현 코드다. research_check/metrics.csv에 B1·B0·M0·K0 결과를 저장한다. 팀원의 78조합 탐색 원본과 부트스트랩 실험은 포함하지 않는다. M0는 시각 추정 표시를 뺀 44열과 설정 0을 쓴다. B0와 M0의 546일 예측은 같다. 개선을 시각 추정 표시 제거만의 효과로 해석할 수 없다.
- 웹은 M0(달력 20열과 KBO 24열, HGB 75분위, 트리 100개)이다. export.py는 로컬에서 생성한 M0.joblib을 JS로 변환한다. npm test는 웹 예측·경보를 546일 대조하고 일정 파서를 검사한다. scripts/package_release.py가 dist/next_night_standalone.html과 소스 ZIP을 만든다. 실시간 일정 조회는 네트워크와 제공처의 응답에 의존한다.
- 팀 프로젝트의 기존 구현과 ChatGPT를 이용한 코드 작성·검증을 정리했다. 각 실험의 작성자와 최종 결정을 팀 기록으로 관리한다.
