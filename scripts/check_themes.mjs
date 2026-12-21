import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import engine from "../data/themes.js";
const config=JSON.parse(readFileSync(new URL("../data/theme-calendar.json",import.meta.url),"utf8"));
const cases=[
  [
    "2026-12-18T12:00:00Z",
    "christmas"
  ],
  [
    "2026-12-25T22:59:00Z",
    "christmas"
  ],
  [
    "2026-12-25T23:01:00Z",
    "new-year"
  ],
  [
    "2027-01-05T12:00:00Z",
    "new-year"
  ],
  [
    "2027-01-06T12:00:00Z",
    "default"
  ],
  [
    "2027-03-02T12:00:00Z",
    "default"
  ],
  [
    "2027-03-03T12:00:00Z",
    "route-hiver"
  ],
  [
    "2027-03-13T23:01:00Z",
    "default"
  ],
  [
    "2027-06-04T12:00:00Z",
    "kouign"
  ],
  [
    "2027-06-21T12:00:00Z",
    "music-day"
  ],
  [
    "2027-06-22T12:00:00Z",
    "summer"
  ],
  [
    "2027-07-15T12:00:00Z",
    "binic"
  ],
  [
    "2027-07-26T12:00:00Z",
    "summer"
  ],
  [
    "2027-08-04T12:00:00Z",
    "route-ete"
  ],
  [
    "2027-09-01T12:00:00Z",
    "default"
  ],
  [
    "2027-10-24T12:00:00Z",
    "halloween"
  ],
  [
    "2028-07-22T12:00:00Z",
    "summer"
  ],
  [
    "2028-12-18T12:00:00Z",
    "christmas"
  ]
];
// Test recurring boundaries independently of real festival updates.
const recurring={...config,festivals:[]};
for(const [date,id] of cases.filter(([,id])=>!["route-hiver","route-ete","binic","kouign"].includes(id))){
  // Skip calendar-specific dates where future confirmed festivals may take precedence.
  assert.equal(engine.selectTheme(recurring,new Date(date)).id,id,date);
}
const fixture={...config,festivals:[{id:"fixture",palette:"binic",name:"Fixture",start:"2027-07-22",end:"2027-07-25"},{id:"pending",start:null,end:null}]};
assert.equal(engine.selectTheme(fixture,new Date("2027-07-14T12:00Z")).id,"summer");
assert.equal(engine.selectTheme(fixture,new Date("2027-07-15T12:00Z")).id,"binic");
assert.equal(engine.selectTheme(fixture,new Date("2027-07-25T12:00Z")).id,"binic");
assert.equal(engine.selectTheme(fixture,new Date("2027-07-26T12:00Z")).id,"summer");
for(const f of config.festivals){assert.equal(f.start===null,f.end===null);if(f.start){assert.ok(engine.validDate(f.start));assert.ok(engine.validDate(f.end));assert.ok(f.start<=f.end)} assert.ok(f.url.startsWith("https://"));}
// The same celebration year spans December and January in Europe/Paris.
assert.equal(engine.selectTheme(recurring,new Date("2026-12-25T23:01:00Z")).year,2027);
assert.equal(engine.selectTheme(recurring,new Date("2027-01-05T22:59:00Z")).year,2027);
assert.equal(engine.selectTheme(recurring,new Date("2027-01-05T23:01:00Z")).year,undefined);
assert.equal(engine.selectTheme(recurring,new Date("2027-12-26T12:00:00Z")).year,2028);
assert.equal(engine.selectTheme(recurring,new Date("2028-01-01T00:00:00Z")).year,2028);
console.log("Seasonal calendar tests passed");
