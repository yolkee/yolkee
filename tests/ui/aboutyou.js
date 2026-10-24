// About you: a Name row (first/last); every "What Yolkee knows" row goes where you can fill it in; routines/likes by tapping.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/profile":{doc:"",phone:"",email:"",addresses:{},address_fields:{},first:"",last:"",vault:[],suggested:[]},"/api/profile/name":{first:"Jordan",last:"Lee"},"/api/memory":{memory:[]},
 "/api/identity/knowledge":{percent:20,topics:[{key:"name",label:"Your name",known:false,count:0},{key:"contact",label:"Phone and email",known:false,count:0},{key:"places",label:"Home and work addresses",known:false,count:0},
   {key:"work",label:"Work or school",known:false,count:0},{key:"food",label:"Food and drinks",known:false,count:0},{key:"travel",label:"How you travel",known:false,count:0},{key:"routine",label:"Your routines",known:false,count:0},{key:"likes",label:"What you enjoy",known:false,count:0}]},
 "/api/food":{prefs:{allergies:[],quiz_at:0},meals:{}},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const top=()=>[...d.querySelectorAll(".sheet")].pop();
 w.eval("loadAbout()");await W(600);const nr=d.querySelector("#nmRow");ok(nr&&/Name/.test(nr.textContent)&&/Add/.test(nr.textContent),"About you starts with your Name");
 nr.click();await W(300);ok(top().querySelector('#nF[autocomplete="given-name"]')&&top().querySelector('#nL[autocomplete="family-name"]'),"first and last name (iPhone can fill them)");
 top().querySelector("#nF").value="Jordan";top().querySelector("#nL").value="Lee";top().querySelector(".navbtn.r").click();await W(400);
 const np=(w.__p||[]).find(p=>p[0]==="/api/profile/name");ok(np&&JSON.parse(np[1]).first==="Jordan"&&JSON.parse(np[1]).last==="Lee","saved");
 const K=JSON.parse(JSON.stringify(w.eval("null")||null));
 const open=async()=>{w.eval('api("/api/identity/knowledge").then(k=>knowSheet(k))');await W(400);};
 const tap=async k=>{top().querySelector(`[data-kt="${k}"]`).click();await W(500);};
 await open();await tap("name");ok(top().querySelector("#nF"),"Your name → the name fields");top().querySelector(".navbtn.l").click();await W(300);
 d.querySelectorAll(".sheet").forEach(()=>{});w.eval('document.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click())');await W(300);
 await open();await tap("food");ok(w.location.hash==="#/food","Food and drinks → the Food tab (the quiz)");
 await open();await tap("travel");ok(w.location.hash==="#/travel","How you travel → Travel preferences");
 await open();await tap("routine");ok(/usual rhythm/.test(top().textContent)&&top().querySelector('[data-c="Early riser"]')&&top().querySelector("#kcLearn"),"Your routines → tap what fits, or let Yolkee figure it out");
 top().querySelector('[data-c="Early riser"]').click();top().querySelector('[data-c="Gym in the morning"]').click();top().querySelector(".navbtn.r").click();await W(400);
 const mp=(w.__p||[]).filter(p=>p[0]==="/api/memory").pop();ok(mp&&JSON.parse(mp[1]).text==="Routines: Early riser, Gym in the morning","saved as one clear fact");
 w.eval('document.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click())');await W(300);
 await open();ok(!top().querySelector("#kLearn,#kMore,#kMem,#kDown")&&!/See Everything|Download a Copy|Ask Me a Few|Learn About Me/.test(top().textContent),"no extra buttons under the list: just what it knows");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
