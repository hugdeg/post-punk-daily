// RFC 8292 VAPID, empty payload: no user or artist information leaves the project.
const enc=new TextEncoder();
const b64=bytes=>btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
export function permittedEndpoint(value){
 if(typeof value!=='string'||value.length>2048)return null;
 try{const u=new URL(value);const host=u.hostname;
  if(u.protocol!=='https:'||u.port||u.username||u.password||u.hash||u.search||u.pathname.length<9)return null;
  if(!(host==='web.push.apple.com'||host==='fcm.googleapis.com'||host==='updates.push.services.mozilla.com'||/^[a-z0-9-]+\.push\.apple\.com$/.test(host)))return null;
  return u.href;
 }catch{return null}
}
const table='ppd_admin_push?id=eq.1';
export async function ensurePushKey(db){
 let rows=await db(table+'&select=public_key');
 if(rows?.length)return rows[0].public_key;
 const pair=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},true,['sign','verify']);
 const public_key=b64(await crypto.subtle.exportKey('raw',pair.publicKey));
 const private_jwk=await crypto.subtle.exportKey('jwk',pair.privateKey);
 await db('ppd_admin_push?on_conflict=id','POST',{id:1,public_key,private_jwk},'resolution=ignore-duplicates,return=minimal');
 rows=await db(table+'&select=public_key');
 if(!rows?.length)throw Error('push key unavailable');
 return rows[0].public_key;
}
export async function signVapid(row,aud,now=Date.now()){
 const exp=Math.floor(now/1000)+12*3600;
 const unsigned=b64(enc.encode(JSON.stringify({typ:'JWT',alg:'ES256'})))+'.'+b64(enc.encode(JSON.stringify({aud,exp,sub:'mailto:post-punk-daily@deghorain.com'})));
 const key=await crypto.subtle.importKey('jwk',row.private_jwk,{name:'ECDSA',namedCurve:'P-256'},false,['sign']);
 const sig=await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},key,enc.encode(unsigned));
 if(sig.byteLength!==64)throw Error('unexpected VAPID signature');
 return {token:unsigned+'.'+b64(sig),expires:new Date(exp*1000).toISOString()};
}
export async function notifyPush(db,send=fetch){
 let result='failed',endpoint=null;
 try{
  const rows=await db(table),row=rows?.[0];
  endpoint=permittedEndpoint(row?.endpoint);
  if(!endpoint)return 'not_registered';
  const aud=new URL(endpoint).origin;
  let token=row.vapid_token;
  if(!token||row.token_origin!==aud||Date.parse(row.token_expires)-Date.now()<60000){
   const signed=await signVapid(row,aud);token=signed.token;
   await db(table,'PATCH',{vapid_token:token,token_origin:aud,token_expires:signed.expires});
  }
  const res=await send(endpoint,{method:'POST',redirect:'error',headers:{Authorization:'vapid t='+token+', k='+row.public_key,TTL:'3600',Urgency:'high'},signal:AbortSignal.timeout(4500)});
  result=res.ok?'accepted':res.status===404||res.status===410?'expired':'failed';
 }catch{result='failed'}
 // Do not leak the capability endpoint or credentials into logs, responses, or visitor data.
 if(endpoint)try{
   const q=new URLSearchParams({id:'eq.1',endpoint:'eq.'+endpoint});
   await db('ppd_admin_push?'+q,'PATCH',{last_attempt_at:new Date().toISOString(),last_result:result,...(result==='expired'?{endpoint:null}:{})});
 }catch{}
 return result;
}
