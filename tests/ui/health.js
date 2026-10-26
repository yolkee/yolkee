process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const rec={id:"aaaaaaaaaaaa",title:"Lipid panel",date:"2026-06-02",added:1,source:"upload",summary:"LDL is high.",read:true,file:"lipids.pdf",has_text:true,
  values:[{name:"LDL",value:"162",unit:"mg/dL",range:"<100",flag:"high"},{name:"HDL",value:"55",unit:"mg/dL",range:">40",flag:"normal"}]};
let allowed=false;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/health/overview":{metrics:{},last_sync:"Today 9:00 PM"},"/api/health/ask-phone":{sent:1},"/api/health/setup":{url:"https://m.ts.net/hook/health/abc"},"/api/health/shortcut":{url:"/x.shortcut"},"/api/health/shortcut/mac":{ok:true},
 "/api/health/allow":{ok:true,allowed:true},"/api/health/medications":{medications:[]},"/api/health/wearables/whoop/start":{url:"https://api.prod.whoop.com/oauth/oauth2/auth?x"},"/api/health/wearables/whoop/app":{ok:true},"/api/health/wearables/whoop/auto":{ok:true,chat_id:5,id:9},
 "/api/health/wearables":{apps:[{id:"whoop",name:"WHOOP",icon:"whoop.com",dev:"https://developer-dashboard.whoop.com/",scopes:"read",has_app:false,auto:true,connected:false},{id:"oura",name:"Oura",icon:"ouraring.com",dev:"x",scopes:"y",has_app:false,connected:true,synced:1}],redirect:"https://m.ts.net/connect/callback",other:{garmin:"Through Apple Health",fitbit:"Export"}},"/api/health/portals":{portal:{name:"MGB",url:"https://pg.example.org/",site:"pg.example.org"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/health",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.open=()=>({});w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push(o.method+" "+p);
    if(p==="/api/health/allow")allowed=true;
    let body;
    if(p==="/api/health/records"&&o&&o.method==="POST")body={record:{...rec,id:"bbbbbbbbbbbb",title:"New report",read:false,values:[]}};
    else if(p==="/api/health/records")body={records:[rec],trends:[{name:"LDL",unit:"mg/dL",points:[{date:"2026-06-02",value:"162",flag:"high"},{date:"2026-01-02",value:"150",flag:"high"}]}],portals:[{name:"MGB",url:"https://pg.example.org/",site:"pg.example.org",state:"sync"},{name:"MyChart",url:"https://mc.example.org/",site:"mc.example.org",state:"connect"}],
      summary:{groups:[{group:"Cholesterol",rows:[{key:"ldl",name:"LDL",unit:"mg/dL",range:"<100",latest:{date:"2026-06-02",value:"162",unit:"mg/dL",flag:"high"},
        points:[{date:"2026-06-02",value:"162",unit:"mg/dL",flag:"high"},{date:"2026-01-02",value:"150",unit:"mg/dL",flag:"high"}]}]}],profile:{medications:["Lisinopril 10 mg"],allergies:[],conditions:[]},attention:[{key:"ldl",name:"LDL",range:"<100",sources:["Quest"],latest:{date:"2026-06-02",value:"162",unit:"mg/dL",flag:"high"}}],counts:{results:2,sources:1}},known:[{name:"MyChart",url:""},{name:"Labcorp",url:"https://patient.labcorp.com/"}],apps:[{name:"Oura",url:"https://cloud.ouraring.com/",note:"Sleep"},{name:"Fitbit",url:"",export:"https://takeout.google.com/"}],allowed};
    else {const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];body=R[k]||{};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body)),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const w=dom.window,d=w.document;const sent=[];w.submit=t=>sent.push(t);w.askChat=t=>sent.push(t);
  const top=()=>[...d.querySelectorAll(".sheet")].pop();
  console.log("overview:",!d.querySelector("#hxOverview").hidden?"shown first":"Error: overview hidden","rows:",d.querySelectorAll("[data-hx]").length,"meds:",d.querySelectorAll(".hx-chips i").length,d.querySelector(".hx-ar")?.textContent);
  d.querySelector("[data-hx]").click();await W(200);
  console.log("history:",top().querySelectorAll(".hv-row").length,top().querySelector(".hx-chart")?"chart":"Error: no chart");
  top().querySelector(".navbtn.l").click();await W(200);
  console.log(!d.querySelector("[data-htab]")&&d.querySelector("#hxAdd2")?"no Overview/Records switch, one Add Data":"Error: still a records tab");
  d.querySelector("[data-med]").click();await W(300);top().querySelector("#mdAsk").click();await W(300);top()?.querySelector("#haGo")?.click();await W(300);
  console.log(sent.some(t=>t.includes("Lisinopril"))?"tap a medicine → chat":"Error: med ask",JSON.stringify(sent.slice(-1)).slice(0,60));
  d.querySelector("#medAdd").click();await W(300);top().querySelector("#mdN").value="Vitamin D";top().querySelector("#mdD").value="1000 IU";top().querySelector('[data-of="Once a day"]').click();
  top().querySelector(".navbtn.r").click();await W(300);console.log(posts.includes("POST /api/health/medications")?"add medicine ok":"Error: add med");
  console.log(!/Hospitals|Connect a Hospital|Connect an App|WHOOP|Oura/i.test(d.querySelector("#v-health").textContent)&&!d.querySelector("[data-pconnect],[data-wear]")?"no hospitals, no other apps":"Error: hospitals/apps still shown");
  console.log("reports in the overview:",d.querySelectorAll('#hxOverview [data-edl="recs"] [data-rec]').length);
  d.querySelector('[data-edit="recs"]').click();await W(50);
  console.log(d.querySelector('[data-edl="recs"]').classList.contains("editing")?"edit mode":"Error: no edit mode");
  d.querySelector('[data-rm^="rec|"]').click();await W(200);
  [...d.querySelectorAll(".as-btn,.action-sheet button,button")].find(b=>b.textContent.trim()==="Delete"&&b.closest(".scrim,.as,.asheet,.actionsheet,#layer"))?.click();await W(300);
  console.log(posts.some(p=>p.startsWith("DELETE /api/health/records/"))?"report deleted":"Error: delete report "+posts.filter(p=>p.startsWith("DELETE")).join());
  d.querySelector('[data-edit="recs"]').click();
  d.querySelector("[data-rec]").click();await W(200);
  console.log("record sheet values:",top().querySelectorAll(".hv-row").length, top().querySelector(".hv-v.high")?"flag ok":"Error: no flag");
  top().querySelector("#rcAsk").click();await W(300);
  console.log(posts.includes("POST /api/health/allow")&&sent.some(t=>t.includes("Lipid panel"))?"allowed once, then asks directly":"Error: consent flow");
  await w.addReports([new w.File(["x"],"cbc.pdf",{type:"application/pdf"})]);await W(300);
  console.log(posts.includes("POST /api/health/records")&&sent.some(t=>t.startsWith("I added a health report"))?"upload ok":"Error: upload");
  [...d.querySelectorAll(".scrim")].forEach(x=>x.click());w.location.hash="#/health";await W(800);
  d.querySelector("#hxAdd2").click();await W(200);{const a=top();
  console.log(a&&/Add Data/.test(a.textContent)&&a.querySelectorAll(".ha-opt").length===4&&!/Hospital/i.test(a.textContent)&&a.querySelectorAll("[data-wadd]").length===2?"Add Data: Apple Health, a Lab Report, Oura or WHOOP":"Error: add sheet");
  console.log(/Connected · synced/.test(a.querySelector('[data-wadd="oura"]').textContent)?"connected ring shows when it synced":"Error: oura status");
  a.querySelector('[data-wadd="whoop"]').click();await W(300);{const c=top();
    console.log(c.querySelectorAll("[data-copy]").length===4&&c.querySelector('[data-copy="https://m.ts.net/connect/callback"]')&&c.querySelector('[data-copy="https://m.ts.net"]')&&/privacy policy, terms of service/.test(c.textContent)?"connect: name, about, redirect, web pages to copy":"Error: copy boxes");
    const ev=new w.Event("paste",{bubbles:true,cancelable:true});ev.clipboardData={getData:()=>"Client ID\n0123456789abcdef0123\nClient Secret\nfedcba9876543210fedcba98"};
    c.querySelector("#wId").dispatchEvent(ev);
    console.log(c.querySelector("#wId").value==="0123456789abcdef0123"&&c.querySelector("#wSec").value==="fedcba9876543210fedcba98"?"one paste fills both keys":"Error: paste split");
    c.querySelector("#wGo").click();await W(300);
    console.log(posts.includes("POST /api/health/wearables/whoop/app")&&posts.includes("POST /api/health/wearables/whoop/start")?"connect saves keys, then signs in":"Error: connect");}
  [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(200);
  d.querySelector("#hxAdd2").click();await W(200);top().querySelector('[data-wadd="whoop"]').click();await W(300);{const c=top();
    console.log(c.querySelector("#wAuto")&&c.querySelector("details.hs-fold #wGo")&&!c.querySelector("details.hs-fold").open?"Set It Up for Me first, the by-hand steps folded":"Error: auto button");
    c.querySelector("#wAuto").click();await W(400);
    console.log(posts.includes("POST /api/health/wearables/whoop/auto")&&w.location.hash==="#/chat/5"?"Set It Up for Me: opens the chat where it happens":"Error: auto opens chat "+w.location.hash);}
  w.location.hash="#/health";await W(600);
  d.querySelector("#hxAdd2").click();await W(200);top().querySelector('[data-wadd="oura"]').click();await W(200);
  console.log(/Sync Now/.test(d.body.textContent)&&/Disconnect/.test(d.body.textContent)?"connected ring: sync or disconnect":"Error: oura menu");
  [...d.querySelectorAll("button")].find(b=>b.textContent.trim()==="Cancel"&&!b.closest(".sheet"))?.click();await W(200);
  d.querySelector("#hxAdd2").click();await W(200);}{const a=top();
  a.querySelector("#haApple").click();await W(100);
  console.log(/Export All Health Data/.test(a.textContent)&&a.querySelector("#haPick")&&a.querySelector("#haBack")?"Apple Health: 3 short steps and Choose export.zip":"Error: apple steps");
  a.querySelector("#hSync").click();await W(300);console.log(posts.some(p=>p.includes("/api/health/ask-phone"))?"sync asks the iPhone":"Error: no sync");
  w.appleHealthSheet();await W(200);}console.log(top().querySelector("#hQR")&&top().querySelector("#hMacAdd")?"apple health: add on Mac + QR":"Error: no QR");
  top().querySelector("#hMacAdd").click();await W(300);console.log(posts.some(p=>p.includes("/api/health/shortcut/mac"))?"opened on Mac":"Error: mac add");
  top().querySelector("#hHand").click();await W(200);console.log(top().querySelector("#hCopy")?"hand ok":"Error: no hand");
  console.log("errors:",errs);process.exit(0);})();
