// On iPhone, Take Over opens the page full screen, live and laid out for the phone (your Mac's Chrome, signed in as
// you): one button, then Done tells Yolkee to carry on.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];
const TK={id:9,task_id:77,kind:"takeover",status:"pending",hash:"h9",payload:{reason:"Pick a delivery time"}};
const msg={id:77,prompt:"Order lunch",label:"Order lunch",status:"running",source:"web",backend:"claude",thread_id:5,attachments:[],created_at:now-60,updated_at:now,error_code:null,error_text:"",result:"",error_detail:"",can_continue:false,
  steps:[{kind:"tool",text:"Open https://food.example.com",ts:now-50}],files:[],approvals:[]};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/tabs":{order:[]},
 "/api/chrome":{connected:true,ready:true,use:true},"/api/chrome/url":{url:"https://food.example.com/checkout"}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{get:()=>"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    if(p.startsWith("/api/browser/taskshot"))return {ok:true,status:200,headers:{get:()=>"image/jpeg"},blob:async()=>new w.Blob(["x"])};
    let body=R[p]||{ok:true};if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"Order lunch"},messages:[msg]};else if(p.startsWith("/api/chats"))body={chats:[]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window;w.eval("S.chrome={connected:true,ready:true,use:true};renderChat()");await W(400);
 const take=()=>d.querySelector('[data-lwfull="77"]');
 ok(take()&&/Take Over/.test(take().textContent),"while it works: one Take Over");
 take().click();await W(400);
 ok(posts.some(p=>p[0]==="/api/chrome/hold"&&/"on":true/.test(p[1])),"…and Yolkee waits while it's yours");
 ok(d.querySelector(".tkfull .cp"),"the page full screen on the iPhone, live");
 d.querySelector("#tkfDone").click();await W(400);
 ok(posts.some(p=>p[0]==="/api/chrome/hold"&&/"on":false/.test(p[1]))&&!d.querySelector(".tkfull"),"Done: Yolkee carries on");
 w.eval("S.msgs.forEach(m=>{if(m.id===77)m.approvals=["+JSON.stringify(TK)+"]});renderChat()");await W(400);
 const card=d.querySelector('.card[data-kind="takeover"]');
 ok(d.querySelectorAll('[data-lwfull],[data-lwtake],[data-act="takeover"],[data-tkopen]').length===1,"asked to take over: one button, not two");
 card.querySelector('[data-act="takeover"]').click();await W(500);
 ok(d.querySelector(".tkfull"),"the card's Take Over opens it full screen too");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
