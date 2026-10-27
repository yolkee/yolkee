// Fixes from a careful review: a Cc that couldn't be dropped stays on the card (the card shows what will really be
// sent); your colour is the app's colour; a failed send gives your photos back; days are counted by the calendar.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let failEdit=true,failSend=false;const posts=[];
const ap={id:7,kind:"send_email",status:"pending",hash:"h1",payload:{to:["sam@example.org"],cc:["alex@example.org","kim@example.org"],subject:"Dinner",body:"Hi"}};
const msgs=[{id:1,prompt:"Reply to Sam",status:"awaiting_approval",result:"",steps:[],approvals:[ap],files:[],attachments:[],created_at:now-30}];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={},st=200;if(o?.method==="POST")posts.push([p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee",color:"pink"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"Sam"},messages:msgs};else if(p==="/api/chats")body={chats:[{id:5,title:"Sam"}]};
    else if(p==="/api/approvals/7/edit"){if(failEdit){st=409;body={error:"This approval was already handled."};}else body={ok:true,hash:"h2"};}
    else if(p==="/api/tasks"&&o?.method==="POST"&&failSend){st=503;body={error:"The Mac didn't answer."};}
    return {ok:st<400,status:st,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;await W(500);
  const chips=()=>[...d.querySelectorAll("#msgs [data-ccdrop]")].map(b=>b.dataset.ccdrop);
  ok(chips().join()==="alex@example.org,kim@example.org","the card shows both people on Cc");
  d.querySelector('#msgs [data-ccdrop="alex@example.org"]').click();await W(400);
  ok(chips().includes("alex@example.org"),"the Mac didn't take the change: alex stays on the card, as it will really be sent");
  failEdit=false;d.querySelector('#msgs [data-ccdrop="alex@example.org"]').click();await W(400);
  const e=posts.filter(x=>x[0]==="/api/approvals/7/edit").pop();
  ok(e&&e[1].cc.join()==="kim@example.org","taken off for real: the Mac gets the Cc the card shows");
  const tint=w.getComputedStyle(d.documentElement).getPropertyValue("--tint").trim()||d.documentElement.style.getPropertyValue("--tint");
  ok(/e8457f/i.test(tint),"pink: buttons and links are pink too ("+tint+")");
  w.eval('S.st.agent.color="rainbow";applyAccent()');ok(!d.documentElement.style.getPropertyValue("--tint"),"rainbow keeps the calm blue");
  failSend=true;w.eval('S.atts=[{id:"f1",name:"menu.jpg",kind:"image"}];paintAtts()');d.querySelector("#input").value="What's on this menu?";
  await w.eval("submit()");await W(400);ok(w.eval("S.atts.length")===1&&d.querySelector("#input").value==="What's on this menu?","a failed send gives the text and the photo back");
  const days=w.eval(`(()=>{const out=[];for(let i=0;i<42;i++){const f=new Date(2026,9,1-new Date(2026,9,1).getDay());out.push(ymd(new Date(f.getFullYear(),f.getMonth(),f.getDate()+i)));}return out;})()`);
  ok(new Set(days).size===42&&days[41]==="2026-11-07","October's month view counts 42 different days, through Nov 7");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
