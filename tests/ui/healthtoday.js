// Health → Today, from the ring: readiness, last night, HRV against your usual, heart now, advice, and Ask About Today.
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const L=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const rec={id:"aaaaaaaaaaaa",title:"Lipid panel",date:"2026-06-02",added:1,source:"upload",summary:"LDL is high.",read:true,file:"lipids.pdf",has_text:true,
  values:[{name:"LDL",value:"162",unit:"mg/dL",range:"<100",flag:"high"},{name:"HDL",value:"55",unit:"mg/dL",range:">40",flag:"normal"}]};
let allowed=false;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/health/overview":{metrics:{sleep:{label:"Sleep",unit:"h",series:[{day:L(new Date(Date.now()-864e5)),value:7.1},{day:L(new Date()),value:5.9}]},hrv:{label:"HRV",unit:"ms",series:[{day:L(new Date(Date.now()-864e5)),value:52},{day:L(new Date()),value:35}]}},last_sync:"Today 9:00 PM",wear:{source:"Oura",day:"2026-10-26",values:{sleep:5.9,sleepscore:64,hrv:35,resting:60,readiness:62},usual:{hrv:50,resting:52},synced:Date.now()/1000-180,hr:71,hr_at:new Date().toISOString(),hr_series:[0,1,2,3].map(i=>[new Date(Date.now()-(3-i)*36e5).toISOString(),60+i*3]),advice:["Your body is still recovering: go easy today, an early night helps most."]}},"/api/health/ask-phone":{sent:1},"/api/health/setup":{url:"https://m.ts.net/hook/health/abc"},"/api/health/shortcut":{url:"/x.shortcut"},"/api/health/shortcut/mac":{ok:true},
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
  w.location.hash="#/health";await W(900);const c=d.querySelector("#v-health .wt");
  const ok=(x,m)=>{console.log((x?"ok   ":"Error: ")+m);if(!x)errs.push(m);};
  ok(c&&/Oura · updated 3 min ago/.test(c.textContent),"Today, from Oura, with how fresh it is");
  ok(/62/.test(c.querySelector(".wt-ring")?.textContent||"")&&c.querySelector(".wt-ring").classList.contains("low")&&/Readiness/.test(c.textContent),"readiness 62 in a red ring");
  ok(/5h 54m/.test(c.textContent)&&/score 64/.test(c.textContent)&&/usual 50 ms/.test(c.textContent)&&/Heart rate today/.test(c.textContent)&&c.querySelector(".wl-svg path")&&/71/.test(c.textContent),"last night, HRV against usual, the heart through today");
  ok(/still recovering/.test(c.querySelector(".wt-adv")?.textContent||""),"one plain line of advice");
  const charts=[...c.querySelectorAll(".wc-fold .wc")];
  ok(c.querySelector("details.wc-fold:not([open])")&&/Past 2 Weeks/.test(c.textContent),"today first; the past two weeks one tap away");
  ok(charts.length===2&&charts[0].querySelector("rect")&&charts[1].querySelector("path")&&/avg 6h 30m/.test(charts[0].textContent),"…as charts on the same 14 days: sleep bars, HRV line, with the average");
  c.querySelector("#wtAsk").click();await W(400);ok(sent.some(t=>/Oura numbers for today/.test(t)&&/readiness 62/.test(t)),"Ask About Today goes to Chat with the numbers");
  console.log("errors:",errs);process.exit(errs.length?1:0);})();
