"""Independent reproduction of selected configurations in the team report, pp. 9–11."""
from pathlib import Path
from base import compare as lib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent


def main():
    data = lib.add_history(lib.load())
    lib.history_check(data)
    train = data[data.date <= '2024-12-30']
    test = data[data.date.between('2025-01-01', '2026-06-30')]
    assert len(train) == 730 and len(test) == 546
    x, state = lib.transform(train)
    z, _ = lib.transform(test, state)
    y = train[lib.Y].to_numpy(dtype=float)
    cutoff = train.groupby(train.date.dt.dayofweek)[lib.Y].quantile(.9)
    daily = pd.DataFrame(dict(date=test.date, actual=test[lib.Y],
                              threshold=test.date.dt.dayofweek.map(cutoff)))
    masks = {'B1': lib.H, 'B0': lib.H, 'M0': lib.H + ['rule_time_uncertainty'],
             'K0': lib.H + lib.TEAM[:10]}
    rows = []
    for name, omitted in masks.items():
        indices = [i for i, f in enumerate(lib.features) if f not in omitted]
        params = dict(lib.C['HGB'])
        if name.endswith('0'):
            params.update(max_iter=100, max_leaf_nodes=7, min_samples_leaf=20)
        model = lib.HistGradientBoostingRegressor(**params)
        model.fit(x[:, indices], y, sample_weight=np.ones(len(y)))
        daily[name] = np.maximum(0, model.predict(z[:, indices]))
        for year, part in daily.groupby(daily.date.dt.year):
            surge = part.actual > part.threshold
            alarm = part[name] > .9 * part.threshold
            tp, fp, fn = (surge & alarm).sum(), (~surge & alarm).sum(), (surge & ~alarm).sum()
            rows.append(dict(model=name, features=len(indices), year=year, TP=tp, FP=fp, FN=fn,
                             recall=tp/(tp+fn), precision=tp/(tp+fp), F1=2*tp/(2*tp+fp+fn),
                             MAE=(part.actual-part[name]).abs().mean()))
    metrics = pd.DataFrame(rows)
    print(metrics.round(4).to_string(index=False))
    print(daily.tail(1).to_string(index=False))
    np.testing.assert_allclose(daily.M0, daily.B0, rtol=0, atol=1e-6)
    for year, tp, fp, fn, mae in [(2025,50,24,8,1603), (2026,31,9,13,1429)]:
        row = metrics[(metrics.model=='M0') & (metrics.year==year)].iloc[0]
        assert (row.TP,row.FP,row.FN,round(row.MAE)) == (tp,fp,fn,mae)
    assert round(daily.M0.iloc[-1]) == 10246
    out = ROOT / 'research_check'
    out.mkdir(exist_ok=True)
    lib.save(metrics, out/'metrics.csv')
    lib.save(daily, out/'daily.csv')


if __name__ == '__main__':
    main()
