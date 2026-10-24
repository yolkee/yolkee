// iPhone drawer: every tab has its icon; Insurance is gone.
const fs=require("fs");const {JSDOM}=require("jsdom");
const dom=new JSDOM(fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/#/inbox",beforeParse(w){
 Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async u=>{const p=new URL(u,"http://localhost/").pathname;const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]}};
  return {ok:true,status:200,headers:{get:()=>null},json:async()=>R[p]||{}};};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const errs=[];const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2000);const w=dom.window,d=w.document;w.eval("openDrawer()");await W(200);
 const rows=[...d.querySelectorAll("#drawer .dr-list .dr-row")];const ins=rows.find(r=>/Insurance/.test(r.textContent));ok(!ins&&rows.every(r=>r.querySelector("svg")),"every drawer tab has its icon, and Insurance is gone");
 ok(rows.length&&rows.every(r=>r.querySelector("svg")),"every tab in the drawer has an icon");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
