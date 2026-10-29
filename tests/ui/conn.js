process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const today=new Date().toISOString().slice(0,10), mo=today.slice(0,7);
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/money/month":{month:mo,total:120,prev_total:100,budget:0,history:[{month:mo,total:120}],daily:{},categories:[{category:"Food",total:80,prev:50},{category:"Fun",total:40,prev:0}],merchants:[{name:"Cafe",count:3,total:30}]},
 "/api/money/tx":{items:[{id:"t1",date:today,name:"Cafe",merchant:"Cafe",amount:5,category:"Food",pending:false}],total:1,categories:["Food"]},
 "/api/money/subscriptions":{items:[{name:"Music",amount:10,active:true,next:today}]},
 "/api/money":{ready:true,flags:[],upcoming:[],totals:{cash:100,owed:20,invest:0},accounts:[],holdings:[],banks:[{item:"b",institution:"Bank",status:"ok",synced:now}],env:"sandbox"},
 "/api/mail-important":{items:[{id:"1",from:"Sam <s@x.org>",subject:"Hi",why:"Asks about dinner",reply:true,ts:now,src:"email"}],stats:{seen:5,kept:1,filtered:4,checked:now}},
 "/api/mail-log":{items:[{id:"1",src:"email",from:"Sam",subject:"Hi",state:"kept",ts:now},{id:"2",src:"text",from:"Mom",why:"hi",state:"filtered",ts:now}],kept:1,filtered:1},
 "/api/notebook":{items:[{id:"n1",kind:"note",title:"Milk",preview:"",ts:now}],keep_audio:false},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/voice/settings":{voices:[]},"/api/home":{items:[],people:[]},"/api/chats":{chats:[]},"/api/calendar":{events:[]},"/api/connectors/notion/start":{url:"https://mcp.notion.com/authorize?x=1"},"/api/connectors":{apps:[{id:"github",name:"GitHub",color:"#24292f",auth:"token",what:"Repositories",token_page:"https://github.com/settings/personal-access-tokens/new",connected:false,tools:0,reads:0},{id:"notion",name:"Notion",color:"#191919",auth:"oauth",what:"Pages",connected:true,account:"Lab",tools:12,reads:8},{id:"atlassian",name:"Jira & Confluence",color:"#0c66e4",auth:"oauth"},{id:"zapier",name:"Zapier",color:"#ff4f00",auth:"link",help_page:"https://mcp.zapier.com/"},{id:"deepwiki",name:"DeepWiki",color:"#2f7d6d",auth:"none"}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];
    await new Promise(r=>setTimeout(r,50+Math.random()*400));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
  w.location.hash="#/yolkee";await W(1500);
  const rows=[...d.querySelectorAll("#v-yolkee .row b")].map(b=>b.textContent);console.log("profile rows:",rows.join(" | "),"| val:",d.querySelector("#connVal")?.textContent);
  console.log("connections left profile:",!d.querySelector("#v-yolkee #connRow")&&!/Connections/.test(rows.join("|")));
  w.location.hash="#/accounts";await W(1500);
  if(d.querySelector("#aConn"))d.querySelector("#aConn").click();else{console.log("accounts page didn't render here; opening the sheet directly");w.eval("connectionsSheet()");}await W(600);
  console.log("sheet:",[...d.querySelectorAll(".sheet .app-tile")].map(r=>r.textContent.replace(/\s+/g," ").trim()).join(" | "));
  d.querySelector('[data-conn="github"]').click();await W(300);
  console.log("before connecting:",/When you connect it/.test(d.body.textContent)&&/MCP/.test(d.body.textContent));d.querySelector("#ciGo")?.click();await W(300);
  console.log("token sheet:",d.querySelector("#ctTok")?.placeholder,"|",d.querySelector('.sheet a[href*="github.com"]')?.textContent);
  [...d.querySelectorAll(".sheet .navbtn.l")].pop()?.click();await W(200);d.querySelector('[data-conn="zapier"]').click();await W(300);d.querySelector("#ciGo")?.click();await W(300);
  console.log("link sheet:",[...d.querySelectorAll(".sheet .row b")].map(b=>b.textContent).join(" | "));
  console.log("errors:",errs);process.exit(0);})();
