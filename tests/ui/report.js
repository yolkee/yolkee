process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const today=new Date().toISOString().slice(0,10), mo=today.slice(0,7);
const it=(id,title,status="todo")=>({id,title,status,detail:"",actions:[],on:status==="ok"});
const R={"/api/setup":{items:[it("claude","Claude","ok"),it("tailscale","Private link"),it("mail","Mail")],ai_off:[]},"/api/ai":{providers:[]},"/api/devices":{here:true,mac:"MacBook",devices:[]},"/api/perms":{files:true},"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/money/month":{month:mo,total:120,prev_total:100,budget:0,history:[{month:mo,total:120}],daily:{},categories:[{category:"Food",total:80,prev:50},{category:"Fun",total:40,prev:0}],merchants:[{name:"Cafe",count:3,total:30}]},
 "/api/money/tx":{items:[{id:"t1",date:today,name:"Cafe",merchant:"Cafe",amount:5,category:"Food",pending:false}],total:1,categories:["Food"]},
 "/api/money/subscriptions":{items:[{name:"Music",amount:10,active:true,next:today}]},
 "/api/money":{ready:true,flags:[],upcoming:[],totals:{cash:100,owed:20,invest:0},accounts:[],holdings:[],banks:[{item:"b",institution:"Bank",status:"ok",synced:now}],env:"sandbox"},
 "/api/mail-important":{items:[{id:"1",from:"Sam <s@x.org>",subject:"Hi",why:"Asks about dinner",reply:true,ts:now,src:"email"}],stats:{seen:5,kept:1,filtered:4,checked:now}},
 "/api/mail-log":{items:[{id:"1",src:"email",from:"Sam",subject:"Hi",state:"kept",ts:now},{id:"2",src:"text",from:"Mom",why:"hi",state:"filtered",ts:now}],kept:1,filtered:1},
 "/api/notebook":{items:[{id:"n1",kind:"note",title:"Milk",preview:"",ts:now}],keep_audio:false},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/voice/settings":{voices:[]},"/api/home":{items:[],people:[]},"/api/chats":{chats:[]},"/api/calendar":{events:[]},"/api/report/details":{version:"1.0",macos:"15.1",chip:"arm64",ai:"claude",errors:["2026 WARNING mail from [email] failed"],repo:"https://github.com/yolkee/yolkee"},"/api/goals":{goals:[{id:"g1",title:"Run a half marathon",why:"You run on weekends"}]},"/api/connectors/notion/start":{url:"https://mcp.notion.com/authorize?x=1"},"/api/connectors":{apps:[{id:"github",name:"GitHub",color:"#24292f",auth:"token",what:"Repositories",token_page:"https://github.com/settings/personal-access-tokens/new",connected:false,tools:0,reads:0},{id:"notion",name:"Notion",color:"#191919",auth:"oauth",what:"Pages",connected:true,account:"Lab",tools:12,reads:8},{id:"atlassian",name:"Jira & Confluence",color:"#0c66e4",auth:"oauth"},{id:"zapier",name:"Zapier",color:"#ff4f00",auth:"link",help_page:"https://mcp.zapier.com/"},{id:"deepwiki",name:"DeepWiki",color:"#2f7d6d",auth:"none"}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.method==="POST")(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0];const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];
    await new Promise(r=>setTimeout(r,50+Math.random()*400));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
  w.location.hash="#/yolkee";await W(1200);
  await W(1500);const help=d.querySelector(`[data-pf="help-upd"]`);console.log(help&&help.querySelector("#devRow")&&!help.querySelector("#bugRow")&&!help.querySelector("#updRow")&&!/Help/.test(help.textContent)?"Profile: no Help card, just Developer":"Error: help card");
  d.querySelector("#devRow").click();await W(800);const dsh=[...d.querySelectorAll(".sheet")].pop();
  console.log(dsh&&dsh.querySelector("#updRow")&&dsh.querySelector("#bugRow")?"Developer: Updates and Report a Problem live here":"Error: developer sheet");
  const posted=[];const of=w.fetch;w.fetch=async(u,o)=>{if(String(u).includes("/api/tasks")&&o&&o.method==="POST"){posted.push(JSON.parse(o.body));return {ok:true,status:200,json:async()=>({id:77,chat_id:9})};}
    if(String(u).includes("/api/report/scrub")){const t=JSON.parse(o.body).text;return {ok:true,status:200,json:async()=>({text:t.replace(/Alex/g,"[name]")})};}return of(u,o);};
  d.querySelector("#bugRow").click();await W(1500);
  console.log(w.location.hash==="#/chat"&&/What happened\?/.test(d.querySelector("#v-chat").textContent)&&!d.querySelector(".sheet")?"Report a Problem: Yolkee asks in a chat (no form)":"Error: not a chat "+w.location.hash);
  w.eval('input.value="Inbox did not update after new mail"');await w.submit();await W(300);
  const p=posted[0]||{};console.log(/Inbox did not update/.test(p.prompt||"")&&/macOS 15\.1/.test(p.prompt||"")&&/Send to GitHub/.test(p.prompt||"")&&p.label==="Inbox did not update after new mail"?"your words + scrubbed details go to Yolkee; you see just your words":"Error: report prompt "+JSON.stringify(p).slice(0,200));
  let opened="";w.open=u=>{opened=u;return null;};
  w.eval("S").msgs=[{id:5,prompt:"x",status:"done",result:"Title: Inbox stops updating\nWhat happened: Alex sees new mail never shows\n\n```cards\n[{\"type\":\"choices\",\"options\":[\"Send to GitHub\",\"Copy Report\"]}]\n```",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000}];
  w.eval('REPORT_Q["Send to GitHub"]()');await W(300);
  const u=new URL(opened);console.log("opens:",u.origin+u.pathname,"| title:",u.searchParams.get("title"),"| has details:",u.searchParams.get("body").includes("macOS 15.1"),"| cleaned on the Mac:",!/Alex/.test(u.searchParams.get("body")));
  console.log("errors:",errs);process.exit(0);})();
