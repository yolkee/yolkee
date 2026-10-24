// Goals: your goals first, then Today: a race to the flag counting every goal planned today (weekend goals on
// weekends), one gold medal a day, and the Medal Room; reminder time + days.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/goals":{medals:{today:{total:2,done:1,gold:false},won:[{day:"2026-10-12"},{day:"2026-10-10"}],count:2},goals:[{id:"g1",title:"Sleep by 11",remind:"23:00",times:["23:00"],days:[0,1,2,3,4,5,6],score:80,streak:3,today:"",planned_today:true,kind:"daily"},{id:"g2",title:"Run 3k",remind:"",days:[0,2,4],score:50,streak:0,today:"done",planned_today:true},{id:"g3",title:"Long hike",remind:"",days:[5,6],score:0,streak:0,today:"",planned_today:false}],score:65,done:[]},"/api/goals/g1/check":{goal:"Sleep by 11",score:85,streak:4,today:"done"},"/api/goals/suggest":{goals:[{title:"Walk after lunch",why:"Your steps dip at noon",emoji:"🚶",times:["13:00"],days:[0,1,2,3,4]},{title:"Lights out by 10:45",why:"You averaged 6.8 h of sleep",emoji:"😴",times:["23:00"],days:[0,1,2,3,4,5,6]}]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/goals",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body)(w.__p=w.__p||[]).push([String(u),o.body]);if(/\/check$/.test(String(u))&&/"done"/.test(o.body))Object.assign(R["/api/goals"].medals.today,{done:2,gold:true});const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const v=d.querySelector("#v-goals");
 ok(!/short|long term|this month/i.test(v.textContent),"one list: no short/long-term split");
 ok(!v.querySelector(".g-ring"),"no percentage ring");
 const rc=v.querySelector('[data-race="today"]');ok(rc&&/1 of 2 done/.test(rc.textContent)&&rc.querySelector(".race-run").style.left==="50%"&&/🏁/.test(rc.textContent),"Today: the runner is halfway to the flag (1 of 2)");
 ok(v.querySelectorAll(".race").length===1&&!v.querySelector(".fq-hero"),"one Today card, no big suggest banner");
 ok(v.querySelector("[data-goal]").compareDocumentPosition(rc)&4,"your goals come first, Today under them");
 ok(!v.querySelector('[data-goal="g3"]')&&/Not Today/.test(v.querySelector("#gOff").textContent),"not a weekend: the weekend goal stays out of the list (folded under Not Today)");
 v.querySelector("#gOff").click();await W(400);ok(d.querySelector('#v-goals [data-goal="g3"].g-off')&&/Sat & Sun/.test(d.querySelector("#v-goals").textContent),"tap Not Today: there it is, Sat & Sun");
 d.querySelector("#gOff").click();await W(400);
 {const ic=[...d.querySelectorAll("#v-goals .g-ic")].map(x=>x.style.background);ok(new Set(ic).size===ic.length,"each goal has its own picture and color: "+ic.join(" "));}
 const r1=v.querySelector('[data-goal="g1"]');ok(/11:00 PM/.test(r1.textContent)&&/🔥 3/.test(r1.textContent)&&!/80%/.test(r1.textContent),"each goal: reminder time and streak (no percentage)");
 r1.querySelector("[data-gchk]").click();await W(300);
 ok(d.querySelector(".cheer")&&/4 days in a row/.test(d.querySelector(".cheer").textContent)&&d.querySelector(".confetti"),"tap the circle: confetti and a cheer with the streak");
 ok((w.__p||[]).some(p=>p[0]==="/api/goals/g1/check"&&/"done"/.test(p[1])),"saved as done today");
 await W(1500);ok(d.querySelector(".medal-pop")&&/Gold/.test(d.querySelector(".medal-pop").textContent),"the last goal for today: a gold medal");
 ok(d.querySelector('[data-race="today"].won .race-end .medal')&&d.querySelector('[data-race="today"] .race-run').style.left==="100%","…the runner reaches the finish and the flag becomes the medal");
 d.querySelector("#gMedals").click();await W(300);{const mr=[...d.querySelectorAll(".sheet")].pop();
  ok(mr&&/Medal Room/.test(mr.textContent)&&mr.querySelectorAll(".mr-m").length===2&&/Oct 12/.test(mr.textContent)&&/Oct 10/.test(mr.textContent)&&/2/.test(mr.querySelector(".mr-top").textContent),"Medal Room: every gold with the day you won it");
  mr.querySelector(".navbtn.l").click();await W(200);}
 await W(2600);d.querySelector("#gAdd").click();await W(300);
 const sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh.querySelector("#geT")&&sh.querySelectorAll(".ge-idea").length===6&&!sh.querySelector("#geWhen").classList.contains("open")&&sh.querySelector("#geSave").disabled,"new goal: a big name field, one-tap ideas; reminders off; Add waits for a name");
 sh.querySelector('[data-idea="Drink water"]').click();await W(50);
 ok(sh.querySelector("#geT").value==="Drink water"&&sh.querySelector("#geWhen").classList.contains("open")&&sh.querySelectorAll(".ge-pill.on").length===2,"tap an idea: name + sensible times filled in");
 ok(/nudge you at 10:00 AM and 3:00 PM, every day/.test(sh.querySelector("#geSum").textContent),"a plain sentence says what will happen");
 sh.querySelector('[data-t="18:00"]').click();await W(30);sh.querySelector('[data-dm="wd"]').click();await W(30);
 ok(/3:00 PM and 6:00 PM, on weekdays/.test(sh.querySelector("#geSum").textContent),"tap times and Weekdays: the sentence follows");
 sh.querySelector('[data-dm="custom"]').click();await W(30);ok(!sh.querySelector("#geDays").hidden,"Pick days shows the week");sh.querySelector('[data-dm="wd"]').click();await W(30);
 sh.querySelector("#geSave").click();await W(500);
 const add=(w.__p||[]).filter(p=>p[0]==="/api/goals").pop();const b=add&&JSON.parse(add[1]);
 ok(b&&b.title==="Drink water"&&b.times.join()==="10:00,15:00,18:00"&&b.days.sort().join()==="0,1,2,3,4","saved: three times a day, weekdays");
 // ✨ Yolkee suggests goals from what it knows
 w.eval('document.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click())');await W(300);w.eval("loadGoals()");await W(500);
 d.querySelector("#gAI").click();await W(600);const gs=[...d.querySelectorAll(".sheet")].pop();
 ok(gs.querySelectorAll(".gs-card").length===2&&/steps dip at noon/.test(gs.textContent)&&/1:00 PM/.test(gs.textContent),"✨ suggestions, each with why (from your data) and a time");
 gs.querySelector('[data-pick="1"]').click();await W(50);ok(/Add 1 Goal/.test(gs.querySelector("#gsSave").textContent),"keep the ones that fit");
 gs.querySelector("#gsSave").click();await W(500);
 const ad=(w.__p||[]).filter(p=>p[0]==="/api/goals").pop();ok(ad&&JSON.parse(ad[1]).title==="Walk after lunch"&&JSON.parse(ad[1]).times.join()==="13:00","added with its reminder time");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
