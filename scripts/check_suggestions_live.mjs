import assert from 'node:assert/strict';
const endpoint='https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-suggestions', origin='https://post-punk-daily.deghorain.com';
const call=(method,body,orig=origin)=>fetch(endpoint,{method,headers:{Origin:orig,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(15000)});
assert.equal((await call('OPTIONS')).status,204);
assert.equal((await call('POST',{name:'<script>',url:'',website:''})).status,400);
assert.equal((await call('POST',{name:'Synthetic',url:'',website:'bot'})).status,202);
assert.equal((await call('POST',{name:'Synthetic',url:'',website:''},'https://example.com')).status,403);
assert.equal((await call('GET')).status,405);
console.log('PPD_SUGGESTION: public boundary checks passed; no database writes or mail.');
