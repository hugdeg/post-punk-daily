import {PGlite} from './restore-lab/node_modules/@electric-sql/pglite/dist/index.js';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const db=new PGlite();
try {
 await db.exec(`CREATE TABLE public.ppd_suggestions (state text,created_at timestamptz,decision_at timestamptz,published_at timestamptz,nickname text);
 INSERT INTO public.ppd_suggestions VALUES
 ('refused',now()-interval '200 days',now()-interval '90 days',null,'Test'),
 ('duplicate',now()-interval '70 days',now()-interval '30 days',null,'Test'),
 ('failed',now()-interval '300 days',null,null,'Test'),
 ('accepted',now()-interval '300 days',now()-interval '200 days',now()-interval '180 days','Test'),
 ('accepted',now()-interval '200 days',now()-interval '100 days',now()-interval '30 days','Test'),
 ('accepted',now()-interval '200 days',now()-interval '190 days',null,'Test'),
 ('awaiting_validation',now()-interval '180 days',null,null,'Test'),
 ('pending',now()-interval '10 days',null,null,'Test'),
 ('accepted',now()-interval '240 days',now()-interval '30 days',now()-interval '200 days','Test'),
 ('refused',now()-interval '200 days',now()+interval '1 day',null,'Test');`);
 const before=await db.query('SELECT count(*)::int AS n,count(nickname)::int AS nicknames FROM public.ppd_suggestions');
 const sql=readFileSync('scripts/retention_suggestions_preview.sql','utf8');
 // Explicit read-only transaction proves no destructive operations can pass.
 await db.exec('BEGIN READ ONLY');
 const r=await db.query(sql);
 await db.exec('COMMIT');
 const counts=Object.fromEntries(r.rows.map(x=>[x.proposed_action,Number(x.total)]));
 assert.deepEqual(counts,{candidate_published_180d:1,candidate_terminal_90d:1,published_recent:1,queue_recent:1,review_queue_180d:2,review_required:3,terminal_recent:1});
 assert.deepEqual((await db.query('SELECT count(*)::int AS n,count(nickname)::int AS nicknames FROM public.ppd_suggestions')).rows,before.rows);
 console.log('PASS retention preview: terminal, published, FIFO, dates, no writes (10 synthetic records)');
} finally {await db.close()}
