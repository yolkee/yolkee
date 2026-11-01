// One cloud AI, one local: Profile → AI is two rows, each a picker with one checkmark and what was found on this
// Mac; a failure offers the other AI for this one task (never by itself); the steps say which AI answered.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];
const base={source:"web",thread_id:6,attachments:[],created_at:now-60,updated_at:now,error_text:"",error_detail:"",can_continue:false,files:[],approvals:[]};
const failed={...base,id:80,prompt:"Find the lease email",status:"failed",backend:"claude",error_code:"QUOTA_EXHAUSTED",error_text:"Claude is out of messages for now.",steps:[]};
const done={...base,id:81,prompt:"What's on today?",status:"done",backend:"claude",error_code:null,result:"Two meetings.",
  steps:[{kind:"tool",text:"Read the calendar",ts:now-5}]};
const found=[{id:"claude",name:"Claude",fact:"Your plan",where:"cloud"},{id:"codex",name:"ChatGPT",fact:"Your plan",where:"cloud"},
  {id:"api:ollama",name:"qwen3:8b",fact:"Ollama",where:"local"}];
const ST={ais:["claude","api:ollama"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[],ai_choice:{cloud:"claude",local:"api:ollama",found}};
const it=(i,t,st="ok")=>({id:i,title:t,detail:"",status:st,actions:[],listed:st==="ok"});
const R={"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"},memory:[]},"/api/identity/knowledge":{percent:40,topics:[]},"/api/profile":{phone:"",email:"",address_fields:{},addresses:{}},"/api/ping":{ok:true,authed:true},"/api/state":ST,"/api/tabs":{order:[]},
  "/api/setup":{items:[it("claude","Claude"),it("codex","ChatGPT"),it("tailscale","Private link"),it("mail","Mail")]},
  "/api/ai":{providers:[]},"/api/devices":{here:true,mac:"MacBook",devices:[]},"/api/perms":{files:true},"/api/usage":{ais:{}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/6",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    let body=R[p]||{ok:true};if(p.startsWith("/api/chats/6"))body={chat:{id:6,title:"Lease"},messages:[failed,done]};else if(p.startsWith("/api/chats"))body={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const words=t=>String(t||"").trim().split(/\s+/).filter(Boolean).length;
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 // the failure: the other AI for this one task, said by name
 const chip=[...d.querySelectorAll("[data-retry][data-ai]")];
 ok(chip.length===1&&chip[0].textContent.trim()==="Use ChatGPT This Time"&&chip[0].dataset.ai==="codex","quota failure: one chip, Use ChatGPT This Time");
 ok(![...d.querySelectorAll(".chip")].some(b=>/Try Another Way/.test(b.textContent)),"…no vague Try Another Way");
 chip[0].click();await W(300);
 ok(posts.some(p=>p[0]==="/api/tasks/80/retry"&&JSON.parse(p[1]).ai==="codex"),"…tapping it runs this task once on ChatGPT");
 // which AI answered: inside the steps, nowhere else
 ok(!d.querySelector(".steps li.by")&&![...d.querySelectorAll(".bubble")].some(b=>/Answered by/.test(b.textContent)),"no Answered by on the bubble itself");
 d.querySelector('[data-steps="81"]').click();await W(300);
 const by=d.querySelector(".steps li.by");ok(by&&by.textContent==="Answered by Claude","open steps: Answered by Claude");
 // Profile → AI: two rows
 w.location.hash="#/yolkee";await W(200);await w.eval("loadYolkee()");await W(1500);
 if(!d.querySelector("#cloudAi")){console.log("Error: Profile didn't draw");process.exit(0);}
 const cl=d.querySelector("#cloudAi"),lo=d.querySelector("#localAi");
 ok(cl&&/Cloud AI/.test(cl.textContent)&&/Claude/.test(cl.querySelector(".val").textContent),"row: Cloud AI · Claude");
 ok(lo&&/Local AI/.test(lo.textContent)&&/qwen3:8b/.test(lo.querySelector(".val").textContent),"row: Local AI · qwen3:8b");
 ok(!d.querySelector("#defAi")&&!d.querySelector('[data-sw^="ai:"]'),"no Default row, no switch per AI");
 ok(d.querySelector('[data-sw="fast_ai"]')&&d.querySelector('[data-sw="watch_mail"]')&&d.querySelector('[data-sw="keep_mail"]'),"Quick Replies, Watch My Inbox, Keep Mail Open stay");
 // the cloud picker: found on this Mac, one checkmark, Add AI inside
 cl.click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh&&sh.querySelector(".ai-found")?.textContent==="Found on this Mac: Claude, ChatGPT","picker: Found on this Mac: Claude, ChatGPT");
 const opts=[...sh.querySelectorAll("[data-pick]")];
 ok(opts.map(o=>o.dataset.pick).join()==="claude,codex","…lists the cloud AIs only");
 ok(sh.querySelectorAll(".ai-ck").length===1&&opts[0].querySelector(".ai-ck"),"…one checkmark, on Claude");
 ok(sh.querySelector("#aiAdd")&&/Add AI/.test(sh.querySelector("#aiAdd").textContent),"…Add AI inside the picker");
 ok(opts.every(o=>words(o.textContent)<=9),"…every row nine words or fewer");
 posts.length=0;opts[1].click();await W(300);
 ok(posts.some(p=>p[0]==="/api/settings"&&JSON.parse(p[1]).cloud_ai==="codex"),"tap ChatGPT: it becomes the cloud AI");
 // the local picker: the model and Off
 while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}
 d.querySelector("#localAi").click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
 const lopts=[...sh.querySelectorAll("[data-pick]")].map(o=>o.dataset.pick);
 ok(lopts.join()==="api:ollama,off"&&sh.querySelectorAll(".ai-ck").length===1,"local picker: the model and Off, one checkmark");
 posts.length=0;sh.querySelector('[data-pick="off"]').click();await W(300);
 ok(posts.some(p=>p[0]==="/api/settings"&&JSON.parse(p[1]).local_ai===""),"tap Off: Local AI off");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
