import {createHandler} from './handler.mjs';
function service(){try{return JSON.parse(Deno.env.get('SUPABASE_SECRET_KEYS')||'{}').default||Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')||''}catch{return Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')||''}}
Deno.serve(createHandler({base:Deno.env.get('SUPABASE_URL')||'',key:service()}));
