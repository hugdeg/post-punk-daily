const ORIGIN='https://post-punk-daily.deghorain.com';
const MAX=2048;
const headers={
  'Access-Control-Allow-Origin':ORIGIN,
  'Access-Control-Allow-Methods':'POST, OPTIONS',
  'Access-Control-Allow-Headers':'content-type,apikey',
  'Access-Control-Expose-Headers':'X-PPD-Intake',
  'Vary':'Origin',
  'Content-Type':'application/json; charset=utf-8',
  'Cache-Control':'no-store',
  'X-Content-Type-Options':'nosniff'
};
const response=(status,body)=>new Response(status===204?null:JSON.stringify(body),{status,headers:{...headers,...(status===429?{'Retry-After':'60'}:{})}});

export function validate(body){
  if(!body||typeof body!=='object'||Array.isArray(body)||Object.keys(body).some(k=>!['name','url','nickname','website'].includes(k)))return null;
  if(typeof body.name!=='string'||typeof body.url!=='string'||typeof body.website!=='string'||typeof body.nickname!=='string')return null;
  if(body.website!=='')return {trap:true};
  const nickname=body.nickname.normalize('NFC').trim().replace(/ +/g,' ');
  if(nickname.length<2||nickname.length>32||! /^[\p{L}\p{N}][\p{L}\p{N} _-]*$/u.test(nickname)||! /\p{L}/u.test(nickname))return null;
  const name=body.name.normalize('NFC').trim().replace(/ +/g,' ');
  if(name.length<1||name.length>120||/[\p{Cc}\p{Cf}<>]/u.test(name)||!/[\p{L}\p{N}]/u.test(name))return null;
  let url=body.url.trim();
  if(url){
    if(url.length>512||/[\p{Cc}\p{Cf}\s<>]/u.test(url))return null;
    try{
      const u=new URL(url),host=u.hostname.toLowerCase();
      if(u.protocol!=='https:'||u.username||u.password||u.port||!host.includes('.')||!/[a-z]/.test(host)||!/^([a-z0-9-]+\.)+[a-z0-9-]+$/.test(host)||/\.(local|localhost|internal|test|invalid|example|onion)$/.test(host)||/^\d+\.\d+\.\d+\.\d+$/.test(host)||u.searchParams.size>20)return null;
      if([...u.searchParams.keys()].some(k=>/^(token|access_token|key|api_key|password|auth|signature|secret)$/i.test(k)))return null;
      u.hash=''; url=u.href;if(url.length>512)return null;
    }catch{return null;}
  }
  return {name,url:url||null,nickname};
}
async function boundedJSON(req){
  if(!/^application\/json(?:\s*;|$)/i.test(req.headers.get('content-type')||''))return {status:415};
  const len=Number(req.headers.get('content-length')||0);
  if(!Number.isFinite(len)||len<0||len>MAX)return {status:413};
  if(!req.body)return {status:400};
  const reader=req.body.getReader(), chunks=[];let total=0;
  try{
    while(true){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;if(total>MAX){await reader.cancel();return {status:413};}chunks.push(value);}
    const bytes=new Uint8Array(total);let offset=0;for(const c of chunks){bytes.set(c,offset);offset+=c.byteLength;}
    return {body:JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes))};
  }catch{return {status:400};}finally{reader.releaseLock();}
}
export async function finishSubmission(state,notify,waitUntil){
  if(state!=='created')return state;
  // Notification failure never changes the already committed submission result.
  const delivery=Promise.resolve().then(notify).catch(()=>{});
  if(typeof waitUntil==='function'){try{waitUntil(delivery)}catch{await delivery}}
  else await delivery;
  return 'accepted';
}
export function createHandler(submit,{enabled=true}={}){
  return async req=>{
    // Origin is a browser boundary, not authentication. Quotas are always enforced server-side.
    if(req.headers.get('origin')!==ORIGIN)return response(403,{error:'forbidden'});
    if(req.method==='OPTIONS')return new Response(null,{status:204,headers:{...headers,'X-PPD-Intake':enabled?'open':'closed'}});
    if(req.method!=='POST')return response(405,{error:'method'});
    const parsed=await boundedJSON(req);if(parsed.status)return response(parsed.status,{error:'invalid'});
    const data=validate(parsed.body);if(!data)return response(400,{error:'invalid'});
    if(data.trap)return response(202,{ok:true}); // bot trap; no write, no email
    if(!enabled)return response(503,{error:'unavailable'});
    try{
      const result=await submit(data,req);
      if(result==='accepted')return response(202,{ok:true});
      if(result==='limited')return response(429,{error:'limited'});
      return response(503,{error:'unavailable'});
    }catch{return response(503,{error:'unavailable'});}
  }
}
