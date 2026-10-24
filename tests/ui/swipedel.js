// One way to remove things everywhere: swipe a row left to show Delete (or long-press it). Calendar events, goals,
// trips, notes, meals and medications all work the same; a repeating event still asks which ones.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const n=new Date(),day=`${n.getFullYear()}-${String(n.getMonth()+1).padStart(2,"0")}-${String(n.getDate()).padStart(2,"0")}`;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},
 "/api/calendar":{allowed:true,events:[{id:"e1",title:"Dentist",start:day+"T09:00",end:day+"T10:00",calendar:"Home"},
   {id:"e2",title:"Team sync",start:day+"T11:00",end:day+"T11:30",calendar:"Work",repeats:true},
   {title:"Holiday",start:day+"T00:00",end:day+"T23:59",calendar:"Holidays",editable:false}]},
 "/api/calendar/change":{message:"Deleted"},
 "/api/goals":{medals:{today:{total:1,done:0,gold:false},won:[],count:0},goals:[{id:"g1",title:"Read 20 minutes",today:"",planned_today:true,days:[0,1,2,3,4,5,6]}],done:[]}};
const calls=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/calendar",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{calls.push([String(u),(o&&o.method)||"GET",(o&&o.body)||""]);const p=String(u).split("?")[0];
   return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const T=(type,el,x,y)=>{const t={clientX:x,clientY:y,target:el,identifier:1};const e=new w.Event(type,{bubbles:true,cancelable:true});
   e.touches=type==="touchend"?[]:[t];e.changedTouches=[t];el.dispatchEvent(e);};
 const swipe=async el=>{T("touchstart",el,300,300);T("touchmove",el,200,302);T("touchmove",el,60,303);T("touchend",el,60,303);await W(250);};
 const layer=()=>d.querySelector("#layer").textContent||"";
 const close=async()=>{[...d.querySelectorAll("#layer button")].find(b=>/^Cancel$/.test(b.textContent.trim()))?.click();await W(400);};
 // Calendar
 const v=d.querySelector("#v-calendar");ok(v&&!v.hidden,"on Calendar");
 const rows=[...v.querySelectorAll("[data-ev]")];ok(rows.length===3,"today's three events are listed");
 const sw=v.querySelectorAll(".swipe[data-evsw]");ok(sw.length===2,"your own events swipe; a read-only holiday doesn't");
 const f1=sw[0].querySelector(".front");await swipe(f1);
 ok(sw[0].classList.contains("open")&&sw[0].querySelector(".del").textContent==="Delete","swipe Dentist left: Delete shows");
 ok(!d.querySelector("#layer").children.length&&!d.querySelector("#drawer.open"),"…no event sheet opens, no drawer");
 sw[0].querySelector(".del").click();await W(300);
 const ch=calls.find(c=>c[0]==="/api/calendar/change");ok(ch&&/"action":"delete"/.test(ch[2])&&/"id":"e1"/.test(ch[2])&&/"series":false/.test(ch[2]),"tap Delete: Dentist is deleted, no extra steps");
 const sw2=[...v.querySelectorAll(".swipe[data-evsw]")].find(x=>/Team sync/.test(x.textContent));
 calls.length=0;await swipe(sw2.querySelector(".front"));sw2.querySelector(".del").click();await W(400);
 ok(/This Event Only/.test(layer())&&/All Future Events/.test(layer())&&!calls.some(c=>c[0]==="/api/calendar/change"),"a repeating event asks which ones first");
 await close();
 const sw3=[...v.querySelectorAll(".swipe[data-evsw]")].find(x=>/Team sync/.test(x.textContent)).querySelector(".front");
 T("touchstart",sw3,200,300);await W(600);T("touchend",sw3,200,300);await W(400);
 ok(/This Event Only/.test(layer())&&!/^Delete$/m.test([...d.querySelectorAll("#layer .asheet button")].map(b=>b.textContent).join("\n")),"long-press a repeating event: straight to which ones (one question, not two)");
 await close();
 // Goals: the same gesture
 w.eval('nav("#/goals")');await W(800);
 const g=d.querySelector('#v-goals .swipe[data-swrm^="goal|g1|"]');ok(g,"a goal row swipes too");
 if(g){calls.length=0;await swipe(g.querySelector(".front"));ok(g.classList.contains("open"),"swipe a goal left: Delete shows");
  g.querySelector(".del").click();await W(300);ok(calls.some(c=>c[0]==="/api/goals/g1"&&c[1]==="DELETE"),"tap Delete: the goal is deleted");}
 // every Edit ⊖ row speaks the same language
 ok(/class="swipe ed-sw"/.test(w.eval('edRow("trip|t1|Tokyo","<button class=\\"row\\">Tokyo</button>")'))&&/>Delete</.test(w.eval('edRow("trip|t1|Tokyo","x")')),"edRow rows swipe left to Delete");
 ok(/>Remove</.test(w.eval('edRow("rss|x|Feed","x")')),"…and say Remove where that's the right word");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
