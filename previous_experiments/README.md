# 이전 실험 보관용

최종 1일 뒤 예측과 분리한 이전 코드다. 과거 실험의 A·B 명칭은 최종 모델명과 다르다. 최종 발표 지표는 modeling 폴더와 팀 보고서를 사용한다. 각 실험 폴더에서 실행하며 출력에는 새 폴더를 사용한다.

- lag_ablation 폴더에서 python compare.py --source inputs --out rerun 으로 2~6일 뒤 예측의 과거 실적 제거 범위를 비교한다. inputs는 이 실험을 위해 추린 당시 입력과 참조 결과다.
- kbo_d1 폴더에서 python train.py rerun, python study.py rerun, python checks.py rerun 순서로 과거 실적 포함 모델의 경보 조정과 변수 기여도를 점검한다.
