const a=require('node:assert/strict')
require('../dist/model-day1.js');require('../dist/replay.js');require('../dist/engine.js')
const E=ForecastEngine,M=DAY1_MODEL,R=D1_REPLAY,rows=require('./expected.json')
a.equal(M.feature_count,45);a.equal(rows.length,546)
let max=0
for(const [date,p,q] of rows){
 const input={date,games:R.games[date]},f=E.predict(M,input)
 a.equal(E.features(M,input).length,45);a.ok(Math.abs(q-f.threshold)<1e-6)
 max=Math.max(max,Math.abs(f.prediction-p));a.equal(f.alarm,p>q*.9)
 a.equal(E.predict(M,{...input,actual:999999,history:{lag_2:0}}).prediction,f.prediction)
}
a.ok(max<1e-6);console.log('B parity 546 days, max error',max)
for(const games of [R.games['2026-06-30'],[],[{home:'LG',away:'두산',time:'18:30',estimated:false}]]) console.log(E.predict(M,{date:'2026-06-30',games}).prediction)
