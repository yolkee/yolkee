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
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/voice/settings":{voices:[]},"/api/home":{items:[],people:[]},"/api/chats":{chats:[]},"/api/calendar":{events:[]},"/api/accounts":{accounts:[]},"/api/wallet":{cards:[{id:"c1",brand:"Visa",last4:"4242",exp:"12/30",name:"Me",label:"",default:true}],prefer:"applepay"},"/api/logins":{logins:[{id:"l1",site:"starbucks.com",username:"me@example.org",used:1,nopw:false,auto:false}]},"/api/logins/l1/auto":{ok:true},"/api/sites/popular":{sites:[{"name": "Amazon", "site": "amazon.com", "login": "https://www.amazon.com/gp/css/homepage.html"}, {"name": "Starbucks", "site": "starbucks.com", "login": "https://www.starbucks.com/account/signin"}, {"name": "Uber Eats", "site": "ubereats.com", "login": "https://www.ubereats.com/login-redirect/"}, {"name": "DoorDash", "site": "doordash.com", "login": "https://www.doordash.com/consumer/login/"}, {"name": "Instacart", "site": "instacart.com", "login": "https://www.instacart.com/login"}, {"name": "Uber", "site": "uber.com", "login": "https://auth.uber.com/"}, {"name": "Lyft", "site": "lyft.com", "login": "https://account.lyft.com/"}, {"name": "Target", "site": "target.com", "login": "https://www.target.com/login"}, {"name": "Walmart", "site": "walmart.com", "login": "https://www.walmart.com/account/login"}, {"name": "Costco", "site": "costco.com", "login": "https://www.costco.com/LogonForm"}, {"name": "Airbnb", "site": "airbnb.com", "login": "https://www.airbnb.com/login"}, {"name": "Booking", "site": "booking.com", "login": "https://account.booking.com/sign-in"}, {"name": "Expedia", "site": "expedia.com", "login": "https://www.expedia.com/login"}, {"name": "Delta", "site": "delta.com", "login": "https://www.delta.com/login/loginPage"}, {"name": "United", "site": "united.com", "login": "https://www.united.com/"}, {"name": "Chipotle", "site": "chipotle.com", "login": "https://www.chipotle.com/"}, {"name": "CVS", "site": "cvs.com", "login": "https://www.cvs.com/account/login"}, {"name": "Netflix", "site": "netflix.com", "login": "https://www.netflix.com/login"}, {"name": "Spotify", "site": "spotify.com", "login": "https://accounts.spotify.com/login"}, {"name": "Apple", "site": "apple.com", "login": "https://account.apple.com/"}]},"/api/sites/signin":{ok:true,keep:"k1",site:"amazon.com"},"/api/logins/keep":{ok:true,saved:true},"/api/logins":{logins:[{id:"l1",site:"starbucks.com",username:"me@example.org",used:1,nopw:false,auto:false}]},"/api/connectors/notion/start":{url:"https://mcp.notion.com/authorize?x=1"},"/api/connectors":{apps:[{id:"github",name:"GitHub",color:"#24292f",auth:"token",what:"Repositories",token_page:"https://github.com/settings/personal-access-tokens/new",connected:false,tools:0,reads:0},{id:"notion",name:"Notion",color:"#191919",auth:"oauth",what:"Pages",connected:true,account:"Lab",tools:12,reads:8},{id:"atlassian",name:"Jira & Confluence",color:"#0c66e4",auth:"oauth"},{id:"zapier",name:"Zapier",color:"#ff4f00",auth:"link",help_page:"https://mcp.zapier.com/"},{id:"deepwiki",name:"DeepWiki",color:"#2f7d6d",auth:"none"}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.method==="POST")(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0];const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];
    await new Promise(r=>setTimeout(r,50+Math.random()*400));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const posts2=[];const W0=0;const W=ms=>new Promise(r=>setTimeout(r,ms));
setTimeout(()=>{console.log('Error: timed out');process.exit(1);},60000);
(async()=>{try{await W(2500);const d=dom.window.document,w=dom.window;
  w.location.hash="#/accounts";await W(1500);
  console.log("saved:",[...d.querySelectorAll("[data-site]")].map(r=>r.textContent.replace(/\s+/g," ").trim()).join(" | "));
  console.log("brand grid gone:",![...d.querySelectorAll("[data-pop]")].length?"yes":"Error: still there","| add row:",d.querySelector("#siteAdd")?"yes":"Error: missing");
  {const wb=d.querySelector("#walletBox");console.log(wb&&/Visa •• 4242/.test(wb.textContent)&&/Apple Pay First/.test(wb.textContent)?"wallet: cards + Apple Pay first":"Error: no wallet");
   console.log(d.querySelector("#lgImport")?"import passwords row":"Error: no import");}
  d.querySelector('[data-site="l1"]').click();await W(400);
  console.log("detail:",[...d.querySelectorAll(".sheet .row b")].map(b=>b.textContent).join(" | "));
  d.querySelector('.sheet [data-auto="1"]').click();await W(600);
  console.log("auto on:",d.querySelector('.sheet [data-auto="1"]').classList.contains("on"));
  [...d.querySelectorAll(".sheet .navbtn.l")].pop().click();await W(300);
  let opened="";w.open=(u)=>{opened=u;return null;};
  d.querySelector("#siteAdd").click();await W(300);{const sh=[...d.querySelectorAll(".sheet")].pop();sh.querySelector("#owU").value="amazon.com";sh.querySelector(".navbtn.r").click();}await W(1500);
  console.log(/^#\/chat/.test(w.location.hash)?"Add Login: signs in in its own agent chat (the one place for logins)":"Error: went to "+w.location.hash);
  console.log("errors:",errs);process.exit(0);}catch(e){console.log("Error:",e.message);process.exit(1);}})();
