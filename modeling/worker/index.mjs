// Built by scripts/build_worker.py. Assets and adapter are embedded at build time.
import {loadSchedule,tomorrowKst,loadSchedules,forecastDates,originKst,SOURCE_URL} from './schedule.mjs';
let recentSchedule = null;
let recentBatch = null;
export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (!['GET','HEAD'].includes(request.method)) return new Response('Method not allowed',{status:405});
    if (url.pathname==='/api/schedules') {
      const origin=originKst();
      if(recentBatch && recentBatch.origin===origin && Date.now()-recentBatch.time<180000)return Response.json(recentBatch.data,{headers:{'Cache-Control':'public, max-age=180','Access-Control-Allow-Origin':'*'}});
      const data=await loadSchedules();
      if(data.results.some(r=>r.status==='ok'))recentBatch={origin,time:Date.now(),data};
      return Response.json(data,{headers:{'Cache-Control':'no-store','Access-Control-Allow-Origin':'*','X-Content-Type-Options':'nosniff'}});
    }
    if (url.pathname==='/api/schedule') {
      const date = tomorrowKst();
      if (url.searchParams.has('date') && url.searchParams.get('date')!==date) return Response.json({status:'error',message:'다음날 일정만 조회할 수 있습니다.'},{status:400});
      // Isolate-local cache works in Sites dispatch Workers; caches.default is unavailable.
      if (recentSchedule && recentSchedule.date===date && Date.now()-recentSchedule.time<180000) {
        return Response.json(recentSchedule.data,{headers:{'Cache-Control':'public, max-age=180','Access-Control-Allow-Origin':'*'}});
      }
      try {
        const data = await loadSchedule(date);
        const response = Response.json(data,{headers:{'Cache-Control':'public, max-age=180','Access-Control-Allow-Origin':'*','X-Content-Type-Options':'nosniff'}});
        if (data.status==='ok') recentSchedule={date,time:Date.now(),data};
        return response;
      } catch(error) {
        console.error('schedule_lookup_failed',error.message);
        return Response.json({date,status:'unavailable',games:[],message:'KBO 일정 조회에 실패했습니다. 경기 없음으로 판단하지 않습니다.',source_url:SOURCE_URL},{status:503,headers:{'Cache-Control':'no-store','Access-Control-Allow-Origin':'*'}});
      }
    }
    const path = url.pathname==='/'?'/index.html':url.pathname;
    let asset = ASSETS[path];
    if(!asset){try{asset=ASSETS[decodeURIComponent(path)]}catch{return new Response('Bad path',{status:400})}}
    if (!asset) return new Response('Not found',{status:404});
    const body = asset.binary?Uint8Array.from(atob(asset.body),c=>c.charCodeAt(0)):asset.body;
    return new Response(request.method==='HEAD'?null:body,{headers:{'Content-Type':asset.type,...(path==='/next_night_standalone.html'?{'Content-Disposition':'attachment; filename="next_night_standalone.html"'}:{}),'Cache-Control':'public, max-age=60','X-Content-Type-Options':'nosniff'}});
  }
};
