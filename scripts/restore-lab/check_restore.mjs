import { PGlite } from '@electric-sql/pglite';
import { readFileSync, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';

const legacyTables = ['ppd_artists','ppd_votes','ppd_events','ppd_retention_aggregates','ppd_audience_counts'];
let tables = [...legacyTables];
const args = process.argv.slice(2);
const arg = k => args.includes(k) ? args[args.indexOf(k)+1] : undefined;
const fixture = args.includes('--fixture');
const file = arg('--backup');
const dir = resolve(arg('--migrations') || 'supabase/migrations');
let phase = 'arguments';
let db;
try {
  assert(fixture !== Boolean(file), 'choose fixture or backup');
  let payload, version;
  if (!fixture) {
    phase = 'private file integrity';
    // Python matches the canonical checksum produced by the backup job.
    const verified = execFileSync('python3',['-c',`import json, hashlib, sys
p=json.load(open(sys.argv[1]))
assert p['format'] in ('ppd-data-backup-v2','ppd-data-backup-v3','ppd-data-backup-v4')
assert p['project_ref']=='gyyhspebogiqwberxnid'
assert hashlib.sha256(json.dumps(p['tables'], sort_keys=True, ensure_ascii=False, separators=(',',':')).encode()).hexdigest()==p['sha256']
expected={'ppd_artists','ppd_votes','ppd_events','ppd_retention_aggregates','ppd_audience_counts'}
if p['format'] in ('ppd-data-backup-v3','ppd-data-backup-v4'): expected.add('ppd_registry_events')
if p['format']=='ppd-data-backup-v4': expected.add('ppd_suggestions')
assert set(p['tables'])==set(p['counts'])==expected
for k,rows in p['tables'].items(): assert isinstance(rows,list) and len(rows)==p['counts'][k]
assert sum(r['n'] for r in p['tables']['ppd_audience_counts'])==p['totals']['audience_events']
print(p['migration_version'])`,file],{encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim();
    version=verified;
    payload=readFileSync(file,'utf8');
  }
  phase='isolated PostgreSQL bootstrap';
  db=new PGlite();
  await db.exec(`SET TIME ZONE 'UTC'; CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN;
    CREATE SCHEMA cron; CREATE TABLE cron.restore_lab_jobs(id bigint generated always as identity, jobname text, schedule text, command text);
    CREATE FUNCTION cron.schedule(text,text,text) RETURNS bigint LANGUAGE sql AS $$ INSERT INTO cron.restore_lab_jobs(jobname,schedule,command) VALUES ($1,$2,$3) RETURNING id $$;`);
  const files=readdirSync(dir).filter(x=>/^\d+_.+\.sql$/.test(x)).sort();
  const selected=fixture ? files : files.filter(x=>x.split('_')[0]<=version);
  assert(selected.length && (fixture || selected.at(-1).split('_')[0]===version), 'backup migration version missing');
  for(const name of selected){
    phase='migration '+name;
    // pg_cron scheduling is recorded but not executed in this local lab.
    const sql=readFileSync(resolve(dir,name),'utf8').replace(/^\s*create extension if not exists pg_cron;\s*$/im,'');
    await db.exec(sql);
  }
  if((await db.query("SELECT to_regclass('public.ppd_admin_push') IS NOT NULL AS present")).rows[0].present){
    assert.equal((await db.query('SELECT count(*)::text AS n FROM public.ppd_admin_push')).rows[0].n,'0');
    const pushAccess=(await db.query("SELECT has_table_privilege('anon','public.ppd_admin_push','SELECT') AS anon,has_table_privilege('authenticated','public.ppd_admin_push','SELECT') AS auth")).rows[0];
    assert.deepEqual(pushAccess,{anon:false,auth:false});
  }
  const hasRegistry=(await db.query("SELECT to_regclass('public.ppd_registry_events') IS NOT NULL AS present")).rows[0].present;
  if(hasRegistry) tables.push('ppd_registry_events');
  const hasSuggestions=(await db.query("SELECT to_regclass('public.ppd_suggestions') IS NOT NULL AS present")).rows[0].present;
  if(hasSuggestions) tables.push('ppd_suggestions');
  if(!fixture) assert.deepEqual(Object.keys(JSON.parse(payload).tables).sort(),[...tables].sort());
  phase='prepare snapshot';
  if(fixture){
    await db.exec(`INSERT INTO public.ppd_artists(id) VALUES ('restore-fixture');
      INSERT INTO public.ppd_votes(artist_id,visitor_hash,rating,comment,moderation) VALUES ('restore-fixture',repeat('a',64),'like','synthetic comment','approved');
      INSERT INTO public.ppd_events(day,session_hash,artist_id,kind,target,source,device) VALUES ('2026-12-19',repeat('b',64),'','page','journal','direct','desktop');
      INSERT INTO public.ppd_retention_aggregates(category,period,pages) VALUES ('audience','2025-01-01',2);
      INSERT INTO public.ppd_audience_counts(day,kind,artist_id,target,source,device,n) VALUES ('2026-12-19','page','','journal','direct','desktop',3);`);
    if(hasRegistry) await db.exec("INSERT INTO public.ppd_registry_events(entity_kind,entity_id,name,field,value,effective_on,origin) VALUES ('artist','restore-fixture','Synthetic','discovery','known','2026-12-19','explicit')");
    if(hasSuggestions) await db.exec("INSERT INTO public.ppd_suggestions(artist_name,artist_url) VALUES ('Synthetic visitor artist','https://example.com')");
    const {rows}=await db.query('SELECT jsonb_build_object('+tables.map(t=>"'"+t+"', (SELECT coalesce(jsonb_agg(to_jsonb(t)),'[]'::jsonb) FROM public."+t+" t)").join(',')+') AS data');
    payload=JSON.stringify({tables:rows[0].data,counts:Object.fromEntries(tables.map(t=>[t,rows[0].data[t].length])),totals:{audience_events:3}});
  }
  // Snapshot stays in this process only. No path, records, hashes or errors from SQL are printed.
  const snapshot=JSON.parse(payload);
  const counts=snapshot.counts;
  await db.exec('BEGIN;');
  await db.exec('TRUNCATE '+tables.map(t=>'public.'+t).join(',')+';');
  for(const t of tables){
    phase='restore '+t;
    const columnInfo=(await db.query('SELECT column_name,is_generated FROM information_schema.columns WHERE table_schema=\'public\' AND table_name=$1 ORDER BY ordinal_position',[t])).rows;
    const cols=columnInfo.map(r=>r.column_name).sort();
    const writable=columnInfo.filter(r=>r.is_generated==='NEVER').map(r=>r.column_name).join(',');
    assert(cols.length);
    for(const row of snapshot.tables[t]) assert.deepEqual(Object.keys(row).sort(),cols);
    const sql='INSERT INTO public.'+t+' ('+writable+') SELECT '+writable+' FROM jsonb_populate_recordset(NULL::public.'+t+', $1::jsonb->\'tables\'->\''+t+'\');';
    await db.query(sql,[payload]);
    const returned=await db.query('SELECT count(*)::text AS n FROM public.'+t);
    assert.equal(returned.rows[0].n,String(counts[t]));
    const mismatch=await db.query(`WITH expected AS (SELECT * FROM jsonb_populate_recordset(NULL::public.${t},$1::jsonb->'tables'->'${t}')) SELECT count(*)::text AS n FROM ((SELECT * FROM public.${t} EXCEPT ALL SELECT * FROM expected) UNION ALL (SELECT * FROM expected EXCEPT ALL SELECT * FROM public.${t})) AS differences`,[payload]);
    assert.equal(mismatch.rows[0].n,'0');
  }
  phase='verify counters and aggregate views';
  const audience=await db.query('SELECT coalesce(sum(n),0)::text AS n FROM public.ppd_audience_counts');
  assert.equal(audience.rows[0].n,String(snapshot.totals.audience_events));
  const stats=await db.query("SELECT coalesce(sum(n) FILTER (WHERE kind='page'),0)::text AS pages, coalesce(sum(n) FILTER (WHERE kind='artist_view'),0)::text AS views, coalesce(sum(n) FILTER (WHERE kind='platform'),0)::text AS clicks, coalesce(sum(n) FILTER (WHERE kind='share'),0)::text AS shares FROM public.ppd_audience_combined");
  const totals=await db.query("SELECT coalesce(sum(pages),0)::text AS pages,coalesce(sum(artist_views),0)::text AS views,coalesce(sum(platform_clicks),0)::text AS clicks,coalesce(sum(share_clicks),0)::text AS shares FROM public.ppd_admin_daily");
  assert.deepEqual(totals.rows[0],stats.rows[0]);
  const report=await db.query("SELECT public.ppd_admin_report('1900-01-01','2999-12-31',NULL)->'totals' AS totals");
  assert.equal(String(report.rows[0].totals.pages),stats.rows[0].pages);
  assert.equal(String(report.rows[0].totals.views),stats.rows[0].views);
  assert.equal(String(report.rows[0].totals.platform_clicks),stats.rows[0].clicks);
  assert.equal(String(report.rows[0].totals.shares),stats.rows[0].shares);
  assert.equal(String(report.rows[0].totals.all_votes),String(counts.ppd_votes));
  phase='verify access restrictions and excluded data';
  for(const t of [...tables,'ppd_admins','ppd_daily_quota']){
    const checks=await db.query("SELECT has_table_privilege('anon',$1,'SELECT') AS anon_read, has_table_privilege('authenticated',$1,'SELECT') AS auth_read, relrowsecurity AS rls FROM pg_class WHERE oid=$1::regclass",['public.'+t]);
    assert.deepEqual(checks.rows[0],{anon_read:false,auth_read:false,rls:true});
  }
  if(hasRegistry){const grant=await db.query("SELECT has_table_privilege('service_role','public.ppd_registry_events','SELECT,INSERT,UPDATE,DELETE') AS exposed");assert.equal(grant.rows[0].exposed,false);}
  const priv=await db.query("SELECT has_function_privilege('anon','public.ppd_admin_report(date,date,text[])','EXECUTE') AS anon,has_function_privilege('authenticated','public.ppd_admin_report(date,date,text[])','EXECUTE') AS auth");
  assert.deepEqual(priv.rows[0],{anon:false,auth:false});
  assert.equal((await db.query('SELECT count(*)::text AS n FROM public.ppd_admins')).rows[0].n,'0');
  assert.equal((await db.query('SELECT count(*)::text AS n FROM public.ppd_daily_quota')).rows[0].n,'0');
  assert.equal((await db.query('SELECT count(*)::text AS n FROM cron.restore_lab_jobs')).rows[0].n,'2');
  await db.exec('COMMIT;');
  console.log(JSON.stringify({status:'passed',mode:fixture?'synthetic':'private',migration:selected.at(-1).split('_')[0],tables:counts,audienceEvents:audience.rows[0].n,recordEquality:true,accessChecks:true,reportTotals:true,cron:'registrations only; no jobs executed',scope:'local PostgreSQL application data only'}));
}catch(e){
  console.error(JSON.stringify({status:'failed',phase,errorType:e?.name||'Error'}));
  process.exitCode=1;
}finally{if(db)await db.close();}
