/* Calendar engine for Post-Punk Daily. No tracking, cookies or external dependencies. */
(function(){
"use strict";
const DAY=86400000;
function isoDay(date,zone){
  const parts=new Intl.DateTimeFormat("en-CA",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(date);
  const get=type=>parts.find(p=>p.type===type).value;
  return get("year")+"-"+get("month")+"-"+get("day");
}
function shift(day,n){return new Date(Date.parse(day+"T00:00:00Z")+n*DAY).toISOString().slice(0,10);}
function validDate(day){return typeof day==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(day)&&Number.isFinite(Date.parse(day+"T00:00:00Z"))&&shift(day,0)===day;}
function selectTheme(config,date){
  const day=isoDay(date,config.timezone), md=day.slice(5);
  const festivals=config.festivals.filter(f=>validDate(f.start)&&validDate(f.end)&&f.start<=f.end&&day>=shift(f.start,-config.festivalLeadDays)&&day<=f.end)
    .sort((a,b)=>Number(b.start<=day)-Number(a.start<=day)||a.start.localeCompare(b.start)||a.id.localeCompare(b.id));
  if(festivals.length)return {id:festivals[0].palette||festivals[0].id,festivals};
  const annual=config.annual.find(t=>t.start<=t.end?md>=t.start&&md<=t.end:md>=t.start||md<=t.end);
  if(!annual)return {id:"default",festivals:[]};
  const theme={id:annual.id,name:annual.name,festivals:[]};
  if(annual.id==="new-year")theme.year=Number(day.slice(0,4))+(md.startsWith("12-")?1:0);
  return theme;
}
if(typeof module!=="undefined"&&module.exports)module.exports={selectTheme,isoDay,validDate};
if(typeof document==="undefined")return;
const configUrl=new URL("theme-calendar.json",document.currentScript.src);
const slot=document.getElementById("ppd-theme-caption");
if(!slot)return;
const formatDate=new Intl.DateTimeFormat(window.PPDLanguage?.locale||"fr-FR",{day:"numeric",month:"long",timeZone:"UTC"});
const asDate=s=>new Date(s+"T00:00:00Z");
function render(config){
  const theme=selectTheme(config,new Date());
  document.documentElement.dataset.ppdTheme=theme.id;
  if(theme.year)document.documentElement.dataset.ppdNewYear=String(theme.year);
  else delete document.documentElement.dataset.ppdNewYear;
  slot.replaceChildren();
  slot.hidden=theme.id==="default";
  if(theme.festivals.length){
    for(const f of theme.festivals){
      const a=document.createElement("a");
      a.href=f.url;a.target="_blank";a.rel="noopener noreferrer";
      const from=asDate(f.start),to=asDate(f.end);
      const dates=typeof formatDate.formatRange==="function"?formatDate.formatRange(from,to):formatDate.format(from)+" – "+formatDate.format(to);
      const strong=document.createElement("strong");strong.textContent=window.PPDLanguage?.t(f.name)||f.name;
      const small=document.createElement("span");small.textContent=f.city+" · "+dates;
      a.append(strong,small);slot.append(a);
    }
  }else if(theme.name){slot.textContent=window.PPDLanguage?.t(theme.name)||theme.name;}
}
fetch(configUrl,{cache:"no-cache"}).then(r=>{if(!r.ok)throw Error("Calendar unavailable");return r.json()}).then(config=>{
  render(config);
  // Refresh open tabs at the next minute, including a change of calendar day.
  let previous=isoDay(new Date(),config.timezone);
  const refresh=()=>{const current=isoDay(new Date(),config.timezone);if(current!==previous){previous=current;render(config)}};
  setInterval(refresh,60000);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh()});
}).catch(()=>{slot.hidden=true;delete document.documentElement.dataset.ppdTheme;delete document.documentElement.dataset.ppdNewYear;});
})();
