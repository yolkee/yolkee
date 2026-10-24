// Settings → Every Day → Keep track: "Waiting on me" (calls to return, texts from people close, clashes, reminders
// due) is a switch like the follow-ups beside it, and flipping it is saved on the Mac.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[],posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},
 "/api/daily":{brief_morning:"08:00",brief_evening:"",weekly_money:true,leave_alerts:true,travel_mode:"driving",followups:true,on_you:true,packages:true,weather_city:"",temp_unit:"auto"},
 "/api/reports":{reports:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/settings",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 await w.eval("dailySheet()");await W(300);
 const sh=[...d.querySelectorAll(".sheet")].pop();
 const row=[...(sh?.querySelectorAll(".row")||[])].find(r=>/Waiting on me/.test(r.textContent));
 ok(row&&row.closest(".section")?.querySelector("h3")?.textContent==="Keep track","Keep track has \"Waiting on me\"");
 const c=row?.querySelector('input[data-dk="on_you"]');ok(c&&c.checked,"…on, as it starts");
 c.checked=false;c.dispatchEvent(new w.Event("change",{bubbles:true}));await W(200);
 ok(posts.some(([p,b])=>p==="/api/daily"&&JSON.parse(b).on_you===false),"turning it off is saved on the Mac");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
