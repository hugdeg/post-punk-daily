import {createHandler} from './handler.mjs';
function env(name:string,fallback:string){try{return JSON.parse(Deno.env.get(name)||'{}').default||Deno.env.get(fallback)||''}catch{return Deno.env.get(fallback)||''}}
Deno.serve(createHandler({base:Deno.env.get('SUPABASE_URL')||'',pub:env('SUPABASE_PUBLISHABLE_KEYS','SUPABASE_ANON_KEY'),service:env('SUPABASE_SECRET_KEYS','SUPABASE_SERVICE_ROLE_KEY'),github:Deno.env.get('PPD_GITHUB_TOKEN')||''}));
