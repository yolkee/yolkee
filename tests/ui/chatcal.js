// A chat event card: Add to Calendar puts it straight on your calendar (no file, no web address), with confetti.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];
const card='```cards\n[{"type":"event","title":"Reference call","start":"2026-10-30T09:30","end":"2026-10-30T10:00","location":"Zoom"}]\n```';
const msg={id:78,prompt:"Book it",label:"Book it",status:"done",source:"web",backend:"claude",thread_id:6,attachments:[],created_at:now-60,updated_at:now,error_code:null,error_text:"",result:"Booked.\n\n"+card,error_detail:"",can_continue:true,
  steps:[{kind:"text",text:"Booked.\n\n"+card,ts:now-5}],files:[],approvals:[]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/tabs":{order:[]}};
let party=0;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/6",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    let body=R[p]||{ok:true};if(p.startsWith("/api/chats/6"))body={chat:{id:6,title:"Book it"},messages:[msg]};else if(p.startsWith("/api/chats"))body={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const real=w.confetti;w.confetti=()=>{party++;};
 const b=d.querySelector("[data-addcal]");
 ok(b&&/Add to Calendar/.test(b.textContent)&&!d.querySelector('a[href*="/api/ics"]'),"event card: an Add to Calendar button, not a file link");
 b.click();await W(400);
 ok(posts.some(p=>p[0]==="/api/calendar"&&/Reference call/.test(p[1])&&/2026-10-30T09:30/.test(p[1])),"one tap: straight into your calendar");
 ok(/Added ✓/.test(b.textContent)&&b.disabled&&party===1,"…Added ✓, with confetti");
 // Yolkee booked it and put it on your calendar itself: the card just says so (no button to tap twice)
 msg.result=msg.steps[0].text=card.replace('"location":"Zoom"','"location":"Zoom","added":true');msg.updated_at=Date.now()/1000;posts.length=0;
 w.location.hash="#/chat/7";await W(300);w.location.hash="#/chat/6";await W(1500);
 const c=d.querySelector("[data-addcal]");ok(c&&/On your calendar ✓/.test(c.textContent)&&c.disabled,"booked by Yolkee: already on your calendar ✓");
 c.click();await W(300);ok(!posts.some(p=>p[0]==="/api/calendar"),"…never added twice");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
