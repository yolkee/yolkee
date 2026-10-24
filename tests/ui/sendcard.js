// Sending an email: three buttons (Don't Send, Edit, Send); Send asks once (Open in Mail is there too); the card
// itself says Sending… right away and nothing pops up; notes appear low on the screen, never across the top.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const card={id:31,kind:"send_email",status:"pending",hash:"a".repeat(64),task_id:7,payload:{to:["dana@example.org"],subject:"Re: Lease",body:"I'll sign Thursday."}};
const chat={id:5,title:"Lease",messages:[{id:7,prompt:"Reply to Dana",status:"awaiting_approval",result:"Your reply is below for your OK.",steps:[],approvals:[card],files:[],attachments:[],created_at:now-5}]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")(w.__p=w.__p||[]).push(p);
    if(p==="/api/approvals/31/approve")await new Promise(r=>setTimeout(r,400));
    const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
      "/api/chats":{chats:[{id:5,title:"Lease",updated_at:now,last_prompt:"Reply",pending:1,active:0}]},"/api/chats/5":chat,
      "/api/approvals/31/approve":{ok:true,message:"Sending…",sending:true},"/api/identity":{fields:{name:"Yolkee"}},"/api/approvals":{approvals:[card]},"/api/tabs":{order:[]}};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document;
 const c=d.querySelector('.card[data-aid="31"]');const vis=[...c.querySelectorAll(".acts button")].filter(b=>!b.hidden).map(b=>b.textContent.trim());
 ok(JSON.stringify(vis)==='["Don\'t Send","Edit","Send"]',"three buttons, Send last: "+vis.join(" | "));
 c.querySelector('[data-act="approve"]').click();await W(200);
 const acts=[...d.querySelectorAll(".asheet button")].map(b=>b.textContent.trim());
 ok(acts.includes("Send Email")&&acts.includes("Open in Mail")&&acts.includes("Cancel"),"Send asks once, with Open in Mail there too");
 [...d.querySelectorAll(".asheet button")].find(b=>b.textContent.trim()==="Send Email").click();await W(150);
 ok(/Sending…/.test(d.querySelector('.card[data-aid="31"]')?.textContent||""),"the card says Sending… right away");
 await W(1600);ok(!d.querySelector("#layer .toast"),"nothing pops up while it sends");
 dom.window.toast("Saved",true);const t=d.querySelector("#layer .toast");
 const cs=dom.window.getComputedStyle(t);ok(cs.top==="auto"||cs.top===""||!/^\d/.test(cs.top),"a note sits low on the screen, not across the top ("+cs.top+")");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
