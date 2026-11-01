// Yolkee working on a page in your Chrome, in its chat: locked while it works; Take Over → yours (tap, type,
// 🔑); Done → it goes on. The "Your Turn" card takes over right there too.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];
const msg={id:77,prompt:"Bring in BCBS",label:"Bring in Blue Cross",status:"running",source:"web",backend:"claude",thread_id:5,attachments:[],created_at:now-60,updated_at:now,error_code:null,error_text:"",result:"",error_detail:"",can_continue:false,
  steps:[{kind:"tool",text:"Open https://member.healthplanco.com",ts:now-50},{kind:"tool",text:"Ask you to take over",ts:now-10}],files:[],
  approvals:[]};
const TK={id:9,task_id:77,kind:"takeover",status:"pending",hash:"h9",payload:{reason:"Sign in to healthplanco.com"}};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/tabs":{order:[]},
 "/api/chrome":{connected:true,ready:true,use:true}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    if(p.startsWith("/api/browser/taskshot"))return {ok:true,status:200,headers:{get:()=>"image/jpeg"},blob:async()=>new w.Blob(["x"])};
    let body=R[p]||{ok:true};if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"Bring in Blue Cross"},messages:[msg]};else if(p.startsWith("/api/chats"))body={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;w.eval("S.chrome={connected:true,ready:true,use:true};renderChat()");await W(300);
 const lw=()=>d.querySelector('[data-liveweb][data-task="77"]'), ctl=()=>d.querySelector('[data-lwctl="77"]');
 ok(lw()&&ctl()&&ctl().querySelector('[data-lwst="work"]')?.textContent==="Working"&&ctl().querySelector("[data-lwtake]"),"in its own chat: the page live, locked, Working, Take Over");
 lw().querySelector("img").getBoundingClientRect=()=>({left:0,top:0,width:400,height:300});
 lw().dispatchEvent(new w.MouseEvent("click",{clientX:100,clientY:100,bubbles:true}));await W(50);
 ok(!posts.some(p=>p[0]==="/api/chrome/act"),"locked: that first tap doesn't touch the page…");
 ok(posts.some(p=>p[0]==="/api/chrome/hold"&&/"on":true/.test(p[1])&&/77/.test(p[1])),"…it takes over right away (same as Take Over): the agent waits");
 ok(ctl()&&ctl().classList.contains("yours")&&ctl().querySelector("[data-lwform]")&&lw().classList.contains("yours"),"…the page is yours: typing bar, 🔑, Done");
 lw().querySelector("img").getBoundingClientRect=()=>({left:0,top:0,width:400,height:300});
 lw().dispatchEvent(new w.MouseEvent("click",{clientX:200,clientY:150,bubbles:true}));await W(80);
 ok(posts.some(p=>p[0]==="/api/chrome/act"&&/"op":"tap"/.test(p[1])&&/"x":0.5/.test(p[1])),"tap = tap on the Chrome page");
 const f=ctl().querySelector("[data-lwform]");f.querySelector("[data-lwpw]").click();ok(f.querySelector("input").type==="password","🔑 password box");
 f.querySelector("input").value="pw";f.dispatchEvent(new w.Event("submit",{bubbles:true,cancelable:true}));await W(80);
 ok(posts.some(p=>p[0]==="/api/chrome/act"&&/"op":"type"/.test(p[1])&&/"key":"Enter"/.test(p[1])),"type + Go");
 ctl().querySelector("[data-lwdone]").click();await W(300);
 ok(posts.some(p=>p[0]==="/api/chrome/hold"&&/"on":false/.test(p[1]))&&ctl()&&!ctl().classList.contains("yours"),"Done: back to the agent (locked again)");
 msg.approvals=[TK];w.eval("S.msgs.forEach(m=>{if(m.id===77)m.approvals=["+JSON.stringify(TK)+"]});renderChat()");await W(200);
 ok(d.querySelectorAll('[data-lwtake],[data-act="takeover"]').length===1,"asked to take over: one Take Over (the card), not two");
 const take=d.querySelector('.card[data-kind="takeover"] [data-act="takeover"]');if(take){take.click();await W(300);}
 ok(take&&posts.filter(p=>p[0]==="/api/chrome/hold"&&/"on":true/.test(p[1])).length===2&&!d.querySelector(".cv-sheet"),"the Your Turn card takes over right here (no pop-up)");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
