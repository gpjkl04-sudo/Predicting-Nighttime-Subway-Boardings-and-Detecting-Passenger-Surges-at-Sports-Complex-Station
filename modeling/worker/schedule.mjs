/** Official KBO schedule adapter. Unknown/unavailable is never converted to zero games. */
export const SOURCE_URL = 'https://www.koreabaseball.com/Schedule/Schedule.aspx';
const KBO = 'https://www.koreabaseball.com';
const TEAMS = ['LG','두산','KIA','KT','NC','SSG','롯데','삼성','키움','한화'];
export function tomorrowKst(now = new Date()) {
  const day = new Intl.DateTimeFormat('sv-SE', {timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit'}).format(now);
  const d = new Date(day+'T00:00:00Z'); d.setUTCDate(d.getUTCDate()+1); return d.toISOString().slice(0,10);
}
function text(html) {
  return String(html??'').replace(/<[^>]*>/g,' ').replace(/&nbsp;|&#160;/g,' ').replace(/&amp;/g,'&').replace(/\s+/g,' ').trim();
}
export function parseSchedule(payload, date) {
  if (!payload || !Array.isArray(payload.rows)) throw Error('KBO 일정 응답 형식 변경');
  if (payload.result_cd && !['0','200','SUCCESS'].includes(String(payload.result_cd))) throw Error('KBO 응답 오류');
  const target = date.slice(5).replace('-','.'); let currentDay = null;
  let remaining = 0; const games = [];
  for (const item of payload.rows) {
    if (!item || !Array.isArray(item.row)) throw Error('KBO 일정 행 형식 변경');
    const cells = item.row;
    // An explicitly empty table row is allowed; any unexpected real row fails closed.
    if (cells.length === 1 && /경기가 없습니다|경기 일정이 없습니다|일정이 없습니다/.test(text(cells[0].Text))) continue;
    const dayCell = cells.find(c=>String(c.Class??'').split(/\s+/).includes('day'));
    if (dayCell) {
      const match = text(dayCell.Text).match(/^(\d{2}\.\d{2})\s*\(/);
      if (!match) throw Error('KBO 날짜 형식 변경');
      currentDay = match[1]; remaining = Number(dayCell.RowSpan||1);
      if (!Number.isInteger(remaining) || remaining<1) throw Error('KBO 날짜 행 범위 오류');
    } else if (!currentDay || remaining<=0) throw Error('KBO 날짜 구분 누락');
    remaining--;
    const data = cells.filter(c=>c!==dayCell);
    if (data.length!==8) throw Error('KBO 일정 열 구성 변경');
    const timeCell = data[0], playCell = data[1], stadium = text(data[6].Text);
    if (!String(timeCell.Class??'').split(/\s+/).includes('time') || !String(playCell.Class??'').split(/\s+/).includes('play') || !stadium) throw Error('KBO 필수 열 누락');
    if (currentDay!==target || stadium!=='잠실') continue;
    const note = text(data[7].Text);
    // Future official cancellations are excluded only as reported at collection time.
    if (/취소|노게임|연기/.test(note)) continue;
    // Team spans outside the score block: away then home. Scores are never inputs.
    const matchup = String(playCell.Text).replace(/<em\b[^>]*>[\s\S]*?<\/em>/gi,'');
    const names = [...matchup.matchAll(/<span\b[^>]*>([\s\S]*?)<\/span>/gi)].map(m=>text(m[1])).filter(t=>TEAMS.includes(t));
    if (names.length!==2 || names[0]===names[1]) throw Error('KBO 대진 확인 불가');
    const time = text(timeCell.Text).match(/^(\d{2}:\d{2})$/)?.[1]??null;
    games.push({home:names[1],away:names[0],time,estimated:false,stadium:'잠실',note});
  }
  return games;
}
export async function loadSchedule(date, fetcher=fetch, now=new Date()) {
  const common = {leId:'1',seasonId:date.slice(0,4),gameMonth:date.slice(5,7),teamId:''};
  async function post(path, params) {
    const response = await fetcher(KBO+path, {method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded; charset=UTF-8','Referer':SOURCE_URL,'X-Requested-With':'XMLHttpRequest','User-Agent':'Mozilla/5.0'},body:new URLSearchParams(params),signal:AbortSignal.timeout(15000)});
    if (!response.ok) throw Error('KBO 연결 오류 ('+response.status+')');
    const raw = (await response.text()).replace(/^\uFEFF/,'');
    try { return JSON.parse(raw); } catch { throw Error('KBO 일정 응답을 해석할 수 없습니다.'); }
  }
  const years = await post('/ws/Controls.asmx/GetYearList', {srIdList:'0,9,6'});
  if (!Array.isArray(years) || !years.every(y=>y && /^\d{4}$/.test(String(y.value)))) throw Error('KBO 연도 목록 형식 변경');
  const base = {date,source:'KBO 공식 일정',source_url:SOURCE_URL,collected_at:now.toISOString(),basis:'collection_time_not_fixed_22_snapshot'};
  if (!years.some(y=>String(y.value)===date.slice(0,4))) return {...base,status:'unpublished',games:[],message:'해당 연도 일정 미발표·확인 불가'};
  const [regular, other] = await Promise.all([
    post('/ws/Schedule.asmx/GetScheduleList',{...common,srIdList:'0,9,6'}),
    post('/ws/Schedule.asmx/GetScheduleList',{...common,srIdList:'1,3,4,5,7,8'})
  ]);
  const games = parseSchedule(regular,date), otherGames = parseSchedule(other,date);
  if (otherGames.length) return {...base,status:'unsupported',games,other_games:otherGames,message:'잠실 비정규시즌 경기 있음 · 현재 예측 모델 적용 범위 밖'};
  if (games.some(g=>!g.time)) return {...base,status:'incomplete',games,message:'예정 경기는 있으나 시작 시각 미확정'};
  if (games.length>2 || games.some(g=>!['LG','두산'].includes(g.home))) return {...base,status:'incomplete',games,message:'모델 입력 범위와 다른 대진'};
  return {...base,status:'ok',games,month_rows:regular.rows.length,message:games.length?`잠실 정규시즌 ${games.length}경기 예정`:'등록된 잠실 경기 없음'};
}

/** Batch D+2..D+6 queries; repeated year/month requests share one upstream call. */
export function originKst(now=new Date()) {
  return new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit'}).format(now);
}
export function addDays(day,n) { const d=new Date(day+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10); }
export function forecastDates(now=new Date()) { const origin=originKst(now);return [2,3,4,5,6].map(horizon=>({horizon,date:addDays(origin,horizon)})); }
export async function loadSchedules(fetcher=fetch,now=new Date()) {
  const pending=new Map();
  async function shared(url,options) {
    const key=url+'?'+String(options.body);
    if(!pending.has(key))pending.set(key,(async()=>{const r=await fetcher(url,options);return {status:r.status,headers:[...r.headers],body:await r.text()};})());
    const r=await pending.get(key);return new Response(r.body,{status:r.status,headers:r.headers});
  }
  const results=await Promise.all(forecastDates(now).map(async({horizon,date})=>{
    try{return {horizon,...await loadSchedule(date,shared,now)};}
    catch{return {horizon,date,status:'unavailable',games:[],source_url:SOURCE_URL,collected_at:now.toISOString(),message:'공식 일정 조회 실패 · 경기 없음으로 판단하지 않음'};}
  }));
  return {forecast_origin:originKst(now),collected_at:now.toISOString(),basis:'collection_time_not_fixed_22_snapshot',results};
}
