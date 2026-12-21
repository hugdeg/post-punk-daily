import assert from 'node:assert/strict';
const endpoint='https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-suggestions', origin='https://post-punk-daily.deghorain.com';
const call=(method,body,orig=origin)=>fetch(endpoint,{method,headers:{Origin:orig,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(15000)});
const preflight=await call('OPTIONS');
assert.equal(preflight.status,204);
assert.equal(preflight.headers.get('X-PPD-Intake'),'open');
assert.equal((await call('POST',{name:'<script>',url:'',nickname:'Synthetic',website:''})).status,400);
assert.equal((await call('POST',{name:'Synthetic',url:'',nickname:'Synthetic',website:'bot'})).status,202);
assert.equal((await call('POST',{name:'Synthetic',url:'',nickname:'Synthetic',website:''},'https://example.com')).status,403);
assert.equal((await call('GET')).status,405);
// No valid non-trapped request in live CI: such a call would create a real proposal.
console.log('PPD_SUGGESTION: open configuration and public boundary checks passed; no database writes or push.');
