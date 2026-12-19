import {PGlite} from './restore-lab/node_modules/@electric-sql/pglite/dist/index.js';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const db=new PGlite();
try{
 await db.exec("CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN BYPASSRLS;");
 for(const file of ['20261218163206_post_punk_daily_initial_schema.sql','20261218183738_ppd_atomic_abuse_quotas.sql','20261219154745_ppd_visitor_suggestions.sql'])await db.exec(readFileSync('supabase/migrations/'+file,'utf8'));
 await db.exec(readFileSync('supabase/migrations/20261219165730_ppd_suggestion_admin_v2.sql','utf8'));
 const priv=await db.query("SELECT has_function_privilege('service_role','public.ppd_submit_suggestion(text,text,text,text)','EXECUTE') AS old_intake,has_function_privilege('service_role','public.ppd_submit_suggestion_v2(text,text,text,text,text)','EXECUTE') AS new_intake,has_function_privilege('anon','public.ppd_decide_suggestion(uuid,timestamptz,text)','EXECUTE') AS anon,has_function_privilege('authenticated','public.ppd_decide_suggestion(uuid,timestamptz,text)','EXECUTE') AS auth");
 assert.deepEqual(priv.rows[0],{old_intake:false,new_intake:false,anon:false,auth:false});
 const id=(await db.query("INSERT INTO public.ppd_suggestions(artist_name,nickname) VALUES ('Test artist','PunkFan') RETURNING id")).rows[0].id;
 const decision=async(status,checked)=>(await db.query('SELECT public.ppd_decide_suggestion($1,$2,$3) AS result',[id,checked,status])).rows[0].result;
 await db.exec('SET ROLE service_role');
 assert.equal(await decision('accepted',null),false);
 await db.exec('RESET ROLE');
 const checked=(await db.query("UPDATE public.ppd_suggestions SET state='awaiting_validation',checked_at='2026-12-19T15:00:00Z',review='{\"artist\":\"Test artist\",\"listen_url\":\"https://example.com/song\"}' WHERE id=$1 RETURNING checked_at::text",[id])).rows[0].checked_at;
 await db.exec('SET ROLE service_role');
 assert.equal(await decision('accepted','2026-12-19T14:00:00Z'),false);
 assert.equal(await decision('accepted',checked),true);
 assert.equal(await decision('refused',checked),false);
 await db.exec('RESET ROLE');
 const row=(await db.query("SELECT state,decision_at IS NOT NULL AS decided,published_at IS NULL AS queued,nickname FROM public.ppd_suggestions WHERE id=$1",[id])).rows[0];
 assert.deepEqual(row,{state:'accepted',decided:true,queued:true,nickname:'PunkFan'});
 await assert.rejects(db.query("INSERT INTO public.ppd_suggestions(artist_name,nickname) VALUES ('Test 2','<script>')"));
 console.log('Admin: closed intake, role guards, stale approval, single decision, queue, nickname passed.');
}finally{await db.close()}
