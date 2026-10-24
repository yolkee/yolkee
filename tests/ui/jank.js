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
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/voice/settings":{voices:[]},"/api/home":{items:[],people:[]},"/api/chats":{chats:[]},"/api/calendar":{events:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];const k=Object.keys(R).filter(x=>p.startsWith(x)).sort((a,b)=>b.length-a.length)[0];
    await new Promise(r=>setTimeout(r,50+Math.random()*400));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[k]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const d=dom.window.document;const w=dom.window;
  const txt=e=>e.textContent.replace(/\s+/g," ").trim();
  for(const t of ["money","notes","yolkee","inbox","calendar","money","chat","settings","chats"]){
    w.location.hash="#/"+t;const v=d.querySelector("#v-"+t);const jumps=[];let prev=null;
    const heads=()=>[...v.querySelectorAll(".large,h3,.nb-top,.ib-live,.ny-row,.big-yolkee h2,.sp-donut,.idea")].filter(x=>!x.closest("[hidden]")).map(x=>(x.className.split(" ")[0]+":"+txt(x).slice(0,14)));
    const check=()=>{const h=heads();if(prev){for(let i=0;i<h.length;i++){if(!prev.includes(h[i])){const later=h.slice(i+1).find(x=>prev.includes(x));if(later){jumps.push(`"${h[i]}" appeared above "${later}"`);}}}}prev=h;};
    const mo=new w.MutationObserver(check);
    mo.observe(v,{childList:true,subtree:true});await W(2500);mo.disconnect();
    console.log(t.padEnd(9),jumps.length?"JUMPS: "+[...new Set(jumps)].slice(0,4).join(" ; "):"steady", t==="yolkee"?"| voice: "+(d.querySelector("#voiceVal")?.textContent||""):"", t==="notes"?"| bar outside page: "+(d.querySelector("#nbBar")?.parentElement===d.body)+" shown:"+!d.querySelector("#nbBar")?.hidden:"");}
  console.log("bar hidden on inbox:",(()=>{w.location.hash="#/inbox";return true;})());await W(300);console.log(d.querySelector("#nbBar")?.hidden);
  console.log("errors:",errs);process.exit(0);})();
