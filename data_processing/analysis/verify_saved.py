"""Independent metric calculations, saved models, and original forecast parity."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
from pathlib import Path
import json
import numpy as np
import pandas as pd
import joblib
from sklearn.metrics import precision_score,recall_score,f1_score,mean_absolute_error,root_mean_squared_error
from threadpoolctl import threadpool_limits
import original_preprocessing as base

R=Path(__file__).resolve().parent;O=R/'results'
def main():
    d=base.add_history(base.load());val=d[d.date.dt.year==2025]
    b=joblib.load(O/'all_candidate_models.joblib');x,_=base.transform(val,b['transform'])
    daily=pd.read_csv(O/'stage2_daily_2025.csv');tab=pd.read_csv(O/'stage2_validation_2025.csv')
    maxdiff=0.
    for (name,g),m in b['models'].items():
        z=daily[(daily.model==name)&(daily.group==g)]
        p=np.maximum(m.predict(x[:,b['feature_indices'][g]]),0)
        delta=float(np.max(np.abs(p-z.prediction.to_numpy())))
        maxdiff=max(maxdiff,delta);assert delta<1e-6
        real=z.actual>z.threshold;alarm=p>.9*z.threshold
        row=tab[(tab.model==name)&(tab.group==g)].iloc[0]
        for key,value in dict(F1=f1_score(real,alarm,zero_division=0),recall=recall_score(real,alarm,zero_division=0),
            MAE=mean_absolute_error(z.actual,p),RMSE=root_mean_squared_error(z.actual,p)).items():
            assert abs(row[key]-value)<1e-6,(name,g,key)
        if alarm.any():assert abs(row.precision-precision_score(real,alarm))<1e-9
    # Original full-feature model matches the original daily reference numerically.
    source=base.fit(d[d.date<='2024-12-30'])
    reconstructed=base.predict(source,val,'검증')
    ref=pd.read_csv(R/'reference/followup_predictions_2025.csv')
    original_diff=float(np.max(np.abs(reconstructed.HGB.to_numpy()-ref.prediction.to_numpy())))
    assert original_diff<1e-6
    # The D column order is exactly the original order, for reproducible tie-breaking.
    assert b['feature_indices']['D']==list(range(54))
    # Check selected configs are best on 2024 only, independently of 2025 metrics.
    cv=pd.read_csv(O/'all_cv_configs_2024.csv')
    for row in tab.itertuples():
        sub=cv[(cv.model==row.model)&(cv.group==row.group)].sort_values(['F1','MAE','cfg'],ascending=[False,True,True])
        assert int(sub.iloc[0].cfg)==row.cfg
    sel=json.loads((O/'final_selection_before_2026.json').read_text())
    best=tab[tab.eligible].sort_values(['F1','MAE','model','group','cfg'],ascending=[False,True,True,True,True]).iloc[0]
    assert sel['model']==best.model and sel['group']==best.group
    result={'status':'passed','saved_candidate_models':len(b['models']),
        'all_saved_model_prediction_max_abs_difference':maxdiff,'all_candidate_metrics_independently_verified':True,
        'original_full_model_reference_max_abs_difference':original_diff,
        'original_column_order_preserved':True,'settings_selected_using_2024_only':True,'selection_rule_verified':True}
    (O/'saved_model_verification.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(result)
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
