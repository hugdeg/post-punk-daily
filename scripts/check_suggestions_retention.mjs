import {PGlite} from './restore-lab/node_modules/@electric-sql/pglite/dist/index.js';
import {readFileSync,readdirSync} from 'node:fs';
import assert from 'node:assert/strict';
const db=new PGlite();
const sql=async(q)=>await db.query(q);
const review=JSON.stringify({artist:"Verified Band",origin:"Rennes",country:"France",official_url:"https://example.com/official",sources:["https://example.com/label"],submitted_artist:"raw",notes:"private detail",needs_identity_review:false});
try {
 await db.exec(`SET TIME ZONE 'UTC'; CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN;
 CREATE SCHEMA auth; CREATE TABLE auth.users(id uuid PRIMARY KEY,email text NOT NULL);
 CREATE FUNCTION auth.jwt() RETURNS jsonb LANGUAGE sql STABLE AS $$ SELECT '{}'::jsonb $$;
 CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT null::uuid $$;
 CREATE SCHEMA cron; CREATE TABLE cron.restore_lab_jobs(id bigint generated always as identity, jobname text, schedule text, command text);
 CREATE FUNCTION cron.schedule(text,text,text) RETURNS bigint LANGUAGE sql AS $$ INSERT INTO cron.restore_lab_jobs(jobname,schedule,command) VALUES ($1,$2,$3) RETURNING id $$;`);
 for(const f of readdirSync('supabase/migrations').filter(x=>/^\d+_.*\.sql$/.test(x)).sort()){
   await db.exec(readFileSync('supabase/migrations/'+f,'utf8').replace(/^\s*create extension if not exists pg_cron;\s*$/im,''));
 }
 // One fixed transaction clock tests exact boundaries; raw input and private pseudonym differ from identity.
 await db.exec('BEGIN');
 const cases=[
 ['refused',200,90,null,100,'refused-due',review],
 ['duplicate',200,89,null,100,'duplicate-recent',review],
 ['failed',200,91,null,100,'failed-due',null],
 ['accepted',300,200,180,210,'published-due',review],
 ['accepted',300,200,179,210,'published-recent',review],
 ['accepted',200,190,null,195,'accepted-FIFO',review],
 ['awaiting_validation',180,null,null,1,'waiting',review],
 ['pending',10,null,null,null,'pending',null],
 ['accepted',240,30,200,50,'inconsistent',review],
 ['refused',200,-1,null,100,'future-decision',review],
 ['refused',200,null,null,100,'missing-date',review],
 ['refused',200,90,30,100,'bad-publication',review],
 ['refused',200,90,null,100,'duplicate-identity',review],
 ['refused',200,90,null,100,'unsafe-review',JSON.stringify({artist:'raw@example.invalid',origin:'Rennes',country:'France',official_url:'https://example.com',sources:['https://example.com']})],
 ['refused',200,90,null,100,'unverified',JSON.stringify({artist:'Unverified',origin:'Rennes',country:'France',official_url:'https://example.com',sources:[],needs_identity_review:true})]
 ];
 for(const [state,created,decision,published,checked,name,rev] of cases){
 await db.query(`INSERT INTO public.ppd_suggestions(artist_name,artist_url,nickname,state,created_at,decision_at,published_at,checked_at,review)
 VALUES($1,'https://example.com/?private=secret','SyntheticNick',$2,now()-$3::int*interval '1 day',now()-$4::int*interval '1 day',now()-$5::int*interval '1 day',now()-$6::int*interval '1 day',$7::jsonb)`,[name,state,created,decision,published,checked,rev]);
 }
 const before=(await sql('SELECT count(*)::int n FROM public.ppd_suggestions')).rows[0].n;
 const preview=(await sql('SELECT ppd_retention_internal.suggestions() result')).rows[0].result;
 assert.equal(preview.deleted,0); assert.equal(preview.classification.candidate_terminal_90d,5); assert.equal(preview.classification.candidate_published_180d,1);
 assert.equal(preview.classification.review_queue_180d,2); assert.equal(preview.classification.review_required,4);
 assert.equal((await sql('SELECT count(*)::int n FROM public.ppd_suggestions')).rows[0].n,before);
 const actual=(await sql('SELECT ppd_retention_internal.suggestions(true) result')).rows[0].result;
 assert.equal(actual.deleted,6); assert.equal(actual.new_identities,2);
 assert.deepEqual((await sql('SELECT * FROM public.ppd_suggestion_identities ORDER BY outcome')).rows,[
 {artist_name:'verified band',origin:'rennes',country:'france',outcome:'accepted'},
 {artist_name:'verified band',origin:'rennes',country:'france',outcome:'refused'}]);
 assert.equal((await sql("SELECT count(*)::int n FROM public.ppd_suggestions WHERE artist_name IN ('accepted-FIFO','waiting','pending','published-recent','duplicate-recent')")).rows[0].n,5);
 assert.equal((await sql('SELECT ppd_retention_internal.suggestions(true) result')).rows[0].result.deleted,0);
 const acl=(await sql(`SELECT bool_and(NOT has_table_privilege(r,'public.ppd_suggestion_identities','SELECT') AND NOT has_table_privilege(r,'public.ppd_suggestion_identities','INSERT') AND NOT has_table_privilege(r,'public.ppd_suggestion_identities','UPDATE') AND NOT has_table_privilege(r,'public.ppd_suggestion_identities','DELETE') AND NOT has_schema_privilege(r,'ppd_retention_internal','USAGE') AND NOT has_function_privilege(r,'ppd_retention_internal.suggestions(boolean)','EXECUTE')) ok FROM unnest(array['anon','authenticated','service_role']) r`)).rows[0].ok; assert.equal(acl,true);
 // Existing same-name homonyms are not rejected by the intake due to archive names.
 const n=await db.query("SELECT public.ppd_submit_suggestion_v3('Verified Band','https://example.org/homonym','AnotherNick','suggest:n:'||repeat('a',64),'suggest:m:'||repeat('b',64)) result");
 assert.equal(n.rows[0].result,'created');
 await db.exec('ROLLBACK');
 console.log('PASS SR-004 actual cleanup: boundary dates, malformed dates, FIFO, identity minimization, homonym intake, idempotency, private ACL; 15 synthetic records');
} finally {await db.close()}
