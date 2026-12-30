import { PGlite } from '@electric-sql/pglite';
import { readFileSync, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';

const labOwner='00000000-0000-4000-8000-000000000001';
const labOther='00000000-0000-4000-8000-000000000002';
const planTables=['ppd_project_tasks','ppd_project_task_history'];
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
assert p['format'] in ('ppd-data-backup-v2','ppd-data-backup-v3','ppd-data-backup-v4','ppd-data-backup-v5','ppd-data-backup-v6','ppd-data-backup-v7','ppd-data-backup-v8','ppd-data-backup-v9')
assert p['project_ref']=='gyyhspebogiqwberxnid'
assert hashlib.sha256(json.dumps(p['tables'], sort_keys=True, ensure_ascii=False, separators=(',',':')).encode()).hexdigest()==p['sha256']
expected={'ppd_artists','ppd_votes','ppd_events','ppd_retention_aggregates','ppd_audience_counts'}
if p['format'] in ('ppd-data-backup-v3','ppd-data-backup-v4','ppd-data-backup-v5','ppd-data-backup-v6','ppd-data-backup-v7','ppd-data-backup-v8','ppd-data-backup-v9'): expected.add('ppd_registry_events')
if p['format'] in ('ppd-data-backup-v4','ppd-data-backup-v5','ppd-data-backup-v6','ppd-data-backup-v7','ppd-data-backup-v8','ppd-data-backup-v9'): expected.add('ppd_suggestions')
if p['format'] in ('ppd-data-backup-v5','ppd-data-backup-v6','ppd-data-backup-v7','ppd-data-backup-v8','ppd-data-backup-v9'): expected.update(('ppd_project_tasks','ppd_project_task_history'))
if p['format'] in ('ppd-data-backup-v6','ppd-data-backup-v7','ppd-data-backup-v8','ppd-data-backup-v9'): expected.add('ppd_social_publications')
if p['format'] in ('ppd-data-backup-v7','ppd-data-backup-v8','ppd-data-backup-v9'): expected.add('ppd_suggestion_identities')
if p['format'] in ('ppd-data-backup-v8','ppd-data-backup-v9'): expected.add('ppd_discovery_jobs')
if p['format']=='ppd-data-backup-v9': expected.update(('ppd_publication_queue','ppd_playlist_status'))
assert set(p['tables'])==set(p['counts'])==expected
if 'task_code_counters' in p:
    assert p['format'] in ('ppd-data-backup-v5','ppd-data-backup-v6','ppd-data-backup-v7','ppd-data-backup-v8','ppd-data-backup-v9')
    raw=p['task_code_counters']
    assert isinstance(raw,list) and len({r['prefix'] for r in raw})==len(raw)
    assert hashlib.sha256(json.dumps(raw,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()==p['task_code_counters_sha256']
for k,rows in p['tables'].items(): assert isinstance(rows,list) and len(rows)==p['counts'][k]
assert sum(r['n'] for r in p['tables']['ppd_audience_counts'])==p['totals']['audience_events']
print(p['migration_version'])`,file],{encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim();
    version=verified;
    payload=readFileSync(file,'utf8');
  }
  phase='isolated PostgreSQL bootstrap';
  db=new PGlite();
  await db.exec(`SET TIME ZONE 'UTC'; CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN;
    CREATE SCHEMA auth;
    CREATE TABLE auth.users(id uuid PRIMARY KEY,email text NOT NULL,email_confirmed_at timestamptz DEFAULT now(),is_anonymous boolean DEFAULT false);
    CREATE TABLE auth.sessions(id uuid PRIMARY KEY,user_id uuid NOT NULL REFERENCES auth.users(id));
    CREATE FUNCTION auth.jwt() RETURNS jsonb LANGUAGE sql STABLE AS $$ SELECT coalesce(nullif(current_setting('request.jwt.claims',true),'')::jsonb,'{}'::jsonb) $$;
    CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(auth.jwt()->>'sub','')::uuid $$;
    GRANT USAGE ON SCHEMA auth TO anon,authenticated,service_role;
    INSERT INTO auth.users(id,email) VALUES ('${labOwner}','admin@example.invalid'),('${labOther}','other@example.invalid');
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
  const hasPlan=(await db.query("SELECT to_regclass('public.ppd_project_tasks') IS NOT NULL AS present")).rows[0].present;
  if(hasPlan) tables.push(...planTables);
  const hasSocial=(await db.query("SELECT to_regclass('public.ppd_social_publications') IS NOT NULL AS present")).rows[0].present;
  if(hasSocial) tables.push('ppd_social_publications');
  const hasRetention=(await db.query("SELECT to_regclass('public.ppd_suggestion_identities') IS NOT NULL AS present")).rows[0].present;
  if(hasRetention) tables.push('ppd_suggestion_identities');
  const hasDiscovery=(await db.query("SELECT to_regclass('public.ppd_discovery_jobs') IS NOT NULL AS present")).rows[0].present;
  if(hasDiscovery) tables.push('ppd_discovery_jobs');
  const hasReliability=(await db.query("SELECT to_regclass('public.ppd_publication_queue') IS NOT NULL AS present")).rows[0].present;
  const includesReliability=hasReliability&&(fixture||Object.hasOwn(JSON.parse(payload).tables,'ppd_publication_queue'));
  if(includesReliability)tables.push('ppd_publication_queue','ppd_playlist_status');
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
    if(hasRetention) await db.exec("INSERT INTO public.ppd_suggestion_identities(artist_name,origin,country,outcome) VALUES ('synthetic artist','synthetic city','synthetic country','refused')");
    if(hasPlan){
      await db.exec(`INSERT INTO public.ppd_project_tasks(chantier,title,status,priority,owner_uid) VALUES ('Pilotage','Synthetic plan task','a_faire','P1','${labOwner}');
        UPDATE public.ppd_project_tasks SET status='en_cours' WHERE owner_uid='${labOwner}';`);
    }
    if(hasSocial) await db.exec(`INSERT INTO public.ppd_social_publications(artist_id,artist_name,discovery_date,network,message,state,published_at,remote_id) VALUES
      ('restore-fixture','Synthetic','2026-12-19','whatsapp','Synthetic message','published',now(),NULL),
      ('restore-fixture','Synthetic','2026-12-19','facebook','Synthetic message','published',now(),'123'),
      ('restore-fixture','Synthetic','2026-12-19','instagram','Synthetic message','uncertain',NULL,NULL);`);
    if(hasDiscovery) await db.query("INSERT INTO public.ppd_discovery_jobs(artist_id,artist_name,owner_uid,payload,state,run_id) VALUES('restore-fixture','Synthetic',$1,'{}'::jsonb,'published',42)",[labOwner]);
    if(includesReliability) await db.exec(`INSERT INTO public.ppd_registry_events(entity_kind,entity_id,name,field,value,effective_on,origin) VALUES ('artist','restore-queue-fixture','Synthetic queue','discovery','accepted','2026-12-19','explicit');
      INSERT INTO public.ppd_publication_queue(artist_id,payload) VALUES ('restore-queue-fixture','{"version":1,"artist":{"id":"restore-queue-fixture","name":"Synthetic queue"}}');
      INSERT INTO public.ppd_playlist_status(artist_id,discovery_date,track,deezer,youtube,soundiiz) VALUES ('restore-queue-fixture','2026-12-19','Synthetic track','present_verifie','configuration_requise','sync_non_verifiee');`);
    const {rows}=await db.query('SELECT jsonb_build_object('+tables.map(t=>"'"+t+"', (SELECT coalesce(jsonb_agg(to_jsonb(t)),'[]'::jsonb) FROM public."+t+" t)").join(',')+') AS data');
    const syntheticCounters=hasPlan?[{prefix:'PI',last_number:3}]:undefined;
    payload=JSON.stringify({task_code_counters:syntheticCounters,tables:rows[0].data,counts:Object.fromEntries(tables.map(t=>[t,rows[0].data[t].length])),totals:{audience_events:3}});
  }
  // Snapshot stays in this process only. No path, records, hashes or errors from SQL are printed.
  const snapshot=JSON.parse(payload);
  const counts=snapshot.counts;
  if(hasPlan){
    // No real Auth account, email, password, MFA secret or identifier leaves the local process.
    // Preserve data and relationships, mapping the single owner's UUID to the synthetic lab owner.
    const owners=new Set(snapshot.tables.ppd_project_tasks.map(r=>r.owner_uid));
    for(const r of snapshot.tables.ppd_project_task_history) owners.add(r.owner_uid);
    assert(owners.size<=1,'expected single owner');
    for(const r of snapshot.tables.ppd_project_tasks) r.owner_uid=labOwner;
    for(const r of snapshot.tables.ppd_project_task_history){
      assert(r.changed_by===null || owners.has(r.changed_by),'unexpected audit actor');
      r.owner_uid=labOwner;
      if(r.changed_by!==null) r.changed_by=labOwner;
    }
    payload=JSON.stringify(snapshot);
  }
  if(hasDiscovery){for(const row of snapshot.tables.ppd_discovery_jobs) row.owner_uid=labOwner;payload=JSON.stringify(snapshot);}
  await db.exec('BEGIN;');
  const truncateTables=hasReliability&&!includesReliability?[...tables,'ppd_publication_queue','ppd_playlist_status']:tables;
  await db.exec('TRUNCATE '+truncateTables.map(t=>'public.'+t).join(',')+';');
  // Local isolated restore only: preserve the historical states and lease, then
  // re-enable the production insertion guard. Restore never runs against Supabase.
  if(includesReliability)await db.exec('ALTER TABLE public.ppd_publication_queue DISABLE TRIGGER publication_enqueue_guard;');
  const hasProofTrigger=(await db.query("SELECT EXISTS(SELECT 1 FROM pg_trigger WHERE tgname='playlist_proof_history') AS present")).rows[0].present;
  if(hasProofTrigger)await db.exec('ALTER TABLE public.ppd_playlist_status DISABLE TRIGGER playlist_proof_history;');
  if(hasPlan) await db.exec('ALTER TABLE public.ppd_project_tasks DISABLE TRIGGER ppd_project_task_code; TRUNCATE ppd_task_internal.code_counters;');
  for(const t of tables){
    phase='restore '+t;
    const columnInfo=(await db.query('SELECT column_name,is_generated FROM information_schema.columns WHERE table_schema=\'public\' AND table_name=$1 ORDER BY ordinal_position',[t])).rows;
    const cols=columnInfo.map(r=>r.column_name).sort();
    const writable=columnInfo.filter(r=>r.is_generated==='NEVER').map(r=>r.column_name).join(',');
    assert(cols.length);
    for(const row of snapshot.tables[t]) assert.deepEqual(Object.keys(row).sort(),cols);
    const sql='INSERT INTO public.'+t+' ('+writable+') OVERRIDING SYSTEM VALUE SELECT '+writable+' FROM jsonb_populate_recordset(NULL::public.'+t+', $1::jsonb->\'tables\'->\''+t+'\');';
    await db.query(sql,[payload]);
    const returned=await db.query('SELECT count(*)::text AS n FROM public.'+t);
    assert.equal(returned.rows[0].n,String(counts[t]));
    const mismatch=await db.query(`WITH expected AS (SELECT * FROM jsonb_populate_recordset(NULL::public.${t},$1::jsonb->'tables'->'${t}')) SELECT count(*)::text AS n FROM ((SELECT * FROM public.${t} EXCEPT ALL SELECT * FROM expected) UNION ALL (SELECT * FROM expected EXCEPT ALL SELECT * FROM public.${t})) AS differences`,[payload]);
    assert.equal(mismatch.rows[0].n,'0');
  }
  if(includesReliability)await db.exec('ALTER TABLE public.ppd_publication_queue ENABLE TRIGGER publication_enqueue_guard;');
  if(hasProofTrigger)await db.exec('ALTER TABLE public.ppd_playlist_status ENABLE TRIGGER playlist_proof_history;');
  if(hasPlan){
    phase='restore plan sequences and counters';
    await db.exec(`ALTER TABLE public.ppd_project_tasks ENABLE TRIGGER ppd_project_task_code;
      INSERT INTO ppd_task_internal.code_counters(prefix,last_number)
      SELECT split_part(task_code,'-',1),max(split_part(task_code,'-',2)::bigint) FROM public.ppd_project_tasks GROUP BY 1;
      SELECT setval(pg_get_serial_sequence('public.ppd_project_tasks','id'),coalesce(max(id),1),count(*)>0) FROM public.ppd_project_tasks;
      SELECT setval(pg_get_serial_sequence('public.ppd_project_task_history','id'),coalesce(max(id),1),count(*)>0) FROM public.ppd_project_task_history;`);
    if(snapshot.task_code_counters){
      assert(Array.isArray(snapshot.task_code_counters));
      for(const row of snapshot.task_code_counters){
        assert(/^[A-Z0-9]+$/.test(row.prefix) && Number.isSafeInteger(row.last_number) && row.last_number>=0);
        await db.query('INSERT INTO ppd_task_internal.code_counters AS c(prefix,last_number) VALUES ($1,$2) ON CONFLICT(prefix) DO UPDATE SET last_number=greatest(c.last_number,excluded.last_number)',[row.prefix,row.last_number]);
      }
    }
    phase='verify future plan identifiers';
    await db.exec('SAVEPOINT new_task;');
    const before=(await db.query("SELECT coalesce((SELECT last_number FROM ppd_task_internal.code_counters WHERE prefix='PI'),0)::text AS n")).rows[0].n;
    const next=(await db.query("INSERT INTO public.ppd_project_tasks(chantier,title,status,owner_uid) VALUES ('Pilotage','Synthetic next task','a_faire',$1) RETURNING task_code",[labOwner])).rows[0].task_code;
    assert.equal(BigInt(next.split('-')[1]),BigInt(before)+1n);
    await db.exec('ROLLBACK TO SAVEPOINT new_task; RELEASE SAVEPOINT new_task;');
  }
  if(hasSocial){
    phase='verify publication registry and deduplication';
    const p=(await db.query("SELECT has_table_privilege('service_role','public.ppd_social_publications','SELECT') AS read,has_table_privilege('service_role','public.ppd_social_publications','INSERT') AS ins,has_table_privilege('service_role','public.ppd_social_publications','UPDATE') AS upd,has_table_privilege('service_role','public.ppd_social_publications','DELETE') AS del")).rows[0];
    assert.deepEqual(p,{read:true,ins:true,upd:true,del:false});
    // ON CONFLICT must preserve all existing states, including uncertain/sending.
    const before=(await db.query("SELECT jsonb_agg(to_jsonb(t) ORDER BY artist_id,network) AS value FROM public.ppd_social_publications t")).rows[0].value;
    if(counts.ppd_social_publications){
      const first=snapshot.tables.ppd_social_publications[0];
      const duplicate=await db.query("INSERT INTO public.ppd_social_publications(artist_id,artist_name,discovery_date,network,message,state) VALUES($1,$2,$3,$4,$5,'pending') ON CONFLICT(artist_id,network) DO NOTHING RETURNING state",[first.artist_id,first.artist_name,first.discovery_date,first.network,first.message]);
      assert.equal(duplicate.rows.length,0);
    }
    const after=(await db.query("SELECT jsonb_agg(to_jsonb(t) ORDER BY artist_id,network) AS value FROM public.ppd_social_publications t")).rows[0].value;
    assert.deepEqual(after,before);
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
    assert.deepEqual(checks.rows[0],{anon_read:false,auth_read:planTables.includes(t)||t==='ppd_playlist_status',rls:true});
  }
  if(hasPlan){
    phase='verify plan MFA and ownership';
    await db.exec("INSERT INTO public.ppd_admins(email) VALUES ('admin@example.invalid'); SET ROLE authenticated;");
    for(const [sub,email,aal,allowed] of [[labOwner,'admin@example.invalid','aal1',false],[labOther,'other@example.invalid','aal2',false],[labOther,'admin@example.invalid','aal2',false],[labOwner,'admin@example.invalid','aal2',true]]){
      await db.query("SELECT set_config('request.jwt.claims',$1,true)",[JSON.stringify({sub,email,aal})]);
      for(const t of planTables){
        assert.equal((await db.query('SELECT count(*)::text AS n FROM public.'+t)).rows[0].n,String(allowed?counts[t]:0));
      }
    }
    await db.exec("RESET ROLE; SELECT set_config('request.jwt.claims','{}',true); DELETE FROM public.ppd_admins WHERE email='admin@example.invalid';");
  }
  if(hasRegistry){const grant=await db.query("SELECT has_table_privilege('service_role','public.ppd_registry_events','SELECT,INSERT,UPDATE,DELETE') AS exposed");assert.equal(grant.rows[0].exposed,false);}
  if(hasRetention){const grant=await db.query("SELECT has_table_privilege('service_role','public.ppd_suggestion_identities','SELECT,INSERT,UPDATE,DELETE') AS exposed, has_function_privilege('service_role','ppd_retention_internal.suggestions(boolean)','EXECUTE') AS callable");assert.deepEqual(grant.rows[0],{exposed:false,callable:false}); const preview=(await db.query('SELECT ppd_retention_internal.suggestions(false) AS r')).rows[0].r; assert.equal(preview.deleted,0);}
  if(hasDiscovery){
    phase='verify discovery job access';
    const acl=(await db.query("SELECT has_table_privilege('service_role','public.ppd_discovery_jobs','SELECT') AS read,has_table_privilege('service_role','public.ppd_discovery_jobs','UPDATE') AS upd,has_table_privilege('service_role','public.ppd_discovery_jobs','INSERT,DELETE') AS write")).rows[0];
    assert.deepEqual(acl,{read:true,upd:true,write:false});
    assert.equal((await db.query("SELECT count(*)::text AS n FROM public.ppd_discovery_jobs")).rows[0].n,String(counts.ppd_discovery_jobs));
  }
  if(hasReliability){
    phase='verify reliability ACL and lease';
    const acl=(await db.query("SELECT has_column_privilege('authenticated','public.ppd_publication_queue','payload','SELECT') AS payload, has_column_privilege('authenticated','public.ppd_publication_queue','state','SELECT') AS status, has_function_privilege('authenticated','public.ppd_claim_publication()','EXECUTE') AS claim, has_function_privilege('service_role','public.ppd_claim_publication()','EXECUTE') AS service")).rows[0];
    assert.deepEqual(acl,{payload:false,status:true,claim:false,service:true});
    if(fixture){
      await db.exec('SAVEPOINT reliability_test;');
      const q=(await db.query('SELECT public.ppd_claim_publication() AS q')).rows[0].q;
      assert.equal(q.artist_id,'restore-queue-fixture');
      assert.equal((await db.query('SELECT public.ppd_claim_publication() AS q')).rows[0].q.state,'waiting');
      await db.exec('ROLLBACK TO SAVEPOINT reliability_test; RELEASE SAVEPOINT reliability_test;');
    }
  }
  const priv=await db.query("SELECT has_function_privilege('anon','public.ppd_admin_report(date,date,text[])','EXECUTE') AS anon,has_function_privilege('authenticated','public.ppd_admin_report(date,date,text[])','EXECUTE') AS auth");
  assert.deepEqual(priv.rows[0],{anon:false,auth:false});
  assert.equal((await db.query('SELECT count(*)::text AS n FROM public.ppd_admins')).rows[0].n,'0');
  assert.equal((await db.query('SELECT count(*)::text AS n FROM public.ppd_daily_quota')).rows[0].n,'0');
  const hasCheckpoint=(await db.query("SELECT to_regclass('ppd_backup_internal.snapshots') IS NOT NULL AS present")).rows[0].present;
  if(hasCheckpoint){
    phase='verify internal backup ACL and snapshot';
    const acl=(await db.query("SELECT has_table_privilege('authenticated','ppd_backup_internal.snapshots','SELECT') AS read,has_function_privilege('authenticated','ppd_backup_internal.capture()','EXECUTE') AS capture")).rows[0];
    assert.deepEqual(acl,{read:false,capture:false});
    assert.equal((await db.query("SELECT count(*)::text AS n FROM ppd_backup_internal.snapshots")).rows[0].n,'0');
    // No production connection: create a synthetic checkpoint and revert it.
    if(fixture){
      await db.exec('SAVEPOINT checkpoint_test;');
      const captured=(await db.query("SELECT ppd_backup_internal.capture() AS r")).rows[0].r;
      assert.equal(captured.status,'captured');assert.equal(captured.tables,hasReliability?14:12);
      const again=(await db.query("SELECT ppd_backup_internal.capture() AS r")).rows[0].r;assert.equal(again.status,'already_present');
      const verified=(await db.query("SELECT sha256=encode(sha256(convert_to(payload::text,'UTF8')),'hex') AS ok FROM ppd_backup_internal.snapshots")).rows[0].ok;assert.equal(verified,true);
      await db.exec('ROLLBACK TO SAVEPOINT checkpoint_test; RELEASE SAVEPOINT checkpoint_test;');
    }
  }
  assert.equal((await db.query('SELECT count(*)::text AS n FROM cron.restore_lab_jobs')).rows[0].n,hasCheckpoint?'4':hasRetention?'3':'2');
  await db.exec('COMMIT;');
  if(fixture&&hasProofTrigger){
    phase='verify draft approval and playlist proof continuity';
    // Isolate the synthetic rehearsal from the synthetic restore queue.
    await db.exec('BEGIN;');
    try{await db.exec("UPDATE public.ppd_publication_queue SET state='verified' WHERE artist_id='restore-queue-fixture';");await db.exec(readFileSync(resolve('tests/approval_continuity.sql'),'utf8'));}
    finally{await db.exec('ROLLBACK;');}
  }
  console.log(JSON.stringify({status:'passed',mode:fixture?'synthetic':'private',migration:selected.at(-1).split('_')[0],tables:counts,audienceEvents:audience.rows[0].n,recordEquality:true,accessChecks:true,suggestionRetentionChecks:hasRetention,publicationDedupChecks:hasSocial,discoveryQueueChecks:hasDiscovery,planMfaChecks:hasPlan,planOwnerRemapped:hasPlan,taskCodeCounterCoverage:hasPlan?(snapshot.task_code_counters?'snapshot high-water and restored rows':'restored rows only; deleted-code high-water not in snapshot'):null,reportTotals:true,cron:'registrations only; no jobs executed',scope:'local PostgreSQL application data only'}));
}catch(e){
  console.error(JSON.stringify({status:'failed',phase,errorType:e?.name||'Error'}));
  process.exitCode=1;
}finally{if(db)await db.close();}

