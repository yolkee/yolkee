// Home: every charge that posts is in Going On, after the emails; tap it and the charge opens with this month's
// spending (total and the chart), and a button to Finance. Swipe it Done and it leaves Home.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000, POSTS=[], day=new Date().toISOString().slice(0,10);
const MI={items:[{id:"41",src:"email",from:"Dana Lee <dana@example.com>",subject:"Lease renewal",why:"Wants you to sign by Friday",ts:now-300}],stats:{seen:1},on:true};
const NEW={items:[{id:"tx9",date:day,name:"Blue Bottle",amount:5.5,category:"Food And Drink",account:"Sapphire",mask:"9876"}]};
const MONTH={month:day.slice(0,7),total:412.3,prev_total:380,categories:[{category:"Food And Drink",total:212.3},{category:"Shopping",total:200}],history:[],merchants:[],daily:{}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={ok:true};if(o&&o.method==="POST")POSTS.push(p);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/mail-important")body=MI;else if(p==="/api/money/new")body=NEW;
    else if(p==="/api/money/month")body=MONTH;
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3500);const d=dom.window.document,w=dom.window;
 const box=()=>d.querySelector("#v-chat #goingOn"),rows=()=>[...(box()?.querySelectorAll(".go-row")||[])];
 const t=rows().map(r=>r.querySelector("b").textContent);
 ok(t[0]==="Dana Lee"&&t[1]==="Blue Bottle","the charge is on Home, after the emails");
 ok(/\$5\.50/.test(rows()[1]?.textContent||"")&&/Food And Drink/.test(rows()[1]?.textContent||""),"with how much and what for");
 rows()[1].click();await W(600);
 const sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh&&/Blue Bottle/.test(sh.textContent)&&/Sapphire/.test(sh.textContent),"tap: the charge opens");
 ok(sh&&/\$412\.30/.test(sh.textContent)&&sh.querySelector(".sp-donut svg")&&/Shopping/.test(sh.textContent),"with this month's total and chart");
 const go=sh?.querySelector("#chMoney");ok(go&&/Finance/.test(go.textContent),"and a button to Finance");
 go&&go.click();await W(200);ok(/#\/money/.test(w.location.hash),"which opens Finance");
 w.eval("chargeDone('tx9')");await W(200);
 ok(!rows().some(r=>/Blue Bottle/.test(r.textContent))&&POSTS.includes("/api/money/new/tx9/done"),"Done: it leaves Home");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
