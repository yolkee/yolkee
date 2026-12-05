// Developer → New Tab: say what you want, see it, add it (it says what it reads). Your tab shows in the sidebar and
// the iPhone drawer, with the app's own blocks: ask, checklist, counter, notes and read-only data.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const ICONS={leaf:'<path d="M5 19c0-8 5-13 14-14-1 9-6 14-14 14z"/>',star:'<circle cx="12" cy="12" r="8"/>'};
const TAB={id:"t1a2b3c4d",title:"Plant Care",icon:"leaf",color:"green",about:"Keep my plants alive",reads:["health"],
 blocks:[{type:"ask",title:"",placeholder:"Ask about your plants",ideas:["Why are the leaves yellow?"]},{type:"checklist",title:"Today",items:["Water the fern","Mist the orchid"],daily:true},
  {type:"counter",title:"Glasses",unit:"glasses",goal:2},{type:"notes",title:"Notes"},{type:"data",title:"Steps",source:"steps"}]};
let LIST=[];const VALS=[{},{done:[]},{today:1,week:[]},{text:"Fern by the window"},{kind:"chart",unit:"steps",latest:8000,avg7:7500,points:[{day:"2026-10-18",value:7000},{day:"2026-10-19",value:8000}]}];
const now=Date.now()/1000;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/dev":{on:true,here:true,repo:"/x/yolkee",build:"dev",ready:0,items:[],history:[],commits:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/dev",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body=R[p]||{ok:true};if(o&&o.method&&o.method!=="GET")posts.push([o.method,p,o.body||""]);
    if(p==="/api/ctabs"&&(!o||!o.method||o.method==="GET"))body={tabs:LIST,icons:ICONS,colors:{green:"#34c759",blue:"#0a84ff"}};
    if(p==="/api/ctabs/draft")body={tab:TAB,permissions:["Your health numbers"]};
    if(p==="/api/ctabs"&&o&&o.method==="POST"){const when=JSON.parse(o.body).tab.when||"";TAB.when=when;LIST=[{...TAB,due:when==="weekend",permissions:["Your health numbers"]}];body={tab:{...TAB}};}   // the Mac keeps it: the tab comes back with it
    if(p==="/api/ctabs/"+TAB.id)body={...TAB,permissions:["Your health numbers"],values:VALS};
    if(p===`/api/ctabs/${TAB.id}/state`){const b=JSON.parse(o.body);const v=JSON.parse(JSON.stringify(VALS));if(b.kind==="check")v[1].done=[b.value];if(b.kind==="count")v[2].today=2;body={...TAB,values:v};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const d=dom.window.document,w=dom.window;const top=()=>[...d.querySelectorAll(".sheet")].pop();
 let v=d.querySelector("#v-dev");ok(/Your Tabs/.test(v.textContent)&&v.querySelector("#ctNewBtn"),"Developer: Your Tabs, with New Tab");
 const sp=d.querySelector("#navCustom #navSpace");ok(sp&&/Create space/.test(sp.textContent),"the sidebar has Create space");
 sp.click();await W(200);ok(top()&&/Describe the space you want/.test(top().textContent),"…it opens the maker");[...d.querySelectorAll("button")].filter(b=>b.textContent==="Cancel").pop().click();await W(400);
 v.querySelector("#ctNewBtn").click();await W(200);let sh=top();ok(sh&&/Describe the space you want/.test(sh.textContent)&&sh.querySelector("#ctMake"),"New Space: describe it");
 sh.querySelector("#ctText").value="a plant care tab with a watering checklist";sh.querySelector("#ctMake").click();await W(400);sh=top();
 ok(posts.some(p=>p[1]==="/api/ctabs/draft"&&/plant care/.test(p[2])),"only your words go to make it");
 ok(sh.querySelector(".ct-prev")&&/Plant Care/.test(sh.textContent)&&/Water the fern/.test(sh.textContent)&&/Your steps will show here/.test(sh.textContent),"you see the tab before adding it");
 ok(/reads <b>your health numbers<\/b>/i.test(sh.querySelector(".ct-perm").innerHTML)&&/nothing leaves your Mac/.test(sh.textContent),"…and exactly what it reads");
 sh.querySelector("#ctAdd").click();await W(900);v=d.querySelector("#v-ct");
 ok(w.location.hash==="#/t/"+TAB.id&&v&&!v.hidden&&/Plant Care/.test(v.querySelector(".large").textContent),"Add Tab: it opens");
 ok(d.querySelector(`#navCustom a[href="#/t/${TAB.id}"]`),"…and it's in the sidebar");
 w.openDrawer();await W(200);ok([...d.querySelectorAll("#drawer .dr-row")].some(a=>/Plant Care/.test(a.textContent))&&d.querySelector("#drawer #drSpace"),"…and in the iPhone drawer, with Create space");w.closeDrawer();
 ok(v.querySelector(".large + .ai-ask")&&v.querySelectorAll("[data-ctchk]").length===2&&v.querySelector(".ct-count")&&v.querySelector(".ct-notes").value==="Fern by the window"&&v.querySelector(".cal-ch rect"),"the blocks: ask, checklist, counter, notes, steps chart");
 v.querySelector('[data-ctchk="1|0"]').click();await W(300);ok(posts.some(p=>p[1]===`/api/ctabs/${TAB.id}/state`&&/"kind":"check"/.test(p[2])),"tick: kept on the Mac");
 v.querySelector('[data-ctcnt="2|1"]').click();await W(300);ok(/2/.test(v.querySelector(".ct-count b").textContent)&&d.querySelector(".confetti"),"+ counts; reaching the goal celebrates");
 posts.length=0;v.querySelector(".ai-ask [data-aa]").click();await W(400);ok(posts.some(p=>p[1]==="/api/tasks"&&/About my \\"Plant Care\\" tab/.test(p[2])&&/leaves yellow/.test(p[2])),"tap an idea: Yolkee is asked, knowing which tab");
 w.location.hash="#/t/"+TAB.id;await W(600);v=d.querySelector("#v-ct");
 v.querySelector("#ctEdit").click();await W(200);ok([...d.querySelectorAll("button")].some(b=>/Change It…/.test(b.textContent))&&[...d.querySelectorAll("button")].some(b=>/Remove Tab/.test(b.textContent)),"change it or remove it");
 [...d.querySelectorAll("button")].filter(b=>b.textContent==="Cancel").pop().click();await W(400);
 ok(!w.homePinsHTML().includes(TAB.id),"not on Home until you say when");
 posts.length=0;v.querySelector("#ctWhen").click();await W(200);[...d.querySelectorAll("button")].find(b=>b.textContent==="Weekends").click();await W(600);
 ok(posts.some(p=>p[1]==="/api/ctabs"&&/"when":"weekend"/.test(p[2])),"On Home → Weekends: kept on the Mac");
 ok(w.homePinsHTML().includes(`href="#/t/${TAB.id}"`)&&/Weekends/.test(d.querySelector("#ctWhen").textContent),"…and when it's the weekend, it's on Home");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
