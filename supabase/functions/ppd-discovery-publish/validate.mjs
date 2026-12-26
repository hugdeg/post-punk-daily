const fail = message => { throw Error(message); };
const ok = (condition, message) => { if (!condition) fail(message); };
const plain = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const keys = (v, allowed, label) => {
  ok(plain(v), label+' must be an object');
  ok(Object.keys(v).every(k => allowed.includes(k)), label+' contains unknown keys');
};
const str = (v, label, max=4000) => ok(typeof v==='string' && v.trim().length>0 && v.length<=max && !/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(v), label+' invalid');
const date = v => typeof v==='string' && /^\d{4}-\d{2}-\d{2}$/.test(v) && Number.isFinite(Date.parse(v)) && new Date(v).toISOString().slice(0,10)===v;
const https = (v,label) => {
  str(v,label,2048);
  let u; try {u=new URL(v)} catch {fail(label+' must be HTTPS');}
  ok(u.protocol==='https:' && !u.username && !u.password && !u.hash, label+' must be public HTTPS');
};
const reviewedFields=['name','date','city','country','genres','desc','whatsappMessage','source','bandcamp','youtubeId','albumUrl','infoUrl'];
const bandFields=['id',...reviewedFields,'descEn','whatsappMessageEn','color','embed','photo','socials','sources','suggestedBy'];
const safeJson=v=>JSON.stringify(v).replace(/[<>&;]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
const jsonDoc=v=>JSON.stringify(v,null,2)+'\n';
const bandRE=/const bands=(\[[\s\S]*?\]);/;
export function validatePayload(payload) {
  keys(payload,['version','artist','review','photoRights'],'payload');
  ok(payload.version===1,'Unsupported format');
  const a=payload.artist;
  keys(a,bandFields,'artist');
  ok(typeof a.id==='string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(a.id) && a.id.length<=100,'Invalid artist ID');
  for(const k of ['name','city','country','desc','descEn','whatsappMessage','whatsappMessageEn'])str(a[k],k);
  ok(date(a.date),'Invalid validation date');
  ok(Array.isArray(a.genres)&&a.genres.length>0&&a.genres.length<=12,'Missing genres');
  a.genres.forEach(g=>str(g,'genre',100));
  ok(/^#[a-fA-F0-9]{6}$/.test(a.color),'Invalid color');
  for(const k of ['source','infoUrl','bandcamp','albumUrl']) if(a[k]!==undefined&&a[k]!==null)https(a[k],k);
  https(a.source,'source');
  if(a.youtubeId!=null)ok(/^[\w-]{11}$/.test(a.youtubeId),'Invalid YouTube ID');
  if(a.embed!=null){https(a.embed,'embed');ok(/^https:\/\/bandcamp\.com\/EmbeddedPlayer\//.test(a.embed),'Unsupported embed');}
  const bc=typeof a.bandcamp==='string'&&/^https:\/\/[a-z0-9-]+\.bandcamp\.com\/(track|album)\/[^/?#]+(?:\?.*)?$/.test(a.bandcamp)?a.bandcamp:null;
  const yt=a.youtubeId?'https://www.youtube.com/watch?v='+a.youtubeId:null;
  ok(bc||yt,'Missing direct listening link');
  for(const k of ['whatsappMessage','whatsappMessageEn']) {
    ok(a[k].includes('*'+a.name+'*'),k+' must include bold artist name');
    const link=a[k].match(/https:\/\/[^\s]+\s*$/)?.[0].trim();
    ok(link && [bc,yt].includes(link),k+' must end in direct listening link');
  }
  keys(a.photo,['url','source','credit','creditEn','kind'],'photo');
  https(a.photo.url,'photo.url');https(a.photo.source,'photo.source');
  str(a.photo.credit,'photo.credit');str(a.photo.creditEn,'photo.creditEn');
  if(a.photo.kind!==undefined)ok(['album','press'].includes(a.photo.kind),'Unknown photo kind');
  if(a.socials!==undefined){keys(a.socials,['web','links','ig','fb','x','bc','yt','sc','spotify','deezer','qobuz','tt','bsky','apple'],'socials');for(const v of Object.values(a.socials))https(v,'social link');}
  ok(Array.isArray(a.sources)&&a.sources.length>0&&a.sources.length<=20,'Missing public sources');
  for(const s of a.sources){keys(s,['kind','label','url'],'source');str(s.kind,'source kind',40);str(s.label,'source label',200);https(s.url,'source URL');}
  if(a.suggestedBy!==undefined)ok(typeof a.suggestedBy==='string'&&/^[\p{L}\p{N}][\p{L}\p{N} _-]{1,31}$/u.test(a.suggestedBy)&&/\p{L}/u.test(a.suggestedBy),'Invalid public suggestion nickname');
  const review=payload.review;
  keys(review,['checkedOn','sources','note'],'review');
  ok(date(review.checkedOn),'Invalid review date');
  str(review.note,'review note');
  ok(Array.isArray(review.sources)&&review.sources.length>0&&review.sources.length<=30,'Missing evidence');
  for(const s of review.sources){keys(s,['type','url','supports'],'evidence');ok(['primary','secondary'].includes(s.type),'Invalid evidence type');https(s.url,'evidence URL');str(s.supports,'evidence support');}
  const rights=payload.photoRights;
  keys(rights,['status','reviewed_on','permission_evidence','note','facebook'],'photoRights');
  ok(date(rights.reviewed_on),'Invalid rights date');str(rights.note,'rights note');
  ok(rights.status==='authorized' || rights.status==='pending_editor_approved','Invalid rights status');
  if(rights.status==='authorized')str(rights.permission_evidence,'rights permission evidence');
  else ok(rights.permission_evidence===null && rights.note.includes('Décision explicite de l’éditeur du 21/12/2026') && rights.reviewed_on>='2026-12-21','External-only rights decision missing');
  if(rights.facebook!==undefined){
    keys(rights.facebook,['url','permission_evidence'],'photoRights.facebook');
    ok(rights.status==='authorized','Facebook requires documented photo permission');
    https(rights.facebook.url,'Facebook photo');
    ok(rights.facebook.url===a.photo.url || rights.facebook.url==='https://post-punk-daily.deghorain.com/data/whatsapp-photos/'+a.id+'.jpg','Facebook photo must match artist photo');
    str(rights.facebook.permission_evidence,'Facebook permission evidence');
  }
  return payload;
}
