import {PGlite} from './restore-lab/node_modules/@electric-sql/pglite/dist/index.js';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const db=new PGlite();
try{
 await db.exec("CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN BYPASSRLS;");
 for(const file of ['20261218163206_post_punk_daily_initial_schema.sql','20261218183738_ppd_atomic_abuse_quotas.sql'])await db.exec(readFileSync('supabase/migrations/'+file,'utf8'));
 await db.exec(readFileSync('supabase/migrations/20261219154745_ppd_visitor_suggestions.sql','utf8'));
 const priv=await db.query("SELECT has_table_privilege('anon','public.ppd_suggestions','SELECT,INSERT,UPDATE,DELETE') AS anon,has_table_privilege('authenticated','public.ppd_suggestions','SELECT,INSERT,UPDATE,DELETE') AS auth,has_function_privilege('anon','public.ppd_submit_suggestion(text,text,text,text)','EXECUTE') AS rpc");
 assert.deepEqual(priv.rows[0],{anon:false,auth:false,rpc:false});
 const net='suggest:n:'+'a'.repeat(64),burst='suggest:m:'+'b'.repeat(64);
 const submit=async(name,url,n=net,b=burst)=>(await db.query('SELECT public.ppd_submit_suggestion($1,$2,$3,$4) AS result',[name,url,n,b])).rows[0].result;
 await db.exec('SET ROLE service_role');
 assert.equal(await submit("A group'; SELECT 1;--",null),'accepted');
 assert.equal(await submit("A group'; SELECT 1;--",null),'accepted');
 assert.equal(await submit('Other',null),'limited');
 assert.equal(await submit('<script>',null),'invalid');
 await db.exec('RESET ROLE');
 assert.equal((await db.query('SELECT count(*)::int AS n FROM public.ppd_suggestions')).rows[0].n,1);
 assert.equal((await db.query("SELECT count(*)::int AS n FROM public.ppd_suggestions WHERE state='pending'")).rows[0].n,1);
 // Exercise global daily cap with distinct network/minute buckets.
 for(let i=0;i<38;i++){const suffix=i.toString(16).padStart(64,'0');assert.equal(await submit('Artist '+i,null,'suggest:n:'+suffix,'suggest:m:'+suffix),'accepted')}
 assert.equal(await submit('Over quota',null,'suggest:n:'+'c'.repeat(64),'suggest:m:'+'d'.repeat(64)),'limited');
 assert.equal((await db.query('SELECT count(*)::int AS n FROM public.ppd_suggestions')).rows[0].n,39);
 const claimed=(await db.query('SELECT * FROM public.ppd_claim_suggestions()')).rows;
 assert.equal(claimed.length,10); assert.equal(new Set(claimed.map(r=>r.batch_id)).size,1);
 assert.equal((await db.query('SELECT * FROM public.ppd_claim_suggestions()')).rows.length,0);
 assert.equal((await db.query("SELECT has_function_privilege('service_role','public.ppd_claim_suggestions()','EXECUTE') AS can_claim")).rows[0].can_claim,false);
 console.log('Database: migration, ACL, parameterized insert, deduplication, per-minute and daily quota passed (synthetic only).');
}finally{await db.close()}
