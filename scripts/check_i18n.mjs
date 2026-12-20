import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
const html=readFileSync("index.html","utf8");
const bands=JSON.parse(html.match(/const bands=(\[[\s\S]*?\]);/)[1]);
for(const b of bands){assert.ok(typeof b.descEn==="string"&&b.descEn.trim().length>20,"English description missing: "+b.id);assert.ok(typeof b.whatsappMessageEn==="string"&&b.whatsappMessageEn.includes("https://"),"English share text or URL missing: "+b.id);}
for(const kind of ["albums","concerts"])for(const e of JSON.parse(readFileSync("data/"+kind+".json","utf8")))assert.ok(typeof e.descriptionEn==="string"&&e.descriptionEn.trim().length>15,"English event description missing: "+e.artist+" "+e.date);
console.log("French/English editorial coverage OK");
