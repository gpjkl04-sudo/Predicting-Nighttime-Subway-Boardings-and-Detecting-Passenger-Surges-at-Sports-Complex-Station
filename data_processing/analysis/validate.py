"""Cross-check the 78 validation runs and the separate fixed-setting comparison."""
from experiment import R, OUT, score, pd, np, joblib
from features import groups, GROUPS, OUT as dest
import shutil

def validate():
    groups()
    ext = R / 'extension'
    table = pd.read_csv(ext/'comparison78.csv')
    ref = pd.read_csv(R/'reference/comparison78.csv')
    pd.testing.assert_frame_equal(table,ref,rtol=1e-8,atol=1e-7)
    daily = pd.concat([pd.read_csv(OUT/'stage2_daily_2025.csv'),pd.read_csv(ext/'extra_daily.csv')])
    cv = pd.concat([pd.read_csv(OUT/'all_cv_configs_2024.csv'),pd.read_csv(ext/'cv.csv')])
    assert len(table) == 78 and table.groupby('model').group.nunique().eq(13).all()
    assert len(daily) == 365*78
    for row in table.itertuples():
        options = cv[(cv.model==row.model)&(cv.group==row.group)]
        assert len(options)==2
        best = options.sort_values(['F1','MAE','cfg'],ascending=[False,True,True]).iloc[0]
        assert row.cfg == best.cfg and len(GROUPS[row.group]) == row.feature_count
        block = daily[(daily.model==row.model)&(daily.group==row.group)]
        assert list(block.date)==list(pd.date_range('2025-01-01','2025-12-31').strftime('%Y-%m-%d'))
        for key,value in score(block).items():
            np.testing.assert_allclose(value,getattr(row,key),atol=1e-7,rtol=1e-8)
    baseline = table.loc[(table.model=='Ridge') & (table.group=='A'),'MAE'].item()
    eligible = (table.recall>=.6)&(table.MAE<=.95*baseline)
    assert eligible.equals(table.eligible)
    best = table[eligible].sort_values(['F1','MAE'],ascending=[False,True]).iloc[0]
    assert (best.model,best.group,best.cfg)==('HGB_Q75','M',0)
    df = pd.read_csv(ext/'report_daily.csv')
    pd.testing.assert_frame_equal(df,pd.read_csv(R/'reference/report_daily.csv'),rtol=1e-9,atol=1e-6)
    assert len(df)==546 and np.array_equal(df.M0,df.B0)
    bundle = joblib.load(ext/'M0.joblib')
    assert bundle['features']==GROUPS['M']
    x = pd.read_csv(dest/'M0_inputs.csv',index_col=0).loc[df.date]
    np.testing.assert_allclose(np.maximum(0,bundle['model'].predict(x.to_numpy())),df.M0,atol=1e-6)
    rows=[]
    for year,part in df.groupby(df.date.str[:4]):
        for key in ['B1','B0','M0']:
            rows.append(dict(period='2026H1' if year=='2026' else year,variant=key,
                             features=len(GROUPS[key[0]]),**score(part.assign(prediction=part[key]))))
    pd.DataFrame(rows).to_csv(dest/'B1_B0_M0.csv',index=False,encoding='utf-8-sig')
    for file in [OUT/'stage1_screening.csv',ext/'comparison78.csv',ext/'fixed.csv',
                 ext/'bootstrap.csv',ext/'report_daily.csv',ext/'permutation_M0.csv']:
        shutil.copyfile(file,dest/file.name)
    cv.drop(columns='fit_seconds').to_csv(dest/'cv_2024.csv',index=False)
    print('PASS: 78 candidates, 546 daily predictions, M0 feature order and scores')

if __name__ == '__main__':
    validate()
