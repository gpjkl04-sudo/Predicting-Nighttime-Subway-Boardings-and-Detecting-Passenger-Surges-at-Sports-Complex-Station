'use strict';
const $=id=>document.getElementById(id),E=globalThis.ForecastEngine,M=globalThis.DAY1_MODEL;
const fmt=n=>Math.round(n).toLocaleString('ko-KR');let target=E.tomorrow(),schedule=null,last=null,scenario=null,requestId=0;

function fresh(){const age=schedule?Date.now()-Date.parse(schedule.collected_at):Infinity;return schedule?.date===target&&schedule.status==='ok'&&Number.isFinite(age)&&age>=-60000&&age<=7200000;}
function download(name,text,type){const url=URL.createObjectURL(new Blob([text],{type})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}

function dates(){if($('page-replay').hidden)$('target').textContent=target;$('heroDate').textContent=target+' · 다음 날 20:00~24:00';if($('page-replay').hidden)$('cutoff').textContent='연구 기준 시점: '+E.previousDay(target)+' 22:00 KST';const th=M.weekday_threshold[E.dateParts(target).dow];$('threshold').textContent=fmt(th)+'명';$('alarmline').textContent=fmt(th*Number($('multiplier').value))+'명';$('alarmcaption').textContent='급증 기준 × '+$('multiplier').value;}


function render(r){last=r;$('prediction').innerHTML=fmt(r.prediction)+'<span>명</span>';$('status').textContent=r.alarm?'급증 경보':'경보 없음';$('status').style.color=r.alarm?'#b84b32':'#24814d';$('heroMessage').textContent='달력 + 조회 시점의 잠실 일정';$('export').disabled=false;
 const max=Math.max(r.prediction,r.threshold)*1.2||1,x=v=>100+v/max*600;$('chart').innerHTML=`<text x="8" y="80" fill="#617087" font-size="14">예측 인원</text><rect x="100" y="50" width="${Math.max(1,x(r.prediction)-100)}" height="45" fill="#316bc2"/><line x1="${x(r.threshold)}" x2="${x(r.threshold)}" y1="20" y2="140" stroke="#8b98ac" stroke-width="2"/><line x1="${x(r.alarm_line)}" x2="${x(r.alarm_line)}" y1="20" y2="140" stroke="#d5922d" stroke-dasharray="5 5" stroke-width="2"/><text x="100" y="165" fill="#617087">0명</text><text x="${x(r.prediction)}" y="115" fill="#316bc2" text-anchor="end">${fmt(r.prediction)}명</text>`;$('chart').setAttribute('aria-label','예측 '+fmt(r.prediction)+'명, 경보선 '+fmt(r.alarm_line)+'명');
 const rows=[['예측 대상',target+' · 20~24시'],['잠실 정규시즌',r.input.games.map(g=>g.away+' vs '+g.home+' '+g.time).join(' · ')||'경기 없음'],['모델','M0 · HGB 75분위 회귀 · 730일 학습']];$('summary').className='rows';$('summary').replaceChildren(...rows.map(([a,b])=>{const div=document.createElement('div');div.className='row';const label=document.createElement('span'),value=document.createElement('b');label.textContent=a;value.textContent=b;div.append(label,value);return div;}));}
function scenarios(){const count=Number($('scenarioCount').value),games=count?[{home:'LG',away:'두산',time:'18:30',estimated:false}]:[];scenario=E.predict(M,{date:target,games},Number($('multiplier').value));scenario.type='hypothetical_next_day_schedule';$('scenarioRows').replaceChildren();const tr=document.createElement('tr');for(const value of [target,count+'경기',fmt(scenario.prediction)+'명',scenario.alarm?'급증 경보':'경보 없음']){const td=document.createElement('td');td.textContent=value;tr.append(td);}$('scenarioRows').append(tr);}
function calculate(){
 dates();scenarios();last=null;$('export').disabled=true;
 if(!fresh()){
 $('prediction').textContent='—';$('status').textContent=schedule?'예측 보류':'조회 중';
 $('heroMessage').textContent=schedule?'유효한 일정을 확인하지 못했습니다. 가상 경기 비교는 가능합니다.':'잠실 정규시즌 일정을 확인하고 있습니다.';
 $('summary').textContent='조회한 일정이 있어야 계산할 수 있습니다.';$('chart').replaceChildren();return}
 const r=E.predict(M,{date:target,games:schedule.games},Number($('multiplier').value));r.type='M0_schedule_forecast';r.schedule=schedule;render(r);
}
function showSchedule(){$('scheduleState').textContent=schedule?.status==='ok'?'연결 완료':schedule?'확인 필요':'조회 중';$('scheduleQuick').textContent=schedule?.message||'공식 일정 조회 중';$('scheduleMessage').textContent=schedule?.message||'공식 일정 조회 중';$('scheduleMeta').textContent=schedule?.collected_at?'대상 '+target+' · 조회 '+new Date(schedule.collected_at).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' KST · 조회 시점 등록 일정':'조회 실패는 경기 없음으로 판단하지 않습니다.';$('scheduleGames').replaceChildren();for(const g of [...(schedule?.games||[]),...(schedule?.other_games||[])]){const row=document.createElement('div');row.className='row';row.textContent=g.away+' vs '+g.home+' · '+(g.time||'시각 미정');$('scheduleGames').append(row);}}
async function loadSchedule(){const id=++requestId,day=target;schedule=null;calculate();showSchedule();$('refreshSchedule').disabled=true;try{let response=await fetch(location.protocol==='file:'?'https://jonghap-night-boarding-results.gpjkl04.chatgpt.site/api/schedule':new URL('api/schedule',document.baseURI),{cache:'no-store',signal:AbortSignal.timeout(55000)});if(response.status===404)response=await fetch(new URL('data/schedule.json',document.baseURI),{cache:'no-store'});if(!response.ok)throw Error('조회 실패');const data=await response.json();if(id!==requestId||day!==target)return;if(data.date!==target||!Array.isArray(data.games)||data.status==='ok'&&!(Date.now()-Date.parse(data.collected_at)>=-60000&&Date.now()-Date.parse(data.collected_at)<=7200000))throw Error('일정 날짜 오류');schedule=data;showSchedule();calculate();}catch(e){if(id!==requestId)return;schedule={date:target,status:'unavailable',games:[],message:'공식 일정 확인 불가 · 예측 보류'};showSchedule();calculate();}finally{if(id===requestId)$('refreshSchedule').disabled=false;}}

$('multiplier').onchange=()=>{$('mobileMultiplier').value=$('multiplier').value;sample();calculate()};$('scenarioCount').onchange=calculate;

$('export').onclick=()=>{if(last&&fresh())download('M0_'+target+'.json',JSON.stringify({forecast:last,scenario},null,2),'application/json');else loadSchedule()};
function selectTab(name){$('page-replay').hidden=name!=='replay';$('liveInfo').hidden=name==='replay';$('targetCaption').textContent=name==='replay'?'과거 예측 대상일':'다음 날 예측 대상일';if(name==='replay')sample();else dates();document.querySelectorAll('[data-tab]').forEach(b=>{const on=b.dataset.tab===name;b.setAttribute('aria-selected',String(on));b.tabIndex=on?0:-1;});document.querySelectorAll('[data-page]').forEach(p=>p.hidden=p.dataset.page!==name);}
document.querySelectorAll('[data-tab]').forEach(b=>{b.onclick=()=>selectTab(b.dataset.tab);b.onkeydown=e=>{const tabs=[...document.querySelectorAll('[data-tab]')],i=tabs.indexOf(b);const offset=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;if(!offset)return;e.preventDefault();const next=tabs[(i+offset+tabs.length)%tabs.length];selectTab(next.dataset.tab);next.focus();};});$('openSchedule').onclick=()=>{selectTab('schedule');$('tab-schedule').focus();};$('refreshSchedule').onclick=loadSchedule;
function tick(){$('clock').textContent=new Date().toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' KST';const day=E.tomorrow();if(day!==target||last&&!fresh()){target=day;loadSchedule()}}


// Isolate the historical replay from the live schedule.
const archive=globalThis.D1_REPLAY, sampleCounts=new Map(Object.entries(archive.counts));
function sample(){
  const control=$('sampleDate'),date=control.value,panel=$('samplePanel');
  $('priorDay').disabled=!date||date<=control.min;
  $('nextDay').disabled=!date||date>=control.max;
  $('autoExtras').hidden=!Object.hasOwn(archive.games,date);
  if($('autoExtras').hidden){
    if(!$('page-replay').hidden){$('target').textContent='날짜 확인 필요';$('cutoff').textContent='';}
    panel.textContent='2025년 1월 1일부터 2026년 6월 30일 사이를 선택해 주세요.';
    return;
  }
  if(!$('page-replay').hidden){$('target').textContent=date;$('cutoff').textContent='연구 기준 시점: '+E.previousDay(date)+' 22:00 KST';}
  const games=archive.games[date];
  const r=E.predict(M,{date,games},Number($('multiplier').value));
  const actual=sampleCounts.get(date),surge=actual>r.threshold;
  const outcome=r.alarm?(surge?'급증 포착':'오경보'):(surge?'급증 놓침':'일반일');
  const title=document.createElement('div');title.className='sample-title';
  const day=document.createElement('b'),result=document.createElement('span');
  day.textContent=date+' ('+'월화수목금토일'[E.dateParts(date).dow]+')';
  result.textContent=(r.alarm?'경보 발생':'경보 없음')+' · '+outcome;
  result.style.color=surge===r.alarm?'#167348':'#b04522';
  title.append(day,result);
  const bars=document.createElement('div');bars.className='sample-grid';
  const max=Math.max(actual,r.prediction,1);
  for(const [name,value,color] of [['예측 승차 인원',r.prediction,'#316bc2'],['실제 승차 인원',actual,'#218254']]){
    const div=document.createElement('div'),label=document.createElement('span'),num=document.createElement('strong'),rail=document.createElement('i'),bar=document.createElement('em');
    label.textContent=name;num.textContent=fmt(value)+'명';num.style.color=color;
    bar.style.background=color;bar.style.width=100*value/max+'%';rail.append(bar);
    div.append(label,num,rail);bars.append(div);
  }
  panel.replaceChildren(title,bars);
  const game=games.map(g=>g.away+' vs '+g.home+' '+g.time+(g.estimated?' (추정)':'')).join(' · ');
  for(const [key,value] of [['잠실 정규시즌 일정',game||'경기 없음'],['예측 오차',fmt(Math.abs(actual-r.prediction))+'명'],['급증 기준',fmt(r.threshold)+'명'],['경보선 ('+r.multiplier+'배)',fmt(r.alarm_line)+'명'],['예측 기준 시점',E.previousDay(date)+' 22:00']]){
    const el=document.createElement('div'),label=document.createElement('span'),v=document.createElement('b');
    el.className='sample-line row';label.textContent=key;v.textContent=value;
    el.append(label,v);panel.append(el);
  }
  const rows=$('autoGames');rows.replaceChildren();r.type='historical_M0';
  const comparisons=[[],[{home:'LG',away:'두산',time:'18:30',estimated:false}]].map((games,i)=>{
    const pred=E.predict(M,{date,games},r.multiplier);
    const row=document.createElement('div');row.className='sample-line';
    const num=document.createElement('b'),status=document.createElement('span');
    num.textContent=fmt(pred.prediction)+'명';
    status.textContent=pred.alarm?'급증 경보':'경보 없음';
    if(pred.alarm)status.style.color='#ae391c';
    row.append(i?'1경기':'경기 없음',num,status);rows.append(row);
    return {games,pred};
  });
  const diff=Math.round(comparisons[1].pred.prediction)-Math.round(comparisons[0].pred.prediction);
  $('autoDelta').textContent=diff?'1경기일 때 예상 승차 인원이 '+fmt(Math.abs(diff))+'명 더 '+(diff>0?'많습니다.':'적습니다.'):'두 조건의 예상 승차 인원이 같습니다.';
  $('saveSample').onclick=()=>download('forecast_'+date+'.json',JSON.stringify({date,model:M.model_id,cutoff:E.previousDay(date)+' 22:00 KST',games,forecast:r,actual,outcome,comparisons},null,2),'application/json');
}
$('mobileMultiplier').onchange=()=>{$('multiplier').value=$('mobileMultiplier').value;$('multiplier').onchange();};
$('sampleDate').oninput=sample;
for(const [id,delta] of [['priorDay',-1],['nextDay',1]])$(id).onclick=()=>{$('sampleDate').value=E.offsetDay($('sampleDate').value,delta);sample();};
$('tryReplay').onclick=()=>{selectTab('replay');$('tab-replay').focus();};
$('toLive').onclick=()=>{selectTab('forecast');$('tab-forecast').focus();};
const chosen=new URLSearchParams(location.search).get('date');if(Object.hasOwn(archive.games,chosen))$('sampleDate').value=chosen;selectTab('replay');tick();setInterval(tick,1000);loadSchedule();

window.addEventListener('hashchange',()=>{if(location.hash==='#forecast')selectTab('replay');});