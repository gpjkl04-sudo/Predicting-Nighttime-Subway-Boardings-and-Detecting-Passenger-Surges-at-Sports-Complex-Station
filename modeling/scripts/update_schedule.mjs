/** GitHub Pages batch adapter: publishes a dated schedule file; failures remain explicit. */
import {writeFile,mkdir} from 'node:fs/promises';
import {loadSchedule,tomorrowKst,SOURCE_URL} from '../worker/schedule.mjs';
const date=tomorrowKst();let data;
try{data=await loadSchedule(date);}catch(error){data={date,status:'unavailable',games:[],source_url:SOURCE_URL,collected_at:new Date().toISOString(),message:'일정 조회 실패 · 경기 없음으로 판단하지 않음'};console.error(error.message);}
await mkdir(new URL('../dist/data/',import.meta.url),{recursive:true});
await writeFile(new URL('../dist/data/schedule.json',import.meta.url),JSON.stringify(data,null,2));
console.log(data.status,data.date,data.message);

