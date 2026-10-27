// Pages open at once: the last look at a page shows right away (it can't be tapped), and the fresh page takes its
// place when it arrives; leaving a page keeps its look for next time.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.localStorage.setItem("yolkee.views",JSON.stringify({friends:'<div class="large">People</div><div class="section"><b id="oldOne">Sam from last time</b></div>'}));
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];let body={};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/friends")body={on:false};else if(p==="/api/circle")body={people:[]};
    else if(p==="/api/people"){await new Promise(r=>setTimeout(r,2000));body={people:[{key:"k1",name:"Mia Fresh",handle:"+15550100"}],book:[],groups:[]};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(900);const w=dom.window,d=w.document,v=d.querySelector("#v-friends");
  ok(v.querySelector("#oldOne")&&v.classList.contains("snap"),"opened: the last look at once, while the Mac answers (and it can't be tapped)");
  await W(3000);ok(!v.querySelector("#oldOne")&&!v.classList.contains("snap")&&/People/.test(v.textContent),"the fresh page takes its place");
  w.location.hash="#/calendar";await W(400);const kept=JSON.parse(w.localStorage.getItem("yolkee.views")||"{}").friends||"";
  ok(!/Sam from last time/.test(kept)&&/People/.test(kept),"leaving it keeps its new look for next time");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
