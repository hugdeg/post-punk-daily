import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PGlite } from "../scripts/restore-lab/node_modules/@electric-sql/pglite/dist/index.js";
const db=new PGlite();
try {
 await db.exec("create role anon; create role authenticated; create role service_role bypassrls;");
 await db.exec(readFileSync("supabase/publications-setup.sql","utf8"));
 for(const role of ["anon","authenticated"]){
  const {rows}=await db.query("select has_table_privilege($1,'public.ppd_social_publications','select,insert,update,delete') as allowed",[role]);
  assert.equal(rows[0].allowed,false);
  await db.exec("set role "+role);
  await assert.rejects(db.query("select * from public.ppd_social_publications"),/permission denied/);
  await db.exec("reset role");
 }
 await db.exec("set role service_role");
 const insert="insert into public.ppd_social_publications(artist_id,artist_name,discovery_date,network,message,state) values('fictif','Fictif','2026-01-01','facebook','Test fictif','pending') on conflict(artist_id,network) do nothing returning state";
 assert.equal((await db.query(insert)).rows.length,1);
 assert.equal((await db.query(insert)).rows.length,0);
 const claim="update public.ppd_social_publications set state='sending',attempts=1,claim='1b1b1b1b-1111-4111-8111-111111111111' where artist_id='fictif' and network='facebook' and state='pending' and attempts=0 returning state";
 assert.equal((await db.query(claim)).rows.length,1);
 assert.equal((await db.query(claim)).rows.length,0);
 await assert.rejects(db.query("update public.ppd_social_publications set state='published' where artist_id='fictif'"),/check constraint/i);
 assert.equal((await db.query("update public.ppd_social_publications set state='published',claim=null,published_at=now(),remote_id='12' where artist_id='fictif' and state='sending' and claim='1b1b1b1b-1111-4111-8111-111111111111' returning state")).rows[0].state,"published");
 assert.equal((await db.query(claim)).rows.length,0);
 await assert.rejects(db.query("delete from public.ppd_social_publications"),/permission denied/);
 console.log("SQL checks passed: private permissions, uniqueness, claim, finalization and denied deletion.");
} finally { await db.close(); }
