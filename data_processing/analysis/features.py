"""Export training-fitted design matrix and original column order for all groups."""
from experiment import base, GROUPS, LABELS, INDICES, R, pd, np

OUT = R.parent / 'outputs'
OUT.mkdir(exist_ok=True)

def groups():
    specs = [('K', base.TEAM[:10], 'B에서 홈팀 제외'),
             ('L', [base.G], 'B에서 경기 수 제외'),
             ('M', [base.CTX[-1]], 'B에서 시각 추정 표시 제외')]
    for key, excluded, label in specs:
        GROUPS[key] = [f for f in GROUPS['B'] if f not in excluded]
        LABELS[key] = label
        INDICES[key] = [base.features.index(f) for f in GROUPS[key]]

def export():
    groups()
    raw = base.load()
    merged = pd.read_csv(R.parent/'prep/merged.csv', parse_dates=['date'])
    pd.testing.assert_frame_equal(raw, merged, check_exact=True, check_dtype=False)
    d = base.add_history(raw)
    base.history_check(d)
    train = d[d.date <= '2024-12-30']
    _, state = base.transform(train)
    x, _ = base.transform(d, state)
    assert x.shape == (1277,54) and len(set(base.features)) == 54
    matrix = pd.DataFrame(x, columns=base.features, index=d.date)
    matrix.to_csv(OUT/'features54.csv', encoding='utf-8-sig')
    matrix[GROUPS['M']].to_csv(OUT/'M0_inputs.csv', encoding='utf-8-sig')
    rows = [(g,LABELS[g],len(cols),', '.join(cols)) for g,cols in GROUPS.items()]
    pd.DataFrame(rows,columns=['group','label','count','features']).to_csv(
        OUT/'groups.csv',index=False,encoding='utf-8-sig')
    print('54개 입력변수 및 13개 조합 검증 완료')

if __name__ == '__main__':
    export()
