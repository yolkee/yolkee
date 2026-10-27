// Calendar: a meeting's Zoom / Meet / Teams link is pulled out of the invite: one tap to join, from the row or the event.
const Rel=mins=>{const d=new Date(Date.now()+mins*6e4),p=x=>String(x).padStart(2,"0");return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:00`;};
const T=(h,m)=>{const d=new Date();d.setHours(h,m,0,0);const p=x=>String(x).padStart(2,"0");return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(h)}:${p(m)}:00`;};
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/shortcuts":{home:null,custom:[]},
 "/api/calendar":{allowed:true,events:[{id:"e1",title:"Lab sync",start:Rel(30),end:Rel(80),all_day:false,location:"https://example.zoom.us/j/9381",calendar:"Work",color:"#0a84ff",editable:false,
   join:{kind:"join",url:"https://example.zoom.us/j/9381",app:"Zoom",label:"Join Zoom",meeting_id:"938 1234 5678"}}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/calendar",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST"){posts.push([p,o.body]);const b=JSON.parse(o.body||"{}");return J(p==="/api/shortcuts"?b:p==="/api/tabs"?{order:b.order}:{ok:true});}return J(R[p]||{});};
  const J=x=>({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(x))});
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;let opened="";w.open=u=>{opened=u;};
  const day=Rel(30).slice(0,10);   // the meeting's own day (near midnight it's tomorrow)
  w.eval(`CAL.sel="${day}";CAL.month=new Date(${+day.slice(0,4)},${+day.slice(5,7)-1},1);renderCal()`);await W(600);
  const pill=d.querySelector("#v-calendar [data-join]");
  ok(pill&&/Join/.test(pill.textContent)&&/Zoom/.test(d.querySelector("#v-calendar [data-ev]")?.textContent||""),"the meeting's row: Zoom, and a Join button");
  pill.click();await W(200);ok(opened==="https://example.zoom.us/j/9381"&&!d.querySelector("#layer .sheet"),"Join opens the meeting, not the event");
  d.querySelector("#v-calendar [data-ev]").click();await W(300);const sh=[...d.querySelectorAll("#layer .sheet")].pop();
  const jr=sh?.querySelector(".join-row");ok(jr&&jr.getAttribute("href")==="https://example.zoom.us/j/9381"&&/Meeting ID 938 1234 5678/.test(jr.textContent)&&!/maps\.apple/.test(sh.innerHTML),"the event: Join Zoom with its meeting ID; a link isn't sent to Maps");
  console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
