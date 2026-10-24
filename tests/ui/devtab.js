// Developer tab: send what should change (with a screenshot); Need Me · Running (live clock) · Done (finish time);
// Restart & Update on top of Done (asks first, Face ID), Undo; the row shows only when Developer mode is on.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];
const DEV={checks:[{label:"Developer mode is on",ok:true},{label:"Source folder",ok:true},{label:"Your AI: Claude Code",ok:true},{label:"Tests can run",ok:true},{label:"Git",ok:true},{label:"yolkee-dev works",ok:true}],on:true,here:false,repo:"/Users/me/src/yolkee",build:"dev-abc1234-1",ready:1,job:null,app:true,
 last:{at:now-3600,build:"dev-aaa",backup:"/x"},auto:true,auto_in:42,
 history:[{at:now-3600,build:"dev-aaa",head:"aaa1111",changes:["Shorter news cards","Swipe to delete"],by:"auto"}],
 items:[{chat:11,title:"Fix the heart animation",status:"need_me",started:now-900,updated:now-60,finished:null,summary:"Should it beat at your resting heart rate?",installed:false},
  {chat:12,title:"Add a dark mode switch",status:"running",started:now-125,updated:now-5,finished:null,summary:"",installed:false},
  {chat:13,title:"Shorter news cards",status:"done",started:now-1500,updated:now-600,finished:now-600,summary:"News cards are one line now.\nTry it in News.",installed:false}]};
const CHAT12={chat:{id:12,title:"Dev · Add a dark mode switch"},messages:[{id:91,prompt:"Change Yolkee: Add a dark mode switch",status:"running",created_at:now-125,updated_at:now-5,result:"",
  steps:[{kind:"tool",text:"Read yolkee/static/index.html",ts:now-100},{kind:"tool",text:"Run: yolkee-dev test",ts:now-10}],approvals:[],attachments:[],files:[]}]};
const R={"/api/chats/12":CHAT12,"/api/ping":{ok:true,authed:true,build:"dev-abc1234-1"},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/dev":DEV};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/dev",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    const body=p==="/api/dev/tasks"?{chat:14,task:99}:R[p]||{ok:true};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2600);const d=dom.window.document,w=dom.window;let v=d.querySelector("#v-dev");
 ok(v&&/Developer/.test(v.querySelector(".large")?.textContent||""),"Developer tab");
 ok([...v.querySelectorAll("[data-dvseg]")].map(b=>b.dataset.dvseg).join()==="running,need_me,done"&&/Need Me · 1/.test(v.textContent)&&/Running · 1/.test(v.textContent)&&/Done · 1/.test(v.textContent),"Running · Need Me · Done (in that order), with counts");
 v.querySelector('[data-dvseg="need_me"]').click();await W(300);v=d.querySelector("#v-dev");
 ok(v.querySelector('[data-dvseg="need_me"].on')&&/resting heart rate/.test(v.textContent)&&/Reply/.test(v.textContent),"opens on Need Me: its question, Reply");
 v.querySelector('[data-dvgo="11"]').click();await W(300);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/"chat_id":11/.test(p[1])&&/yolkee-dev test/.test(p[1])),"Need Me → Go On: it carries on (tests, then save)");
 v=d.querySelector("#v-dev"); v.querySelector('[data-dvseg="running"]').click();await W(300);v=d.querySelector("#v-dev");
 const live=v.querySelector(".dv-live");const t0=live&&live.textContent;await W(1300);
 ok(live&&/Working · 2:\d\d/.test(t0)&&live.textContent!==t0,"Running: a live clock ("+t0+" → "+live.textContent+")");
 v.querySelector('[data-dvseg="done"]').click();await W(300);v=d.querySelector("#v-dev");
 ok(/Finished/.test(v.textContent)&&/took 15 min/.test(v.textContent)&&/News cards are one line/.test(v.textContent),"Done: when it finished, how long it took, what changed");
 ok(!v.querySelector("#dvUpd")&&!/Installed/.test(v.querySelector(".section:has([data-dvchat])")?.textContent||""),"Done shows only finished changes (no versions mixed in)");
 const sf=v.querySelector("#dvSet"),vr=v.querySelector("#dvVer");ok(sf&&vr&&sf.compareDocumentPosition(vr)&4&&/yolkee/.test(sf.textContent)&&/1 new/.test(vr.textContent),"at the bottom: Source Folder, then one Version row (1 new)");
 vr.click();await W(300);let vs=[...d.querySelectorAll(".sheet")].pop();
 ok(vs&&/Version/.test(vs.textContent)&&vs.querySelector("#dvUpd")&&vs.querySelector("#dvUndo")&&vs.querySelectorAll("[data-dvv]").length===1&&!/Shorter news cards/.test(vs.textContent),"tap Version: the update, one line per version (folded), Undo");
 vs.querySelector("[data-dvv]").click();await W(200);vs=[...d.querySelectorAll(".sheet")].pop();
 ok(/Shorter news cards/.test(vs.textContent)&&/Installed by itself/.test(vs.textContent),"tap a version: what it carried and how it went in");
 const up=vs.querySelector("#dvUpd");up.click();await W(300);const as=[...d.querySelectorAll(".sheet,.as-sheet,.action-sheet,[class*=action]")].pop();
 const btn=[...d.querySelectorAll("button")].find(b=>b.textContent.trim()==="Restart & Update"&&!b.closest("#v-dev"));
 ok(btn&&/tests run first/i.test(d.body.textContent),"asks first, says the tests run first");
 btn.click();await W(500);ok(posts.some(p=>p[0]==="/api/dev/update"),"Restart & Update → the Mac installs it");
 // send a change
 DEV.job=null;v.querySelector('[data-dvseg="done"]').click();await W(300);v=d.querySelector("#v-dev");
 ok(!v.querySelector("textarea, form"),"no second box at the top: the field at the bottom is the one you use");
 const inp=d.querySelector("#input");ok(/Tell the developer what to change/.test(inp.placeholder)&&d.querySelector("#devBtn").hidden,"…it says it goes to the developer (no extra developer button)");
 inp.value="The Send button is too small";inp.dispatchEvent(new w.Event("input"));d.querySelector("#send").click();await W(400);
 ok(posts.some(p=>p[0]==="/api/dev/tasks"&&/Send button is too small/.test(p[1])),"Send: your AI gets it");
 ok(w.location.hash==="#/dev/14"&&!inp.value,"…you land in its own chat in Developer and watch it work ("+w.location.hash+")");
 w.location.hash="#/dev";await W(400);w.eval("DV.seg='done'");await w.loadDev();await W(300);v=d.querySelector("#v-dev");
 ok(d.querySelector("#navDev")&&!d.querySelector("#navDev").hidden,"the Developer row shows (Developer mode is on)");
 w.eval('S.dev={here:false,mac:"Mac",devices:[]}');w.devShow();            // the device list (Profile) never touches Developer mode
 ok(!d.querySelector("#navDev").hidden,"loading your devices doesn't switch the Developer row off");
 ok(w.localStorage.getItem("yolkee.devOn")==="1"||JSON.stringify(w.localStorage).includes("devOn"),"remembered, so the row never blinks away");
 w.devSheet();await W(400);{const sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh&&sh.querySelectorAll("#dvChecks .row").length===6&&/✓ Ready/.test(sh.textContent),"the Developer sheet says it works: every line ✓ and Ready");}
 // a request opens in the Developer tab (its steps, live), never in Chats; delete from there
 w.location.hash="#/dev";await W(500);DEV.items.forEach(()=>{});w.eval("DV.seg='running'");await w.loadDev();await W(300);
 d.querySelector('#v-dev [data-dvchat="12"]').click();await W(700);v=d.querySelector("#v-dev");
 ok(w.location.hash==="#/dev/12"&&/Add a dark mode switch/.test(v.textContent)&&/Working ·/.test(v.textContent),"tap a request: its own page in Developer, live status");
 ok(/2 steps/.test(v.textContent)&&/yolkee-dev test/.test(v.querySelector(".dv-now").textContent),"…every step, and what it's doing right now");
 ok(!/Change Yolkee:/.test(v.textContent),"…in your words, not the AI's instructions");
 posts.length=0;v.querySelector("[data-dvstop]").click();await W(300);ok(posts.some(p=>p[0]==="/api/tasks/91/stop"),"Stop: a running request can be stopped right there");
 ok(!v.querySelector("textarea")&&!/Ask for something else/.test(v.textContent),"one field only: the one at the bottom (no second box on the page)");
 posts.length=0;{const inp=d.querySelector("#input");inp.value="Also make it softer";w.eval("submit()");await W(500);
  const p=posts.find(x=>x[0]==="/api/tasks"),b=p&&JSON.parse(p[1]);
  ok(b&&b.chat_id===12&&b.prompt==="Also make it softer"&&!posts.some(x=>x[0]==="/api/dev/tasks"),"still working: what you add joins this same request (no waiting to send it again)");}
 CHAT12.messages.push({id:92,prompt:"Also make it softer",status:"queued",created_at:now,updated_at:now,result:"",steps:[],approvals:[],attachments:[],files:[]});
 await w.devDetail(12);await W(300);v=d.querySelector("#v-dev");
 ok(/Up next/.test(v.querySelectorAll(".dv-turn")[1]?.textContent||""),"…and shows Up next under it");CHAT12.messages.pop();
 CHAT12.messages[0].status="done";await w.devDetail(12);await W(300);posts.length=0;
 {const inp=d.querySelector("#input");w.eval('S.atts=[{id:"a1",name:"shot.png"}]');inp.value="Make it bigger, like this";w.eval("submit()");await W(500);
  const p=posts.find(x=>x[0]==="/api/tasks"),b=p&&JSON.parse(p[1]);
  ok(b&&b.chat_id===12&&b.prompt==="Make it bigger, like this"&&b.attachments.join()==="a1"&&!posts.some(x=>x[0]==="/api/dev/tasks"),"the field at the bottom answers this request: words and a picture together");}
 v=d.querySelector("#v-dev"); posts.length=0;v.querySelector("#dvDel").click();await W(300);[...d.querySelectorAll("button")].find(b=>b.textContent.trim()==="Delete").click();await W(400);
 ok(posts.some(p=>p[0]==="/api/dev/12")&&w.location.hash==="#/dev","Delete This Request → gone, back to Developer");
 // swipe left on a request → Delete (no need to open it); a screenshot shows as a picture before you send
 w.location.hash="#/dev";await W(400);w.eval("DV.seg='done'");await w.loadDev();await W(300);v=d.querySelector("#v-dev");
 const sw=v.querySelector('.swipe[data-dvsw="13"]');ok(sw&&sw.querySelector(".front [data-dvchat]")&&/Delete/.test(sw.querySelector(".del").textContent),"each request swipes left to Delete");
 posts.length=0;sw.querySelector(".del").click();await W(400);ok(posts.some(p=>p[0]==="/api/dev/13"),"…and Delete removes it from the list");
 w.eval('S.atts=[{id:"u1__shot.png",name:"shot.png",preview:"blob:x/1"}]');posts.length=0;d.querySelector("#input").value="Look at this";d.querySelector("#send").click();await W(400);
 ok(posts.some(p=>p[0]==="/api/dev/tasks"&&/u1__shot\.png/.test(p[1])),"a screenshot added with + goes with it");
 ok(JSON.stringify(w.eval("phoneBar()"))==='["inbox","calendar","chat","health","yolkee"]',"the iPhone tab bar: Inbox, Calendar, Chat (in the middle), Health + Profile");
 d.querySelectorAll(".sheet .navbtn.l").forEach(b=>b.click());w.location.hash="#/dev";await W(300);w.eval("DV.seg='done'");await w.loadDev();await W(300);
 d.querySelector("#dvVer").click();await W(1300);{const vs2=[...d.querySelectorAll(".sheet")].pop();
 ok(/installs by itself in 4\ds/.test(vs2.querySelector("#dvUpd").textContent),"auto-install: a live countdown ("+vs2.querySelector("#dvUpd small").textContent+")");
 ok(/:\d\d:\d\d/.test(vs2.querySelector("[data-dvv]").textContent),"each version: its exact time, to the second");}
 // Clear All: every finished request in one tap (asks first); none while you look at Running
 d.querySelectorAll(".sheet .navbtn.l").forEach(b=>b.click());w.eval("DV.seg='running'");await w.loadDev();await W(300);
 ok(!d.querySelector("#dvClear"),"Running: no Clear All (those are still working)");
 w.eval("DV.seg='done'");await w.loadDev();await W(300);posts.length=0;d.querySelector("#dvClear").click();await W(300);
 ok(/Ones still working stay/.test(d.body.textContent)&&!posts.length,"Clear All asks first, says running ones stay");
 [...d.querySelectorAll("button")].filter(b=>b.textContent.trim()==="Clear All"&&b.id!=="dvClear").pop().click();await W(400);
 ok(posts.some(p=>p[0]==="/api/dev/clear"),"…then clears them on the Mac");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
