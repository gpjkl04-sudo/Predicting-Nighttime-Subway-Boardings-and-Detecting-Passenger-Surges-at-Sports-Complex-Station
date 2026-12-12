import http from 'node:http';
import {readFile} from 'node:fs/promises';
const source=await readFile(new URL('../dist/server/index.js',import.meta.url),'utf8');
const {default:worker}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
http.createServer(async(req,res)=>{try{const request=new Request('http://localhost'+req.url,{method:req.method});const response=await worker.fetch(request,{}, {waitUntil:()=>{}});res.writeHead(response.status,Object.fromEntries(response.headers));res.end(Buffer.from(await response.arrayBuffer()));}catch(e){res.writeHead(500);res.end('Preview error');console.error(e);}}).listen(Number(process.env.PORT||3000),'0.0.0.0',()=>console.log('Worker preview ready'));
