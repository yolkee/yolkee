// Reply drafts: one line on what they said, the draft only in the green card; Edit → your words, ✨ Improve, or Send.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]},
 "/api/chats/8":{chat:{id:8,title:"Reply to Sam"},messages:[{id:40,prompt:"Read my texts with Sam…",label:"Reply to Sam",status:"awaiting_approval",
   result:"Sam asked if you're free Friday night.\n\nHere's a draft:\n\n\"Hi Sam! Yes, I'm free Friday — see you at 7?\"\n\nTap Send when it looks good.",steps:[],files:[],attachments:[],created_at:Date.now()/1000,
   approvals:[{id:77,kind:"send_message",status:"pending",hash:"h77",task_id:40,payload:{to:"+15555550002",name:"Sam",text:"Hi Sam! Yes, I'm free Friday — see you at 7?"}}]}]},
 "/api/approvals/77/edit":{ok:true,id:77,hash:"h78",text:"Hi Sam! Friday works — 7pm?"},"/api/approvals/77/approve":{ok:true,message:"Sent"},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/8",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const msgs=d.querySelector("#msgs");const they=[...msgs.querySelectorAll(".they")].map(x=>x.textContent).join(" ");
 ok(/Sam asked if you.re free Friday night/.test(they),"one line: what Sam said");
 ok(!/Hi Sam! Yes/.test(they),"the draft isn't repeated in the message");
 const c=msgs.querySelector('.card[data-kind="send_message"]');ok(c&&/Hi Sam! Yes/.test(c.querySelector(".imsg").textContent),"the draft lives in the green bubble");
 ok(c.querySelector('[data-act="revise"]')&&c.querySelector('[data-act="approve"]'),"Edit and Send under it");
 c.querySelector('[data-act="revise"]').click();await W(100);const ta=c.querySelector(".ed-txt");
 ok(ta&&ta.classList.contains("ed-imsg")&&c.querySelector('[data-ed="check"]')&&/Improve/.test(c.querySelector('[data-ed="check"]').textContent),"Edit: change it right in the bubble, ✨ Improve or Send");
 ta.value="hi sam friday works 7pm";c.querySelector('[data-ed="check"]').click();await W(400);
 ok(c.querySelector(".ed-txt")&&c.querySelector(".ed-txt").value==="Hi Sam! Friday works — 7pm?"&&msgs.querySelectorAll('.card[data-kind="send_message"]').length===1,"✨ Improve: polished right in the same bubble, no second copy");
 c.querySelector('[data-ed="send"]').click();await W(500);
 const P=w.__p||[];const e=P.filter(p=>p[0]==="/api/approvals/77/edit").pop(),a=P.find(p=>p[0]==="/api/approvals/77/approve");
 ok(e&&JSON.parse(e[1]).body==="Hi Sam! Friday works — 7pm?"&&!JSON.parse(e[1]).check&&a&&JSON.parse(a[1]).hash==="h78","Send: that version goes, from the same card");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
